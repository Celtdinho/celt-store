"""
Celt Store - Sistem Manajemen Transaksi & Data Pelanggan (Dashboard Admin)
Implementasi Field-Level Encryption menggunakan AES-256-CBC (PyCryptodome).
"""

import csv
import hashlib
import io
import sqlite3
from datetime import datetime
from functools import wraps

from flask import (
    Flask,
    Response,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from config import Config
from crypto_utils import (
    decrypt_field,
    decrypt_with_details,
    encrypt_field,
    encrypt_with_details,
    extract_iv_preview,
    get_aes_key,
    hash_password,
    verify_password,
)

app = Flask(__name__)
app.config.from_object(Config)

# Daftar game jasa joki / boosting utama Celt Store
GAME_OPTIONS = [
    "Genshin Impact",
    "Valorant Mobile",
    "PUBG Mobile",
    "Free Fire",
    "Mobile Legends",
]

# Daftar status transaksi yang valid
STATUS_OPTIONS = ["Selesai", "Proses"]

# Daftar status ketersediaan layanan katalog
PRODUCT_STATUS_OPTIONS = ["Tersedia", "Habis"]


def _joki_product(game_name: str, package_name: str, selling_price: int, status: str = "Tersedia") -> dict:
    """Helper membuat item katalog jasa joki dengan estimasi biaya worker ~65%."""
    cost_price = int(round((selling_price * 0.65) / 100) * 100)
    return {
        "game_name": game_name,
        "package_name": package_name,
        "cost_price": cost_price,
        "selling_price": selling_price,
        "status": status,
    }


# Daftar lengkap katalog jasa joki / boosting Celt Store (69 layanan)
INITIAL_DUMMY_PRODUCTS = [
    # --- Genshin Impact (23 layanan) ---
    _joki_product("Genshin Impact", "Teleport (Unlock)", 1000),
    _joki_product("Genshin Impact", "Spam Domain 10x", 5000),
    _joki_product("Genshin Impact", "Mancing R5 Weapon", 35000),
    _joki_product("Genshin Impact", "Rawat Akun Mingguan", 10000),
    _joki_product("Genshin Impact", "Rawat Akun Bulanan + Event", 80000),
    _joki_product("Genshin Impact", "Ascend Char Level 80-90", 15000),
    _joki_product("Genshin Impact", "Full Ascend Char", 30000),
    _joki_product("Genshin Impact", "Event Story", 25000),
    _joki_product("Genshin Impact", "Quest Archon", 25000),
    _joki_product("Genshin Impact", "Quest Character", 20000),
    _joki_product("Genshin Impact", "Quest World", 15000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Mondstadt", 15000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Liyue", 20000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Dragonspine", 40000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Chenyu Vale", 25000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Chasm", 25000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Sumeru", 25000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Inazuma", 30000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Enkanomiya", 50000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Fontaine", 25000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Sea of Bygone", 35000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Natlan", 30000),
    _joki_product("Genshin Impact", "Eksplorasi 100% Mountain", 50000),
    # --- Valorant Mobile (8 layanan) ---
    _joki_product("Valorant Mobile", "Joki Rank Iron (/Rank)", 5000),
    _joki_product("Valorant Mobile", "Joki Rank Bronze (/Rank)", 10000),
    _joki_product("Valorant Mobile", "Joki Rank Silver (/Rank)", 15000),
    _joki_product("Valorant Mobile", "Joki Rank Gold (/Rank)", 25000),
    _joki_product("Valorant Mobile", "Joki Rank Platinum (/Rank)", 40000),
    _joki_product("Valorant Mobile", "Joki Rank Diamond (/Rank)", 60000),
    _joki_product("Valorant Mobile", "Joki Rank Ascendant (/Rank)", 100000),
    _joki_product("Valorant Mobile", "Joki Rank Immortal (/100 Point)", 200000),
    # --- PUBG Mobile (14 layanan) ---
    _joki_product("PUBG Mobile", "Paket Joki RP 1 Week", 20000),
    _joki_product("PUBG Mobile", "Paket Joki RP 4 Week", 80000),
    _joki_product("PUBG Mobile", "Paket Joki RP 8 Week", 150000),
    _joki_product("PUBG Mobile", "Joki Tier Platinum to Ace", 230000),
    _joki_product("PUBG Mobile", "Joki Tier Diamond to Crown", 100000),
    _joki_product("PUBG Mobile", "Joki Tier Crown to Ace", 125000),
    _joki_product("PUBG Mobile", "Joki Tier Ace to Ace Master", 250000),
    _joki_product("PUBG Mobile", "Joki Tier Ace Master to Ace Dominator", 325000),
    _joki_product("PUBG Mobile", "Joki Point Platinum (/100 Point)", 25000),
    _joki_product("PUBG Mobile", "Joki Point Diamond (/100 Point)", 35000),
    _joki_product("PUBG Mobile", "Joki Point Crown (/100 Point)", 40000),
    _joki_product("PUBG Mobile", "Joki Point Ace (/100 Point)", 60000),
    _joki_product("PUBG Mobile", "Joki Point Ace Master (/100 Point)", 75000),
    _joki_product("PUBG Mobile", "Joki Point Ace Dominator (/100 Point)", 90000),
    # --- Free Fire (19 layanan) ---
    _joki_product("Free Fire", "BR Rank Gold 1 > Heroic", 85000),
    _joki_product("Free Fire", "BR Rank Gold 2 > Heroic", 75000),
    _joki_product("Free Fire", "BR Rank Gold 3 > Heroic", 65000),
    _joki_product("Free Fire", "BR Rank Gold 4 > Heroic", 55000),
    _joki_product("Free Fire", "BR Rank Platinum 1 > Heroic", 50000),
    _joki_product("Free Fire", "BR Rank Platinum 2 > Heroic", 45000),
    _joki_product("Free Fire", "BR Rank Platinum 3 > Heroic", 40000),
    _joki_product("Free Fire", "BR Rank Platinum 4 > Heroic", 35000),
    _joki_product("Free Fire", "BR Rank Diamond 1 > Heroic", 25000),
    _joki_product("Free Fire", "BR Rank Diamond 2 > Heroic", 20000),
    _joki_product("Free Fire", "BR Rank Diamond 3 > Heroic", 15000),
    _joki_product("Free Fire", "BR Rank Diamond 4 > Heroic", 10000),
    _joki_product("Free Fire", "BR Rank Heroic B1 > Master", 50000),
    _joki_product("Free Fire", "BR Rank Heroic B2 > Master", 40000),
    _joki_product("Free Fire", "BR Rank Heroic B3 > Master", 30000),
    _joki_product("Free Fire", "BR Rank Heroic B4 > Master", 20000),
    _joki_product("Free Fire", "BR Rank Heroic B5 > Master", 10000),
    _joki_product("Free Fire", "CS Rank Bronze > Diamond (/Point)", 2000),
    _joki_product("Free Fire", "CS Rank Heroic > Master (/Point)", 5000),
    # --- Mobile Legends (5 layanan) ---
    _joki_product("Mobile Legends", "Joki Ranked Epic (/Bintang)", 5500),
    _joki_product("Mobile Legends", "Joki Ranked Legend (/Bintang)", 6500),
    _joki_product("Mobile Legends", "Joki Ranked Mythic (/Bintang)", 7500),
    _joki_product("Mobile Legends", "Joki Ranked Honor (/Bintang)", 9000),
    _joki_product("Mobile Legends", "Joki Ranked Glory (/Bintang)", 11000),
]

# 8 data dummy transaksi awal jasa joki (field sensitif dienkripsi otomatis saat database dibuat)
INITIAL_DUMMY_TRANSACTIONS = [
    {
        "customer_name": "Raka",
        "whatsapp": "081290441122",
        "game_user_id": "88234109 (2214)",
        "game_name": "Mobile Legends - Joki Ranked Legend (5 Bintang)",
        "price": 32500,
        "status": "Selesai",
        "created_at": "2026-12-26 14:20:00",
    },
    {
        "customer_name": "Daffa",
        "whatsapp": "085781234490",
        "game_user_id": "812904331 (Asia)",
        "game_name": "Genshin Impact - Eksplorasi 100% Fontaine",
        "price": 25000,
        "status": "Selesai",
        "created_at": "2026-12-27 10:05:00",
    },
    {
        "customer_name": "Kevin",
        "whatsapp": "082133008812",
        "game_user_id": "Kevinz#IDN",
        "game_name": "Valorant Mobile - Joki Rank Gold (/Rank)",
        "price": 25000,
        "status": "Proses",
        "created_at": "2026-12-27 19:45:00",
    },
    {
        "customer_name": "Bimo",
        "whatsapp": "089654321098",
        "game_user_id": "5198002341",
        "game_name": "PUBG Mobile - Joki Tier Crown to Ace",
        "price": 125000,
        "status": "Selesai",
        "created_at": "2026-12-28 11:30:00",
    },
    {
        "customer_name": "Alif",
        "whatsapp": "087845129901",
        "game_user_id": "2099384711",
        "game_name": "Free Fire - BR Rank Platinum 2 > Heroic",
        "price": 45000,
        "status": "Proses",
        "created_at": "2026-12-28 20:15:00",
    },
    {
        "customer_name": "Nadia",
        "whatsapp": "081377882210",
        "game_user_id": "804556712 (Asia)",
        "game_name": "Genshin Impact - Rawat Akun Bulanan + Event",
        "price": 80000,
        "status": "Selesai",
        "created_at": "2026-12-29 09:40:00",
    },
    {
        "customer_name": "Reza",
        "whatsapp": "085160023344",
        "game_user_id": "77412098 (8810)",
        "game_name": "Mobile Legends - Joki Ranked Honor (3 Bintang)",
        "price": 27000,
        "status": "Proses",
        "created_at": "2026-12-29 21:10:00",
    },
    {
        "customer_name": "Tegar",
        "whatsapp": "083891120045",
        "game_user_id": "5412098871",
        "game_name": "PUBG Mobile - Paket Joki RP 4 Week",
        "price": 80000,
        "status": "Selesai",
        "created_at": "2026-12-30 08:50:00",
    },
]


# ---------------------------------------------------------------------------
# Manajemen Koneksi & Inisialisasi Database SQLite
# ---------------------------------------------------------------------------

def get_db() -> sqlite3.Connection:
    """Membuka koneksi SQLite per-request dan mengembalikan baris seperti dict."""
    if "db" not in g:
        g.db = sqlite3.connect(Config.DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None) -> None:
    """Menutup koneksi database saat request selesai."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    """
    Membuat tabel SQLite secara otomatis jika belum ada, membuat akun admin
    default (admin / admin123 dalam bentuk hash), dan mengisi data dummy
    transaksi yang langsung dienkripsi menggunakan AES-256-CBC.
    """
    conn = sqlite3.connect(Config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name_enc TEXT NOT NULL,
            whatsapp_enc TEXT NOT NULL,
            game_user_id_enc TEXT NOT NULL,
            game_name TEXT NOT NULL,
            price INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Proses',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game_name TEXT NOT NULL,
            package_name TEXT NOT NULL,
            cost_price INTEGER NOT NULL,
            selling_price INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Tersedia'
        )
        """
    )

    # Buat akun admin default jika tabel admins masih kosong
    admin_exists = cur.execute(
        "SELECT id FROM admins WHERE username = ?", ("admin",)
    ).fetchone()
    if not admin_exists:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            "INSERT INTO admins (username, password_hash, created_at) VALUES (?, ?, ?)",
            ("admin", hash_password("admin123"), now),
        )

    # Seed data dummy hanya jika tabel transaksi masih kosong
    trx_count = cur.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    if trx_count == 0:
        for item in INITIAL_DUMMY_TRANSACTIONS:
            cur.execute(
                """
                INSERT INTO transactions (
                    customer_name_enc, whatsapp_enc, game_user_id_enc,
                    game_name, price, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    encrypt_field(item["customer_name"]),
                    encrypt_field(item["whatsapp"]),
                    encrypt_field(item["game_user_id"]),
                    item["game_name"],
                    item["price"],
                    item["status"],
                    item["created_at"],
                    item["created_at"],
                ),
            )

    # Seed data dummy produk katalog jika tabel products masih kosong
    product_count = cur.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if product_count == 0:
        for prod in INITIAL_DUMMY_PRODUCTS:
            cur.execute(
                """
                INSERT INTO products (
                    game_name, package_name, cost_price, selling_price, status
                ) VALUES (?, ?, ?, ?, ?)
                """,
                (
                    prod["game_name"],
                    prod["package_name"],
                    prod["cost_price"],
                    prod["selling_price"],
                    prod["status"],
                ),
            )

    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Decorator Autentikasi & Template Filter
# ---------------------------------------------------------------------------

def login_required(view):
    """Membatasi akses halaman hanya untuk admin yang sudah login."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "admin_id" not in session:
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped_view


@app.template_filter("rupiah")
def format_rupiah(value) -> str:
    """Memformat angka menjadi mata uang Rupiah (contoh: Rp 150.000)."""
    try:
        amount = int(value)
    except (TypeError, ValueError):
        amount = 0
    return f"Rp {amount:,.0f}".replace(",", ".")


@app.template_filter("short_cipher")
def short_cipher(value: str, head: int = 18, tail: int = 10) -> str:
    """Memendekkan string Base64 ciphertext agar rapi saat ditampilkan di tabel."""
    if not value:
        return "-"
    if len(value) <= head + tail + 3:
        return value
    return f"{value[:head]}…{value[-tail:]}"


def safe_decrypt(ciphertext: str) -> str:
    """Mendekripsi field secara aman agar UI tetap tampil jika kunci berubah."""
    try:
        return decrypt_field(ciphertext)
    except Exception:
        return "[Gagal Dekripsi - Kunci Tidak Cocok]"


def get_key_fingerprint() -> str:
    """Menampilkan fingerprint singkat (SHA-256) dari kunci aktif tanpa membocorkan kunci."""
    key_bytes = get_aes_key()
    return hashlib.sha256(key_bytes).hexdigest()[:16].upper()


@app.context_processor
def inject_globals():
    """Menyediakan metadata umum ke seluruh template HTML."""
    return {
        "algo_name": Config.ENCRYPTION_ALGORITHM,
        "key_bits": Config.KEY_SIZE_BITS,
        "iv_bytes": Config.IV_SIZE_BYTES,
        "admin_username": session.get("admin_username"),
    }


# ---------------------------------------------------------------------------
# Routes Autentikasi
# ---------------------------------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    if "admin_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        db = get_db()
        admin = db.execute(
            "SELECT * FROM admins WHERE username = ?", (username,)
        ).fetchone()

        if admin and verify_password(password, admin["password_hash"]):
            session.clear()
            session["admin_id"] = admin["id"]
            session["admin_username"] = admin["username"]
            flash("Berhasil masuk ke Dashboard Admin Celt Store.", "success")
            next_url = request.args.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            return redirect(url_for("dashboard"))

        flash("Username atau password tidak valid.", "error")

    return render_template("login.html")


@app.route("/logout", methods=["POST", "GET"])
def logout():
    session.clear()
    flash("Anda telah keluar dari sesi admin.", "info")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Routes Dashboard & CRUD Transaksi
# ---------------------------------------------------------------------------

@app.route("/")
@login_required
def dashboard():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM transactions ORDER BY created_at DESC, id DESC"
    ).fetchall()

    search_query = request.args.get("q", "").strip().lower()
    status_filter = request.args.get("status", "").strip()

    all_transactions = []
    total_revenue = 0
    completed_count = 0

    for row in rows:
        trx = {
            "id": row["id"],
            "customer_name": safe_decrypt(row["customer_name_enc"]),
            "whatsapp": safe_decrypt(row["whatsapp_enc"]),
            "game_user_id": safe_decrypt(row["game_user_id_enc"]),
            "game_name": row["game_name"],
            "price": row["price"],
            "status": row["status"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
        all_transactions.append(trx)
        total_revenue += int(row["price"])
        if row["status"] == "Selesai":
            completed_count += 1

    # Filter pencarian dilakukan di memori setelah dekripsi server-side
    # karena field sensitif disimpan sebagai ciphertext acak di SQLite.
    filtered_transactions = []
    for trx in all_transactions:
        if status_filter and trx["status"] != status_filter:
            continue
        if search_query:
            haystack = " ".join(
                [
                    trx["customer_name"],
                    trx["whatsapp"],
                    trx["game_user_id"],
                    trx["game_name"],
                    trx["status"],
                ]
            ).lower()
            if search_query not in haystack:
                continue
        filtered_transactions.append(trx)

    stats = {
        "total_transactions": len(all_transactions),
        "completed_transactions": completed_count,
        "processing_transactions": len(all_transactions) - completed_count,
        "total_revenue": total_revenue,
    }

    return render_template(
        "dashboard.html",
        transactions=filtered_transactions,
        stats=stats,
        search_query=request.args.get("q", "").strip(),
        status_filter=status_filter,
        key_fingerprint=get_key_fingerprint(),
    )


def fetch_available_products(db: sqlite3.Connection):
    """Mengambil daftar produk katalog yang tersedia untuk dropdown form transaksi."""
    return db.execute(
        "SELECT id, game_name, package_name, selling_price, status "
        "FROM products WHERE status = 'Tersedia' ORDER BY game_name ASC, selling_price ASC"
    ).fetchall()


def _fetch_decrypted_transactions_for_export(db: sqlite3.Connection, status_filter: str):
    """
    Mengambil transaksi sesuai filter status dan mendekripsi field sensitif
    di memori menggunakan `crypto_utils.decrypt_field()` tanpa file sementara.
    """
    query = "SELECT * FROM transactions"
    params = []
    if status_filter in STATUS_OPTIONS:
        query += " WHERE status = ?"
        params.append(status_filter)
    query += " ORDER BY created_at DESC, id DESC"

    rows = db.execute(query, params).fetchall()
    decrypted = []
    for row in rows:
        decrypted.append(
            {
                "id": row["id"],
                "customer_name": safe_decrypt(row["customer_name_enc"]),
                "whatsapp": safe_decrypt(row["whatsapp_enc"]),
                "game_user_id": safe_decrypt(row["game_user_id_enc"]),
                "game_name": row["game_name"],
                "price": int(row["price"]),
                "status": row["status"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
            }
        )
    return decrypted


def _export_filename(ext: str, status_filter: str) -> str:
    """Membuat nama file dinamis lengkap dengan tanggal (dan status jika difilter)."""
    today = datetime.now().strftime("%Y-%m-%d")
    if status_filter in STATUS_OPTIONS:
        return f"Rekap_CeltStore_{status_filter}_{today}.{ext}"
    return f"Rekap_CeltStore_{today}.{ext}"


@app.route("/export/transactions/csv")
@login_required
def export_transactions_csv():
    """Mengunduh data transaksi (sudah didekripsi di memori) dalam format CSV UTF-8 BOM."""
    db = get_db()
    status_filter = request.args.get("status", "").strip()
    items = _fetch_decrypted_transactions_for_export(db, status_filter)

    output = io.StringIO()
    # Tambahkan UTF-8 BOM agar karakter & kolom terbaca rapi di Microsoft Excel
    output.write("\ufeff")
    writer = csv.writer(output)
    writer.writerow(
        [
            "ID",
            "Nama Pelanggan",
            "Nomor WhatsApp",
            "User ID Game",
            "Layanan Jasa Joki",
            "Harga (Rp)",
            "Status",
            "Waktu Dibuat",
            "Waktu Diperbarui",
        ]
    )

    total_revenue = 0
    for item in items:
        total_revenue += item["price"]
        writer.writerow(
            [
                item["id"],
                item["customer_name"],
                item["whatsapp"],
                item["game_user_id"],
                item["game_name"],
                item["price"],
                item["status"],
                item["created_at"],
                item["updated_at"],
            ]
        )

    writer.writerow(["", "", "", "", "TOTAL PENDAPATAN", total_revenue, "", "", ""])

    filename = _export_filename("csv", status_filter)
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.route("/export/transactions/excel")
@login_required
def export_transactions_excel():
    """Mengunduh data transaksi (sudah didekripsi di memori) dalam format Excel (.xlsx)."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter
    except ImportError:
        flash(
            "Library openpyxl belum terpasang. Jalankan: pip install -r requirements.txt",
            "error",
        )
        return redirect(url_for("dashboard", status=request.args.get("status", "").strip() or None))

    db = get_db()
    status_filter = request.args.get("status", "").strip()
    items = _fetch_decrypted_transactions_for_export(db, status_filter)

    wb = Workbook()
    ws = wb.active
    ws.title = "Rekap Transaksi"

    # Gaya visual Excel (header gelap hijau zamrud & teks putih tebal)
    title_fill = PatternFill(fill_type="solid", start_color="0F172A", end_color="0F172A")
    header_fill = PatternFill(fill_type="solid", start_color="065F46", end_color="065F46")
    zebra_fill = PatternFill(fill_type="solid", start_color="F8FAFC", end_color="F8FAFC")
    total_fill = PatternFill(fill_type="solid", start_color="ECFDF5", end_color="ECFDF5")

    thin_side = Side(style="thin", color="CBD5E1")
    border_all = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    total_top = Side(style="medium", color="059669")
    total_bottom = Side(style="double", color="059669")
    border_total = Border(left=thin_side, right=thin_side, top=total_top, bottom=total_bottom)

    # Baris Judul
    ws.merge_cells("A1:I1")
    title_cell = ws["A1"]
    status_label = status_filter if status_filter in STATUS_OPTIONS else "Semua Status"
    title_cell.value = f"REKAP TRANSAKSI CELT STORE — {status_label.upper()}"
    title_cell.font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    title_cell.fill = title_fill
    title_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    # Baris Subjudul (Tanggal Generate)
    ws.merge_cells("A2:I2")
    subtitle_cell = ws["A2"]
    subtitle_cell.value = (
        f"Diekspor: {datetime.now().strftime('%d-%m-%Y %H:%M:%S')} | "
        f"Jumlah Order: {len(items)} | Enkripsi Sumber: {Config.ENCRYPTION_ALGORITHM}"
    )
    subtitle_cell.font = Font(name="Calibri", size=9, italic=True, color="475569")
    subtitle_cell.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 18

    # Baris Header Tabel (Baris 3)
    headers = [
        "ID",
        "Nama Pelanggan",
        "Nomor WhatsApp",
        "User ID Game",
        "Layanan Jasa Joki",
        "Harga (Rp)",
        "Status",
        "Waktu Dibuat",
        "Waktu Diperbarui",
    ]
    header_row = 3
    ws.row_dimensions[header_row].height = 24
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=text)
        cell.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.border = border_all
        cell.alignment = Alignment(
            horizontal="center" if col_idx in (1, 7) else "right" if col_idx == 6 else "left",
            vertical="center",
        )

    # Baris Data Transaksi
    data_start_row = 4
    total_revenue = 0
    for idx, item in enumerate(items):
        row_num = data_start_row + idx
        total_revenue += item["price"]
        row_values = [
            item["id"],
            item["customer_name"],
            item["whatsapp"],
            item["game_user_id"],
            item["game_name"],
            item["price"],
            item["status"],
            item["created_at"],
            item["updated_at"],
        ]
        ws.row_dimensions[row_num].height = 20
        use_zebra = idx % 2 == 1
        for col_idx, val in enumerate(row_values, start=1):
            cell = ws.cell(row=row_num, column=col_idx, value=val)
            cell.font = Font(name="Calibri", size=10, color="0F172A")
            cell.border = border_all
            if use_zebra:
                cell.fill = zebra_fill

            if col_idx == 1:
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col_idx == 6:
                cell.number_format = '"Rp "#,##0'
                cell.alignment = Alignment(horizontal="right", vertical="center")
            elif col_idx == 7:
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.font = Font(
                    name="Calibri",
                    size=10,
                    bold=True,
                    color="047857" if val == "Selesai" else "B45309",
                )
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    # Baris Total Pendapatan di Paling Bawah
    total_row = data_start_row + len(items)
    ws.row_dimensions[total_row].height = 24
    ws.merge_cells(start_row=total_row, start_column=1, end_row=total_row, end_column=5)

    for col_idx in range(1, 10):
        cell = ws.cell(row=total_row, column=col_idx)
        cell.fill = total_fill
        cell.border = border_total

    label_cell = ws.cell(row=total_row, column=1, value="TOTAL PENDAPATAN")
    label_cell.font = Font(name="Calibri", size=10, bold=True, color="064E3B")
    label_cell.alignment = Alignment(horizontal="right", vertical="center")

    sum_cell = ws.cell(row=total_row, column=6)
    if items:
        sum_cell.value = f"=SUM(F{data_start_row}:F{total_row - 1})"
    else:
        sum_cell.value = 0
    sum_cell.font = Font(name="Calibri", size=11, bold=True, color="064E3B")
    sum_cell.number_format = '"Rp "#,##0'
    sum_cell.alignment = Alignment(horizontal="right", vertical="center")

    # Auto-fit lebar kolom berdasarkan panjang isi
    for col_idx in range(1, len(headers) + 1):
        col_letter = get_column_letter(col_idx)
        max_len = len(headers[col_idx - 1])
        for row_num in range(data_start_row, total_row + 1):
            val = ws.cell(row=row_num, column=col_idx).value
            if val is None:
                continue
            if col_idx == 6 and isinstance(val, (int, float)):
                text_len = len(f"Rp {int(val):,}")
            elif col_idx == 6 and isinstance(val, str) and val.startswith("="):
                text_len = len(f"Rp {total_revenue:,}") + 2
            else:
                text_len = len(str(val))
            if text_len > max_len:
                max_len = text_len
        ws.column_dimensions[col_letter].width = min(max_len + 4, 48)

    ws.freeze_panes = "A4"

    # Simpan langsung ke BytesIO di memori (tanpa file sementara di server)
    stream = io.BytesIO()
    wb.save(stream)
    stream.seek(0)

    filename = _export_filename("xlsx", status_filter)
    return Response(
        stream.getvalue(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.route("/transactions/new", methods=["GET", "POST"])
@login_required
def create_transaction():
    db = get_db()
    catalog_products = fetch_available_products(db)

    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        whatsapp = request.form.get("whatsapp", "").strip()
        game_user_id = request.form.get("game_user_id", "").strip()
        game_name = request.form.get("game_name", "").strip()
        price_raw = request.form.get("price", "").strip().replace(".", "").replace(",", "")
        status = request.form.get("status", "Proses").strip()

        errors = []
        if not customer_name:
            errors.append("Nama Pelanggan wajib diisi.")
        if not whatsapp:
            errors.append("Nomor WhatsApp wajib diisi.")
        if not game_user_id:
            errors.append("User ID Game wajib diisi.")
        if not game_name:
            errors.append("Nama Game/Produk wajib diisi.")
        if status not in STATUS_OPTIONS:
            status = "Proses"

        try:
            price = int(price_raw)
            if price <= 0:
                errors.append("Harga harus lebih besar dari 0.")
        except ValueError:
            price = 0
            errors.append("Harga harus berupa angka yang valid.")

        if errors:
            for err in errors:
                flash(err, "error")
            return render_template(
                "transaction_form.html",
                mode="create",
                transaction={
                    "customer_name": customer_name,
                    "whatsapp": whatsapp,
                    "game_user_id": game_user_id,
                    "game_name": game_name,
                    "price": price_raw,
                    "status": status,
                },
                game_options=GAME_OPTIONS,
                status_options=STATUS_OPTIONS,
                catalog_products=catalog_products,
            )

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Enkripsi 3 field sensitif sebelum disimpan ke database SQLite
        db.execute(
            """
            INSERT INTO transactions (
                customer_name_enc, whatsapp_enc, game_user_id_enc,
                game_name, price, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                encrypt_field(customer_name),
                encrypt_field(whatsapp),
                encrypt_field(game_user_id),
                game_name,
                price,
                status,
                now,
                now,
            ),
        )
        db.commit()

        flash(
            "Transaksi baru berhasil disimpan dengan enkripsi AES-256-CBC.",
            "success",
        )
        return redirect(url_for("dashboard"))

    return render_template(
        "transaction_form.html",
        mode="create",
        transaction={},
        game_options=GAME_OPTIONS,
        status_options=STATUS_OPTIONS,
        catalog_products=catalog_products,
    )


@app.route("/transactions/<int:trx_id>/edit", methods=["GET", "POST"])
@login_required
def edit_transaction(trx_id: int):
    db = get_db()
    catalog_products = fetch_available_products(db)
    row = db.execute(
        "SELECT * FROM transactions WHERE id = ?", (trx_id,)
    ).fetchone()

    if row is None:
        flash("Transaksi tidak ditemukan.", "error")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        whatsapp = request.form.get("whatsapp", "").strip()
        game_user_id = request.form.get("game_user_id", "").strip()
        game_name = request.form.get("game_name", "").strip()
        price_raw = request.form.get("price", "").strip().replace(".", "").replace(",", "")
        status = request.form.get("status", "Proses").strip()

        errors = []
        if not customer_name:
            errors.append("Nama Pelanggan wajib diisi.")
        if not whatsapp:
            errors.append("Nomor WhatsApp wajib diisi.")
        if not game_user_id:
            errors.append("User ID Game wajib diisi.")
        if not game_name:
            errors.append("Nama Game/Produk wajib diisi.")
        if status not in STATUS_OPTIONS:
            status = "Proses"

        try:
            price = int(price_raw)
            if price <= 0:
                errors.append("Harga harus lebih besar dari 0.")
        except ValueError:
            price = 0
            errors.append("Harga harus berupa angka yang valid.")

        if errors:
            for err in errors:
                flash(err, "error")
            return render_template(
                "transaction_form.html",
                mode="edit",
                transaction={
                    "id": trx_id,
                    "customer_name": customer_name,
                    "whatsapp": whatsapp,
                    "game_user_id": game_user_id,
                    "game_name": game_name,
                    "price": price_raw,
                    "status": status,
                },
                game_options=GAME_OPTIONS,
                status_options=STATUS_OPTIONS,
                catalog_products=catalog_products,
            )

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Setiap pembaruan menghasilkan IV acak baru (ciphertext baru)
        db.execute(
            """
            UPDATE transactions
            SET customer_name_enc = ?,
                whatsapp_enc = ?,
                game_user_id_enc = ?,
                game_name = ?,
                price = ?,
                status = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                encrypt_field(customer_name),
                encrypt_field(whatsapp),
                encrypt_field(game_user_id),
                game_name,
                price,
                status,
                now,
                trx_id,
            ),
        )
        db.commit()

        flash(
            f"Transaksi #{trx_id} berhasil diperbarui & dienkripsi ulang dengan IV baru.",
            "success",
        )
        return redirect(url_for("dashboard"))

    transaction = {
        "id": row["id"],
        "customer_name": safe_decrypt(row["customer_name_enc"]),
        "whatsapp": safe_decrypt(row["whatsapp_enc"]),
        "game_user_id": safe_decrypt(row["game_user_id_enc"]),
        "game_name": row["game_name"],
        "price": row["price"],
        "status": row["status"],
    }

    return render_template(
        "transaction_form.html",
        mode="edit",
        transaction=transaction,
        game_options=GAME_OPTIONS,
        status_options=STATUS_OPTIONS,
        catalog_products=catalog_products,
    )


@app.route("/transactions/<int:trx_id>/delete", methods=["POST"])
@login_required
def delete_transaction(trx_id: int):
    db = get_db()
    cur = db.execute("DELETE FROM transactions WHERE id = ?", (trx_id,))
    db.commit()

    if cur.rowcount == 0:
        flash("Transaksi tidak ditemukan.", "error")
    else:
        flash(f"Transaksi #{trx_id} berhasil dihapus.", "success")

    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------------------
# Routes Katalog Produk (/products)
# ---------------------------------------------------------------------------

@app.route("/products")
@login_required
def products_list():
    db = get_db()
    search_query = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "").strip()
    game_filter = request.args.get("game", "").strip()

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if game_filter:
        query += " AND game_name = ?"
        params.append(game_filter)

    if search_query:
        query += " AND (LOWER(game_name) LIKE ? OR LOWER(package_name) LIKE ?)"
        like_term = f"%{search_query.lower()}%"
        params.extend([like_term, like_term])

    if status_filter in PRODUCT_STATUS_OPTIONS:
        query += " AND status = ?"
        params.append(status_filter)

    query += " ORDER BY game_name ASC, id ASC"
    products = db.execute(query, params).fetchall()

    # Hitung jumlah layanan per game untuk badge tab filter
    game_count_rows = db.execute(
        "SELECT game_name, COUNT(*) AS cnt FROM products GROUP BY game_name"
    ).fetchall()
    game_counts = {row["game_name"]: row["cnt"] for row in game_count_rows}

    all_stats = db.execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'Tersedia' THEN 1 ELSE 0 END) AS available,
            SUM(CASE WHEN status = 'Habis' THEN 1 ELSE 0 END) AS out_of_stock
        FROM products
        """
    ).fetchone()

    stats = {
        "total": all_stats["total"] or 0,
        "available": all_stats["available"] or 0,
        "out_of_stock": all_stats["out_of_stock"] or 0,
    }

    return render_template(
        "products.html",
        products=products,
        stats=stats,
        search_query=search_query,
        status_filter=status_filter,
        game_filter=game_filter,
        game_counts=game_counts,
        game_options=GAME_OPTIONS,
        status_options=PRODUCT_STATUS_OPTIONS,
    )


@app.route("/products/new", methods=["POST"])
@login_required
def create_product():
    game_name = request.form.get("game_name", "").strip()
    package_name = request.form.get("package_name", "").strip()
    cost_raw = request.form.get("cost_price", "").strip().replace(".", "").replace(",", "")
    selling_raw = request.form.get("selling_price", "").strip().replace(".", "").replace(",", "")
    status = request.form.get("status", "Tersedia").strip()

    if status not in PRODUCT_STATUS_OPTIONS:
        status = "Tersedia"

    if not game_name or not package_name:
        flash("Nama game dan nama paket wajib diisi.", "error")
        return redirect(url_for("products_list"))

    try:
        cost_price = int(cost_raw)
        selling_price = int(selling_raw)
        if cost_price < 0 or selling_price <= 0:
            raise ValueError("Nominal harga tidak valid.")
    except ValueError:
        flash("Harga modal dan harga jual harus berupa angka yang valid.", "error")
        return redirect(url_for("products_list"))

    db = get_db()
    db.execute(
        """
        INSERT INTO products (game_name, package_name, cost_price, selling_price, status)
        VALUES (?, ?, ?, ?, ?)
        """,
        (game_name, package_name, cost_price, selling_price, status),
    )
    db.commit()

    flash(f"Produk {game_name} — {package_name} berhasil ditambahkan.", "success")
    return redirect(url_for("products_list"))


@app.route("/products/<int:product_id>/edit", methods=["POST"])
@login_required
def edit_product(product_id: int):
    db = get_db()
    existing = db.execute(
        "SELECT id FROM products WHERE id = ?", (product_id,)
    ).fetchone()
    if existing is None:
        flash("Produk tidak ditemukan.", "error")
        return redirect(url_for("products_list"))

    game_name = request.form.get("game_name", "").strip()
    package_name = request.form.get("package_name", "").strip()
    cost_raw = request.form.get("cost_price", "").strip().replace(".", "").replace(",", "")
    selling_raw = request.form.get("selling_price", "").strip().replace(".", "").replace(",", "")
    status = request.form.get("status", "Tersedia").strip()

    if status not in PRODUCT_STATUS_OPTIONS:
        status = "Tersedia"

    if not game_name or not package_name:
        flash("Nama game dan nama paket wajib diisi.", "error")
        return redirect(url_for("products_list"))

    try:
        cost_price = int(cost_raw)
        selling_price = int(selling_raw)
        if cost_price < 0 or selling_price <= 0:
            raise ValueError("Nominal harga tidak valid.")
    except ValueError:
        flash("Harga modal dan harga jual harus berupa angka yang valid.", "error")
        return redirect(url_for("products_list"))

    db.execute(
        """
        UPDATE products
        SET game_name = ?, package_name = ?, cost_price = ?, selling_price = ?, status = ?
        WHERE id = ?
        """,
        (game_name, package_name, cost_price, selling_price, status, product_id),
    )
    db.commit()

    flash(f"Produk #{product_id} berhasil diperbarui.", "success")
    return redirect(url_for("products_list"))


@app.route("/products/<int:product_id>/delete", methods=["POST"])
@login_required
def delete_product(product_id: int):
    db = get_db()
    cur = db.execute("DELETE FROM products WHERE id = ?", (product_id,))
    db.commit()

    if cur.rowcount == 0:
        flash("Produk tidak ditemukan.", "error")
    else:
        flash(f"Produk #{product_id} berhasil dihapus.", "success")

    return redirect(url_for("products_list"))


# ---------------------------------------------------------------------------
# Routes Data Pelanggan (/customers)
# ---------------------------------------------------------------------------

@app.route("/customers")
@login_required
def customers_list():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM transactions ORDER BY created_at DESC, id DESC"
    ).fetchall()

    search_query = request.args.get("q", "").strip().lower()
    grouped = {}

    for row in rows:
        name = safe_decrypt(row["customer_name_enc"])
        whatsapp = safe_decrypt(row["whatsapp_enc"])
        game_user_id = safe_decrypt(row["game_user_id_enc"])
        key = whatsapp.strip().lower() if whatsapp.strip() else name.strip().lower()

        if key not in grouped:
            grouped[key] = {
                "customer_name": name,
                "whatsapp": whatsapp,
                "game_user_id": game_user_id,
                "total_transactions": 0,
                "total_spent": 0,
                "last_transaction_at": row["created_at"],
                "games": [],
            }

        entry = grouped[key]
        entry["total_transactions"] += 1
        entry["total_spent"] += int(row["price"])
        if row["game_name"] not in entry["games"]:
            entry["games"].append(row["game_name"])

    all_customers = sorted(
        grouped.values(),
        key=lambda item: (item["total_spent"], item["total_transactions"]),
        reverse=True,
    )

    filtered_customers = []
    for cust in all_customers:
        if search_query:
            haystack = " ".join(
                [
                    cust["customer_name"],
                    cust["whatsapp"],
                    cust["game_user_id"],
                    " ".join(cust["games"]),
                ]
            ).lower()
            if search_query not in haystack:
                continue
        filtered_customers.append(cust)

    stats = {
        "total_customers": len(all_customers),
        "total_transactions": sum(c["total_transactions"] for c in all_customers),
        "total_revenue": sum(c["total_spent"] for c in all_customers),
    }

    return render_template(
        "customers.html",
        customers=filtered_customers,
        stats=stats,
        search_query=request.args.get("q", "").strip(),
    )


# ---------------------------------------------------------------------------
# Routes Inspeksi Database & Demo Kriptografi (Presentasi UAS)
# ---------------------------------------------------------------------------

@app.route("/crypto-inspect")
@login_required
def crypto_inspect():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM transactions ORDER BY id DESC"
    ).fetchall()

    comparisons = []
    for row in rows:
        name_meta = extract_iv_preview(row["customer_name_enc"])
        wa_meta = extract_iv_preview(row["whatsapp_enc"])
        uid_meta = extract_iv_preview(row["game_user_id_enc"])

        comparisons.append(
            {
                "id": row["id"],
                "game_name": row["game_name"],
                "price": row["price"],
                "status": row["status"],
                "created_at": row["created_at"],
                "customer_name_plain": safe_decrypt(row["customer_name_enc"]),
                "customer_name_cipher": row["customer_name_enc"],
                "customer_name_iv": name_meta["iv_hex"],
                "whatsapp_plain": safe_decrypt(row["whatsapp_enc"]),
                "whatsapp_cipher": row["whatsapp_enc"],
                "whatsapp_iv": wa_meta["iv_hex"],
                "game_user_id_plain": safe_decrypt(row["game_user_id_enc"]),
                "game_user_id_cipher": row["game_user_id_enc"],
                "game_user_id_iv": uid_meta["iv_hex"],
            }
        )

    admin_row = db.execute(
        "SELECT id, username, password_hash, created_at FROM admins WHERE id = ?",
        (session["admin_id"],),
    ).fetchone()

    return render_template(
        "crypto_inspect.html",
        comparisons=comparisons,
        admin_info=admin_row,
        key_fingerprint=get_key_fingerprint(),
        db_filename="celt_store.db",
    )


@app.route("/api/crypto/encrypt", methods=["POST"])
@login_required
def api_encrypt():
    """Endpoint API simulasi enkripsi manual untuk halaman /crypto-inspect."""
    data = request.get_json(silent=True) or {}
    plaintext = data.get("plaintext", "")

    if not str(plaintext).strip():
        return jsonify({"error": "Teks plaintext tidak boleh kosong."}), 400

    result = encrypt_with_details(str(plaintext))
    return jsonify(result)


@app.route("/api/crypto/decrypt", methods=["POST"])
@login_required
def api_decrypt():
    """Endpoint API simulasi dekripsi manual untuk halaman /crypto-inspect."""
    data = request.get_json(silent=True) or {}
    payload = data.get("payload", "")

    if not str(payload).strip():
        return jsonify({"error": "Payload Base64 tidak boleh kosong."}), 400

    try:
        result = decrypt_with_details(str(payload))
        return jsonify(result)
    except Exception as exc:
        return (
            jsonify(
                {
                    "error": f"Dekripsi gagal: pastikan format Base64 (IV + Ciphertext) valid dan dibuat dengan kunci ini. ({exc})"
                }
            ),
            400,
        )


# Inisialisasi database otomatis saat aplikasi dimuat
init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
