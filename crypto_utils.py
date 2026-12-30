"""
Modul Kriptografi Celt Store (Field-Level Encryption)
====================================================
Mengimplementasikan:
1. Enkripsi simetris AES-256-CBC menggunakan PyCryptodome.
   - Ukuran kunci : 256-bit (32 byte)
   - Mode operasi : CBC (Cipher Block Chaining)
   - Padding      : PKCS#7 (blok 16 byte / 128-bit)
   - IV           : 16 byte acak baru pada setiap operasi enkripsi
   - Penyimpanan  : Base64 dari gabungan (IV + Ciphertext)
2. Hashing password admin menggunakan Werkzeug (PBKDF2/scrypt + salt otomatis).
"""

import base64
import hashlib
from typing import Dict, Optional

from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes
from Crypto.Util.Padding import pad, unpad
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config

# Ukuran blok AES selalu 16 byte (128-bit), sehingga ukuran IV juga 16 byte.
AES_BLOCK_SIZE = AES.block_size  # 16 byte


def get_aes_key(raw_key: Optional[str] = None) -> bytes:
    """
    Mengubah kunci AES dari konfigurasi (.env) menjadi tepat 32 byte (256-bit).
    - Jika kunci berupa 64 karakter heksadesimal, langsung dikonversi ke bytes.
    - Jika bukan, diturunkan menggunakan SHA-256 agar tetap berpanjang 32 byte.
    """
    key_source = (raw_key or Config.AES_SECRET_KEY).strip()

    if len(key_source) == 64:
        try:
            key_bytes = bytes.fromhex(key_source)
            if len(key_bytes) == 32:
                return key_bytes
        except ValueError:
            pass

    # Fallback: hash SHA-256 selalu menghasilkan output tepat 32 byte (256-bit)
    return hashlib.sha256(key_source.encode("utf-8")).digest()


def encrypt_field(plaintext: str, key: Optional[bytes] = None) -> str:
    """
    Mengenkripsi satu field teks menggunakan AES-256-CBC dengan IV acak.

    Alur kerja:
    1. Konversi teks biasa (plaintext) menjadi bytes UTF-8.
    2. Buat Initialization Vector (IV) acak sepanjang 16 byte.
    3. Tambahkan PKCS#7 padding agar panjang data kelipatan 16 byte.
    4. Enkripsi menggunakan AES-256 mode CBC.
    5. Gabungkan IV di depan ciphertext (IV || Ciphertext), lalu encode ke Base64.
    """
    if plaintext is None:
        plaintext = ""

    aes_key = key if key is not None else get_aes_key()
    iv = get_random_bytes(AES_BLOCK_SIZE)
    cipher = AES.new(aes_key, AES.MODE_CBC, iv=iv)

    padded_data = pad(str(plaintext).encode("utf-8"), AES_BLOCK_SIZE)
    ciphertext = cipher.encrypt(padded_data)

    # IV tidak bersifat rahasia dan wajib disimpan agar proses dekripsi bisa dilakukan
    combined_payload = iv + ciphertext
    return base64.b64encode(combined_payload).decode("utf-8")


def decrypt_field(encoded_payload: str, key: Optional[bytes] = None) -> str:
    """
    Mendekripsi string Base64 hasil `encrypt_field()` kembali menjadi plaintext.

    Alur kerja:
    1. Decode Base64 menjadi bytes mentah.
    2. Pisahkan 16 byte pertama sebagai IV, dan sisa bytes sebagai ciphertext.
    3. Dekripsi ciphertext menggunakan AES-256-CBC dengan kunci & IV yang sama.
    4. Hapus PKCS#7 padding lalu ubah kembali menjadi string UTF-8.
    """
    if not encoded_payload:
        return ""

    aes_key = key if key is not None else get_aes_key()
    raw_payload = base64.b64decode(encoded_payload)

    if len(raw_payload) <= AES_BLOCK_SIZE:
        raise ValueError("Payload ciphertext tidak valid atau terlalu pendek.")

    iv = raw_payload[:AES_BLOCK_SIZE]
    ciphertext = raw_payload[AES_BLOCK_SIZE:]

    cipher = AES.new(aes_key, AES.MODE_CBC, iv=iv)
    decrypted_padded = cipher.decrypt(ciphertext)
    plaintext_bytes = unpad(decrypted_padded, AES_BLOCK_SIZE)

    return plaintext_bytes.decode("utf-8")


