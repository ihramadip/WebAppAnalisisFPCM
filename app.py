import os
import os
import uuid
import pandas as pd
import numpy as np
from functools import wraps
from flask import (Flask, request, jsonify, render_template, redirect, url_for, flash, session)
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from dotenv import load_dotenv

# Muat environment variables dari .env file
load_dotenv()

# Import dari file lokal
from config import Config
from models import db, bcrypt, User
from forms import LoginForm, UserForm, AdminUserEditForm
import subprocess

# Import keamanan
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# Inisialisasi Aplikasi Flask
app = Flask(__name__)
app.config.from_object(Config)

# Konfigurasi folder upload (tidak digunakan lagi untuk file, tapi path instance tetap relevan)
app.config['UPLOAD_FOLDER'] = os.path.join(app.instance_path, 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
app.config['ALLOWED_EXTENSIONS'] = {'csv', 'xlsx', 'xls'} # Izinkan CSV dan Excel

# Inisialisasi ekstensi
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

# --- Helper & Dekorator ---

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def admin_required(f):
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if not current_user.is_admin:
            flash('Anda tidak memiliki izin untuk mengakses halaman ini.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# --- Rute Otentikasi & Sesi (Tidak Berubah) ---

@app.before_request
def check_concurrent_login():
    # Dikecualikan endpoint 'static'
    if current_user.is_authenticated and request.endpoint != 'static':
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
            new_session_id = str(uuid.uuid4())
            user.current_session_id = new_session_id
            db.session.add(user)
            db.session.commit()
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
    if current_user.is_authenticated:
        current_user.current_session_id = None
        db.session.add(current_user)
        db.session.commit()
    logout_user()
    flash('Anda telah berhasil logout.', 'success')
    return redirect(url_for('login'))

# --- Rute Aplikasi Utama ---

@app.route('/')
@login_required
def index():
    return render_template('index.html')

import subprocess

def calculate_centroids_python(df):
    # Identify numeric columns, excluding 'cluster'
    numeric_cols = df.select_dtypes(include=np.number).columns.tolist()
    if 'cluster' in numeric_cols:
        numeric_cols.remove('cluster')

    # Group by cluster and calculate mean for numeric columns
    centroids_df = df.groupby('cluster')[numeric_cols].mean().reset_index()

    # Calculate overall averages for numeric columns from the full dataframe
    overall_averages = df[numeric_cols].mean()

    # Determine +/- pattern for each centroid
    # This 'pattern' will be used internally to determine 'Tingkat'
    # but will not be part of the final output columns
    patterns = []
    for index, row in centroids_df.iterrows():
        pattern = []
        for col in numeric_cols:
            if row[col] > overall_averages[col]:
                pattern.append('+')
            else:
                pattern.append('-')
        patterns.append(''.join(pattern))
    centroids_df['_internal_pattern'] = patterns # Store pattern temporarily

    # Define the mapping rules
    mapping_rules = {
        '-++': 'TINGGI',
        '-+-': 'SEDANG',
        '--+': 'SEDANG',
        '---': 'RENDAH',
        '+++': 'SEDANG',
        '++-': 'SEDANG',
        '+-+': 'SEDANG',
        '+--': 'RENDAH'
    }

    # Apply the mapping to determine 'Tingkat'
    centroids_df['Tingkat'] = centroids_df['_internal_pattern'].map(mapping_rules)

    # Add 'Cluster' column (e.g., C1, C2)
    centroids_df['Cluster'] = 'C' + centroids_df['cluster'].astype(str)

    # Reorder columns for display (excluding the internal pattern and original 'cluster' column)
    # The user explicitly said not to use the pattern column for display.
    cols = ['Cluster', 'Tingkat'] + numeric_cols
    centroids_df = centroids_df[cols]

    # Convert NaN to None for JSON serialization
    centroids_df = centroids_df.where(pd.notnull(centroids_df), None)

    return centroids_df.to_dict(orient='records')

# --- RUTE API BARU UNTUK ANALISIS REGRESI ---
@app.route('/api/run_analysis', methods=['POST'])
@login_required
@csrf.exempt # CSRF di-handle via header X-CSRFToken di JS
def run_analysis_api():
    # Validasi input dasar
    if 'file' not in request.files:
        return jsonify({'error': 'Tidak ada file data yang diunggah.'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Nama file kosong.'}), 400

    if not allowed_file(file.filename):
        return jsonify({'error': 'Format file tidak valid. Harap unggah file .csv, .xlsx, atau .xls'}), 400


    try:
        # Buat nama file yang unik untuk input dan output
        unique_id = str(uuid.uuid4())
        file_ext = file.filename.rsplit('.', 1)[1].lower()
        input_filename = f"{unique_id}.{file_ext}"
        output_filename = f"result_{unique_id}.xlsx"
        
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], input_filename)
        output_path = os.path.join(app.config['UPLOAD_FOLDER'], output_filename)

        # Simpan file yang diunggah
        file.save(input_path)

        # Jalankan skrip R menggunakan subprocess
        # Pastikan 'Rscript' ada di PATH sistem Anda
        command = ["Rscript", "fpcm_analysis.R", input_path, output_path]
        
        # Menjalankan perintah
        result = subprocess.run(command, capture_output=True, text=True, check=False)

        # Periksa jika skrip R gagal
        if result.returncode != 0:
            # Hapus file sementara jika ada
            if os.path.exists(input_path):
                os.remove(input_path)
            # Kirim error dari R ke frontend
            error_message = result.stderr
            app.logger.error(f"R script failed: {error_message}")
            return jsonify({'error': f'Analisis R gagal: {error_message}'}), 500

        # Jika berhasil, baca file hasil excel
        if os.path.exists(output_path):
            full_results_df = pd.read_excel(output_path) # Read full data

            # Calculate centroids for the full dataset
            full_centroids_json = calculate_centroids_python(full_results_df)

            # Calculate total unique cluster count from the full dataset
            total_cluster_count = int(full_results_df['cluster'].nunique()) # Ensure it's a standard int

            # Prepare display data (first 10 rows)
            display_data_df = full_results_df.head(10)
            display_data_df_cleaned = display_data_df.where(pd.notnull(display_data_df), None)
            display_data_json = display_data_df_cleaned.to_dict(orient='records')
            
            # Hapus file sementara setelah selesai
            os.remove(input_path)
            os.remove(output_path)
            
            return jsonify({
                'full_centroids': full_centroids_json,
                'total_cluster_count': total_cluster_count,
                'display_data': display_data_json
            })
        else:
            return jsonify({'error': 'File hasil analisis tidak ditemukan.'}), 500

    except Exception as e:
        app.logger.error(f"Error during analysis: {e}")
        return jsonify({'error': f'Terjadi kesalahan saat memproses file: {str(e)}'}), 500

# --- RUTE API UNTUK MENDAPATKAN KOLOM DARI FILE ---
@app.route('/api/get_columns', methods=['POST'])
@login_required
@csrf.exempt
def get_columns_api():
    if 'file' not in request.files:
        return jsonify({'error': 'Tidak ada file yang diunggah.'}), 400
    
    file = request.files['file']
    if file.filename == '' or not allowed_file(file.filename):
        return jsonify({'error': 'File tidak valid.'}), 400

    try:
        file_ext = file.filename.rsplit('.', 1)[1].lower()
        if file_ext in ['xlsx', 'xls']:
            df = pd.read_excel(file, nrows=0) # Hanya baca header
        else:
            df = pd.read_csv(file, nrows=0) # Hanya baca header
        
        return jsonify({'columns': df.columns.tolist()})

    except Exception as e:
        app.logger.error(f"Error reading columns: {e}")
        return jsonify({'error': f'Gagal membaca kolom dari file: {str(e)}'}), 500


# --- Rute Panel Admin ---
@app.route('/admin')
@admin_required
def admin_dashboard():
    users = User.query.all()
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
    form = AdminUserEditForm(original_username=user.username)
    if form.validate_on_submit():
        user.username = form.username.data
        user.is_admin = form.is_admin.data
        if form.password.data:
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
