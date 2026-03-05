# FPCM Analysis Web Application

Aplikasi web terintegrasi untuk melakukan analisis pengelompokan data menggunakan algoritma **Fuzzy Possibilistic C-Means (FPCM)**. Sistem ini menggabungkan fleksibilitas **Python (Flask)** untuk manajemen antarmuka dan keamanan, dengan ketajaman komputasi statistik dari **R**.

## 🚀 Fitur Utama

### 1. Manajemen Pengguna & Keamanan
*   **Sistem Autentikasi:** Login dan logout yang aman menggunakan hashing password `bcrypt`.
*   **Pencegahan Concurrent Login:** Memastikan satu akun hanya bisa aktif di satu sesi/perangkat dalam satu waktu.
*   **Panel Admin:** Manajemen user (tambah, edit, hapus) dan pengaturan hak akses (Admin/User).
*   **Keamanan Lapis Tinggi:** Dilengkapi dengan `CSRF Protection` dan `Rate Limiting` untuk mencegah serangan brute-force.

### 2. Analisis Data (FPCM)
*   **Upload File Fleksibel:** Mendukung format `.csv`, `.xlsx`, dan `.xls`.
*   **Mesin Analisis R:** Menggunakan algoritma FPCM dari library `ppclust` di R untuk akurasi pengelompokan yang lebih baik dibanding FCM standar.
*   **Pemetaan Tingkat Otomatis:** Logika cerdas di backend Python untuk mengkategorikan hasil cluster ke dalam tingkat **TINGGI**, **SEDANG**, atau **RENDAH** berdasarkan perbandingan centroid dengan rata-rata keseluruhan.
*   **Pratinjau Hasil:** Menampilkan 10 data pertama hasil analisis dan tabel centroid secara real-time tanpa reload halaman (AJAX).

## 🛠️ Stack Teknologi

*   **Backend:** Python 3.x, Flask
*   **Database:** SQLite (via SQLAlchemy)
*   **Analisis:** R Language (Library: `ppclust`, `inaparc`, `dplyr`, `readxl`, `writexl`)
*   **Frontend:** Jinja2 Templates, Vanilla CSS, JavaScript (Fetch API)
*   **Deployment:** Docker ready, Gunicorn/Procfile support.

## 📋 Prasyarat Sistem

Sebelum menjalankan aplikasi, pastikan sistem Anda telah terinstal:
1.  **Python 3.8+**
2.  **R Environment** (Pastikan `Rscript` terdaftar di PATH sistem)
3.  **Library R:** Jalankan perintah ini di terminal R:
    ```R
    install.packages(c("readxl", "writexl", "ppclust", "inaparc", "dplyr"))
    ```

## ⚙️ Instalasi & Konfigurasi

1.  **Clone Repository:**
    ```bash
    git clone <repository-url>
    cd FPCM-Update-1
    ```

2.  **Virtual Environment & Dependencies:**
    ```bash
    python -m venv venv
    source venv/bin/activate  # Untuk Windows: venv\Scripts\activate
    pip install -r requirements.txt
    ```

3.  **Environment Variables:**
    Buat file `.env` di direktori akar dan sesuaikan:
    ```env
    SECRET_KEY=your-secret-key-here
    DATABASE_URL=sqlite:///instance/database.db
    ```

4.  **Inisialisasi Database:**
    ```bash
    python manage_users.py  # Gunakan script ini untuk setup user admin pertama kali
    ```

5.  **Jalankan Aplikasi:**
    ```bash
    python app.py
    ```
    Akses di: `http://127.0.0.1:5000`

## 📂 Struktur Direktori

```text
├── app.py              # Controller utama & API endpoints
├── models.py           # Definisi model database (SQLAlchemy)
├── forms.py            # Form validasi (Flask-WTF)
├── config.py           # Konfigurasi aplikasi
├── fpcm_analysis.R     # Skrip inti analisis FPCM (R)
├── static/             # Aset statis (CSS, JS, Images)
│   └── analysis-api.js # Logika frontend untuk komunikasi API
├── templates/          # View (Jinja2 Templates)
│   └── admin/          # Halaman khusus administrator
├── tests/              # Unit testing
└── instance/           # Folder database & upload (lokal)
```

## 📝 Catatan Pengembangan

*   **Alur Kerja:** Aplikasi mengikuti pola **Model -> Controller -> View**.
*   **Integrasi Python-R:** Komunikasi dilakukan melalui `subprocess` di Python yang memicu `Rscript`. Data dipertukarkan melalui file sementara di folder `instance/uploads` yang otomatis dihapus setelah proses selesai.
*   **Skalabilitas:** Aplikasi dirancang modular sehingga algoritma analisis di `fpcm_analysis.R` dapat ditingkatkan tanpa mengganggu struktur web utama.

---
**FPCM - Update 1** | © 2024
