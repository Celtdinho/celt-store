<p align="center">
  <img src="static/img/LogoCeltstore.jpeg" alt="Celt Store Logo" width="110" style="border-radius: 18px;" />
</p>

<h1 align="center">Celt Store — Sistem Manajemen Transaksi Jasa Joki & Boosting Game</h1>

<p align="center">
  Aplikasi web manajemen operasional dan order jasa joki/boosting game berbasis <strong>Python Flask</strong> dengan perlindungan <strong>Field-Level Encryption (AES-256-CBC)</strong>.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Flask-3.1-000000?style=flat-square&logo=flask&logoColor=white" alt="Flask" />
  <img src="https://img.shields.io/badge/SQLite-Local%20DB-003B57?style=flat-square&logo=sqlite&logoColor=white" alt="SQLite" />
  <img src="https://img.shields.io/badge/Tailwind%20CSS-CDN-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white" alt="Tailwind CSS" />
  <img src="https://img.shields.io/badge/Encryption-AES--256--CBC-10B981?style=flat-square&logo=shield&logoColor=white" alt="AES-256-CBC" />
</p>

---

## Deskripsi Singkat

**Celt Store** adalah sistem dashboard admin internal untuk mengelola order jasa joki/boosting game (*Genshin Impact, Valorant Mobile, PUBG Mobile, Free Fire, dan Mobile Legends*). Aplikasi ini dirancang dengan antarmuka **dark mode** beraksen hijau zamrud yang bersih serta menerapkan **Field-Level Encryption** menggunakan algoritma **AES-256-CBC** untuk melindungi data sensitif pelanggan sebelum disimpan ke database SQLite.

---

## Fitur Utama

- **Dashboard Admin (`/`)**
  - Kartu statistik real-time: Total Transaksi, Total Pendapatan, dan Status Enkripsi aktif (`AES-256-CBC`).
  - Tabel riwayat transaksi dengan dekripsi otomatis di sisi server untuk admin yang sedang login.
  - Pencarian, filter status (`Selesai` / `Proses`), serta aksi Tambah, Edit, dan Hapus dengan modal konfirmasi.
- **CRUD Katalog Jasa Joki (`/products`)**
  - Manajemen lengkap 69 layanan jasa joki beserta estimasi biaya worker, harga jual, margin keuntungan otomatis, dan status ketersediaan (`Tersedia` / `Habis`).
  - Tab filter berdasarkan game (*Semua, Genshin Impact, Valorant Mobile, PUBG Mobile, Free Fire, Mobile Legends*), pencarian, serta dropdown otomatis di form order transaksi.
- **Data Pelanggan (`/customers`)**
  - Ringkasan data pelanggan dari riwayat transaksi (Nama, No. WhatsApp, User ID Game terdekripsi), lengkap dengan total transaksi, total belanja, dan pencarian.
- **Export Rekap CSV & Excel (`/export/transactions/...`)**
  - Unduh rekap transaksi dalam format **`.csv`** (UTF-8 with BOM) dan **`.xlsx`** (*header* hijau zamrud, format angka Rupiah, *auto-fit* kolom, dan rumus total pendapatan `=SUM(...)`).
  - Mendukung filter status (`?status=Selesai` / `?status=Proses`) dan diproses seluruhnya di memori (`StringIO` / `BytesIO`) tanpa menyimpan file *plaintext* sementara di server.
- **Audit Enkripsi Database (`/crypto-inspect`)**
  - Perbandingan *side-by-side* antara data mentah di SQLite (*ciphertext* Base64 + IV Hex) dan hasil dekripsi server (*plaintext*).
  - Alat uji enkripsi & dekripsi AES-256-CBC secara langsung serta bukti *hashing* password admin pada tabel `admins`.

---

## Implementasi Kriptografi

Seluruh logika keamanan dipisahkan di dalam file [`crypto_utils.py`](crypto_utils.py):