def encrypt_with_details(plaintext: str, key: Optional[bytes] = None) -> Dict[str, str]:
    """
    Mengenkripsi teks sekaligus mengembalikan detail komponen (IV, Ciphertext, Base64 gabungan).
    Digunakan pada halaman demo kriptografi (/crypto-inspect) saat presentasi UAS.
    """
    aes_key = key if key is not None else get_aes_key()
    iv = get_random_bytes(AES_BLOCK_SIZE)
    cipher = AES.new(aes_key, AES.MODE_CBC, iv=iv)

    plaintext_str = str(plaintext)
    padded_data = pad(plaintext_str.encode("utf-8"), AES_BLOCK_SIZE)
    ciphertext = cipher.encrypt(padded_data)
    combined = iv + ciphertext

    return {
        "algorithm": Config.ENCRYPTION_ALGORITHM,
        "key_bits": Config.KEY_SIZE_BITS,
        "block_size_bytes": AES_BLOCK_SIZE,
        "plaintext": plaintext_str,
        "iv_hex": iv.hex(),
        "iv_b64": base64.b64encode(iv).decode("utf-8"),
        "ciphertext_b64": base64.b64encode(ciphertext).decode("utf-8"),
        "ciphertext_hex": ciphertext.hex(),
        "combined_b64": base64.b64encode(combined).decode("utf-8"),
        "padded_length_bytes": len(padded_data),
    }


def decrypt_with_details(encoded_payload: str, key: Optional[bytes] = None) -> Dict[str, str]:
    """
    Mendekripsi payload Base64 (IV + Ciphertext) dan menampilkan komponen yang diekstrak.
    Digunakan pada simulator halaman demo kriptografi (/crypto-inspect).
    """
    aes_key = key if key is not None else get_aes_key()
    raw_payload = base64.b64decode(encoded_payload.strip())

    if len(raw_payload) <= AES_BLOCK_SIZE:
        raise ValueError("Payload harus berisi 16 byte IV ditambah minimal 1 blok ciphertext.")

    iv = raw_payload[:AES_BLOCK_SIZE]
    ciphertext = raw_payload[AES_BLOCK_SIZE:]

    if len(ciphertext) % AES_BLOCK_SIZE != 0:
        raise ValueError("Panjang ciphertext bukan kelipatan blok AES (16 byte).")

    cipher = AES.new(aes_key, AES.MODE_CBC, iv=iv)
    decrypted_padded = cipher.decrypt(ciphertext)
    plaintext_bytes = unpad(decrypted_padded, AES_BLOCK_SIZE)

    return {
        "algorithm": Config.ENCRYPTION_ALGORITHM,
        "iv_hex": iv.hex(),
        "iv_b64": base64.b64encode(iv).decode("utf-8"),
        "ciphertext_b64": base64.b64encode(ciphertext).decode("utf-8"),
        "plaintext": plaintext_bytes.decode("utf-8"),
    }


def extract_iv_preview(encoded_payload: str) -> Dict[str, str]:
    """
    Mengekstrak IV (16 byte pertama) dan ciphertext dari payload Base64
    untuk keperluan inspeksi visual di halaman /crypto-inspect.
    """
    try:
        raw_payload = base64.b64decode(encoded_payload)
        if len(raw_payload) <= AES_BLOCK_SIZE:
            return {"iv_hex": "-", "ciphertext_b64": encoded_payload}
        return {
            "iv_hex": raw_payload[:AES_BLOCK_SIZE].hex(),
            "ciphertext_b64": base64.b64encode(raw_payload[AES_BLOCK_SIZE:]).decode("utf-8"),
        }
    except Exception:
        return {"iv_hex": "-", "ciphertext_b64": encoded_payload}


def hash_password(password: str) -> str:
    """
    Menghasilkan hash password admin yang aman menggunakan Werkzeug.
    Password asli tidak pernah disimpan di database.
    """
    return generate_password_hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """
    Memverifikasi kecocokan password plaintext dari form login dengan hash di database.
    """
    return check_password_hash(password_hash, password)
