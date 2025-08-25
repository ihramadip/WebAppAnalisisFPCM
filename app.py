from flask import Flask, request, jsonify, render_template, redirect, url_for, flash, make_response, session # Added session
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
import pandas as pd
import io
from weasyprint import HTML
from datetime import datetime
from dotenv import load_dotenv
import uuid # Added uuid
from functools import wraps # Import wraps for decorator

# Muat environment variables dari .env file
load_dotenv()

# Import dari file lokal
from config import Config
from models import db, bcrypt, User # Import User model
from analysis_model import run_full_analysis
from forms import LoginForm, UserForm, AdminUserEditForm # Import new forms

# Import keamanan
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Inisialisasi Aplikasi Flask
app = Flask(__name__)
app.config.from_object(Config)

# Inisialisasi ekstensi keamanan dan lainnya
db.init_app(app)
bcrypt.init_app(app)
csrf = CSRFProtect(app)
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["200 per day", "50 per hour"]
)

# Konfigurasi Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = "Harap login untuk mengakses halaman ini."
login_manager.login_message_category = "info"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Dekorator untuk Admin ---
def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            flash('Anda tidak memiliki izin untuk mengakses halaman ini.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# --- Rute Otentikasi ---

@app.before_request
def check_concurrent_login():
    if current_user.is_authenticated and request.endpoint != 'static':
        # Check if the session ID in the cookie matches the one in the database
        if 'current_session_id' in session and current_user.current_session_id != session['current_session_id']:
            logout_user()
            flash('Anda telah login dari lokasi lain. Sesi Anda telah diakhiri.', 'info')
            return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
@limiter.limit("10 per minute", error_message="Terlalu banyak percobaan login, coba lagi nanti.")
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            # Generate a new unique session ID
            new_session_id = str(uuid.uuid4())
            user.current_session_id = new_session_id
            db.session.add(user)
            db.session.commit()
            
            # Store the new session ID in the Flask session
            session['current_session_id'] = new_session_id

            login_user(user)
            flash('Login berhasil!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Login gagal. Periksa kembali username dan password Anda.', 'danger')
            
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    # Clear the session ID from the database when logging out
    if current_user.is_authenticated:
        current_user.current_session_id = None
        db.session.add(current_user)
        db.session.commit()
    
    logout_user()
    flash('Anda telah berhasil logout.', 'success')
    return redirect(url_for('login'))

# --- Rute Aplikasi Utama (Dilindungi) ---

@app.route('/')
@login_required
def index():
    return render_template('index.html')

@app.route('/api/get-headers', methods=['POST'])
@login_required
def get_headers():
    if 'file' not in request.files:
        return jsonify({'error': 'Tidak ada file yang diunggah'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Nama file kosong'}), 400

    if file and (file.filename.endswith('.xlsx') or file.filename.endswith('.xls')):
        try:
            df_headers = pd.read_excel(file, nrows=0).columns.tolist()
            return jsonify(df_headers)
        except Exception as e:
            return jsonify({'error': f'Tidak dapat membaca header file: {str(e)}'}), 500
    else:
        return jsonify({'error': 'Format file tidak valid. Harap unggah file .xlsx atau .xls'}), 400

@app.route('/api/analyze', methods=['POST'])
@login_required
def analyze():
    if 'file' not in request.files:
        return jsonify({'error': 'Tidak ada file yang diunggah'}), 400

    file = request.files['file']
    y_col = request.form.get('y_col')
    x_cols = request.form.getlist('x_cols[]')
    normality_test_method = request.form.get('normality_test_method', 'auto')

    if file.filename == '':
        return jsonify({'error': 'Nama file kosong'}), 400
    if not y_col or not x_cols:
        return jsonify({'error': 'Variabel Y dan setidaknya satu Variabel X harus dipilih'}), 400

    if file and (file.filename.endswith('.xlsx') or file.filename.endswith('.xls')):
        try:
            df = pd.read_excel(file)
            analysis_results = run_full_analysis(df, y_col, x_cols, normality_test_method)
            # Add filename to the results to be used in the PDF report
            analysis_results['filename'] = file.filename
            return jsonify(analysis_results)
        except Exception as e:
            return jsonify({'error': f'Terjadi kesalahan saat memproses file: {str(e)}'}), 500
    else:
        return jsonify({'error': 'Format file tidak valid. Harap unggah file .xlsx atau .xls'}), 400

@app.route('/api/generate-pdf', methods=['POST'])
@login_required
def generate_pdf():
    """Endpoint untuk membuat dan mengembalikan laporan PDF."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'Tidak ada data yang disediakan'}), 400

    # Menambahkan data tambahan untuk laporan
    data['date'] = datetime.now().strftime('%d %B %Y')

    # Membuat teks ringkasan sederhana untuk ringkasan eksekutif
    f_test_summary = data.get('f_test_summary', {})
    if f_test_summary and f_test_summary.get('is_significant'):
        f_test_summary['interpretation_text'] = "Model regresi secara keseluruhan dinyatakan valid."
    else:
        f_test_summary['interpretation_text'] = "Model regresi secara keseluruhan dinyatakan tidak valid."
    data['f_test_summary'] = f_test_summary

    try:
        html = render_template('report.html', **data)
        pdf = HTML(string=html).write_pdf()
        
        response = make_response(pdf)
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = 'attachment; filename=laporan_analisis_regresi.pdf'
        
        return response
    except Exception as e:
        # Log the exception for debugging
        app.logger.error(f"PDF generation failed: {e}")
        return jsonify({'error': 'Gagal membuat PDF. Silakan cek log server.'}), 500

# --- Rute Panel Admin ---
@app.route('/admin')
@admin_required
def admin_dashboard():
    users = User.query.all() # Fetch all users to display count on dashboard
    return render_template('admin/dashboard.html', users=users)

@app.route('/admin/users')
@admin_required
def admin_users():
    users = User.query.all()
    return render_template('admin/users.html', users=users)

@app.route('/admin/users/add', methods=['GET', 'POST'])
@admin_required
def admin_add_user():
    form = UserForm()
    if form.validate_on_submit():
        new_user = User(username=form.username.data, is_admin=form.is_admin.data)
        new_user.set_password(form.password.data)
        db.session.add(new_user)
        db.session.commit()
        flash(f'Pengguna {new_user.username} berhasil ditambahkan!', 'success')
        return redirect(url_for('admin_users'))
    return render_template('admin/add_user.html', form=form)

@app.route('/admin/users/edit/<int:user_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_user(user_id):
    user = User.query.get_or_404(user_id)
    form = AdminUserEditForm(original_username=user.username) # Pass original username for validation
    
    if form.validate_on_submit():
        user.username = form.username.data
        user.is_admin = form.is_admin.data
        if form.password.data: # Only update password if provided
            user.set_password(form.password.data)
        db.session.commit()
        flash(f'Pengguna {user.username} berhasil diperbarui!', 'success')
        return redirect(url_for('admin_users'))
    elif request.method == 'GET':
        form.username.data = user.username
        form.is_admin.data = user.is_admin
    return render_template('admin/edit_user.html', form=form, user=user)

@app.route('/admin/users/delete/<int:user_id>', methods=['POST'])
@admin_required
def admin_delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash('Anda tidak bisa menghapus akun Anda sendiri!', 'danger')
        return redirect(url_for('admin_users'))
    
    db.session.delete(user)
    db.session.commit()
    flash(f'Pengguna {user.username} berhasil dihapus!', 'success')
    return redirect(url_for('admin_users'))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)