- **Algoritma**: Simetris **AES-256-CBC** menggunakan pustaka **PyCryptodome**.
- **Kunci Enkripsi**: 256-bit (32 byte), disimpan pada variabel `AES_SECRET_KEY` di file `.env`.
- **Initialization Vector (IV)**: 16 byte acak baru dibuat pada setiap operasi enkripsi/pembaruan data sehingga *plaintext* yang sama selalu menghasilkan *ciphertext* berbeda.
- **Padding**: **PKCS#7** agar panjang blok data selalu kelipatan 16 byte.
- **Format Penyimpanan**: `Base64(IV + Ciphertext)` untuk kolom sensitif (`customer_name_enc`, `whatsapp_enc`, `game_user_id_enc`).
- **Password Admin**: Disimpan sebagai *salted hash* satu arah menggunakan **Werkzeug** (`generate_password_hash` / `check_password_hash`).

Alur enkripsi:
```text
Plaintext → PKCS#7 Padding → + IV Acak (16B) → AES-256-CBC (Key 32B) → Base64(IV || Ciphertext) → SQLite
```

---

## Screenshot Sistem

### 1. Halaman Login Admin
![Halaman Login Admin](static/img/screenshot/login.png)

### 2. Dashboard Admin & Riwayat Transaksi
![Dashboard Admin](static/img/screenshot/dashboard.png)

### 3. Form Tambah Order Jasa Joki
![Form Tambah Transaksi](static/img/screenshot/tambahtransaksi.png)

### 4. Katalog Jasa Joki & Filter Game
![Katalog Produk](static/img/screenshot/katalogproduk.png)

### 5. Data Pelanggan
![Data Pelanggan](static/img/screenshot/datapelanggan.png)

### 6. Audit Enkripsi Database
![Audit Enkripsi](static/img/screenshot/auditenkripsi.png)

---

## Struktur Folder

```text
celt-store-crypto/
├── app.py                  # Aplikasi utama Flask, schema SQLite, CRUD & endpoint export
├── config.py               # Loader konfigurasi & pembacaan file .env
├── crypto_utils.py         # Modul enkripsi/dekripsi AES-256-CBC & hashing password
├── requirements.txt        # Daftar dependensi Python
├── .env.example            # Template variabel environment (salin menjadi .env)
├── .gitignore              # Daftar file sensitif & lokal yang diabaikan Git
├── static/
│   └── img/
│       ├── LogoCeltstore.jpeg
│       └── screenshot/     # Dokumentasi tangkapan layar antarmuka
└── templates/
    ├── base.html           # Layout utama (sidebar, topbar, dark mode)
    ├── login.html          # Halaman autentikasi admin
    ├── dashboard.html      # Ringkasan statistik, tabel order & export CSV/Excel
    ├── transaction_form.html # Form tambah & edit order jasa joki
    ├── products.html       # Manajemen katalog jasa joki & filter tab game
    ├── customers.html      # Ringkasan data pelanggan terdekripsi
    └── crypto_inspect.html # Audit enkripsi database & alat uji AES-256-CBC
```

---

## Panduan Instalasi & Menjalankan Lokal

1. **Clone repository**
   ```bash
   git clone https://github.com/<username>/<repo-name>.git
   cd <repo-name>
   ```

2. **Buat dan aktifkan virtual environment**
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # macOS / Linux
   source venv/bin/activate
   ```

3. **Install semua dependensi**
   ```bash
   pip install -r requirements.txt
   ```

4. **Konfigurasi file `.env`**
   Salin `.env.example` menjadi `.env`:
   ```bash
   # Windows (CMD)
   copy .env.example .env
   # macOS / Linux
   cp .env.example .env
   ```
   Lalu isi `FLASK_SECRET_KEY` dan `AES_SECRET_KEY` (64 karakter hex / 32 byte acak). Anda dapat membuat kunci acak dengan:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```

5. **Jalankan aplikasi**
   ```bash
   python app.py
   ```
   Database SQLite lokal (`celt_store.db`), akun admin awal (`admin` / `admin123`), 69 katalog jasa joki, dan 8 transaksi dummy terenkripsi akan otomatis dibuat saat aplikasi pertama kali dijalankan.

6. **Akses di browser**
   Buka `http://127.0.0.1:5000`
