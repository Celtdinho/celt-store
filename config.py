"""
Konfigurasi utama aplikasi Celt Store.
Membaca secret key dari file .env agar kunci enkripsi tidak ditulis langsung di kode sumber.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    # Kunci untuk menandatangani cookie session Flask
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "celt-store-dev-session-key-ubah-di-env")

    # Kunci enkripsi utama AES-256 (32 byte / 256-bit dalam format hex 64 karakter)
    # Nilai default hanya digunakan sebagai pengaman saat demo jika .env tidak ada.
    AES_SECRET_KEY = os.getenv(
        "AES_SECRET_KEY",
        "4f9c2a8b7d1e6f03a5c8b2d4e7f1a9c3b6d8e0f2a4c6b8d0e2f4a6c8b0d2e4f6",
    )

    # Lokasi file database SQLite lokal
    DATABASE_PATH = str(BASE_DIR / "celt_store.db")

    # Informasi metadata untuk tampilan status keamanan di UI
    ENCRYPTION_ALGORITHM = "AES-256-CBC"
    KEY_SIZE_BITS = 256
    IV_SIZE_BYTES = 16
