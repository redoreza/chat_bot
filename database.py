# database.py
import sqlite3
from flask import current_app, g # current_app untuk mengakses konteks aplikasi
import os # Untuk memastikan path database

# Mengimpor konfigurasi dari modul config
from config import DATABASE

def get_db_connection():
    """
    Membuka koneksi database SQLite.
    Menggunakan `g` (global Flask) untuk menyimpan koneksi agar dapat digunakan kembali
    dalam satu request yang sama.
    """
    if 'db' not in g:
        g.db = sqlite3.connect(
            DATABASE,
            detect_types=sqlite3.PARSE_DECLTYPES
        )
        g.db.row_factory = sqlite3.Row # Mengembalikan baris sebagai objek mirip dictionary
    return g.db

def close_db(e=None):
    """Menutup koneksi database jika sudah terbuka."""
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    """Menginisialisasi database dengan membuat tabel messages dan settings jika belum ada."""
    with current_app.app_context():
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender TEXT NOT NULL, -- 'user' atau 'ai'
                    content TEXT NOT NULL,
                    model_used TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            ''')
            conn.commit()
            print("Database tables initialized successfully.")
        except sqlite3.Error as e:
            print(f"Error initializing database table: {e}")
            conn.rollback()

def ensure_settings_table():
    """Membuat tabel settings jika belum ada (untuk database lama)."""
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    ''')
    conn.commit()

def get_setting(key, default=None):
    """Mengambil nilai setting dari DB. Return default jika tidak ada."""
    ensure_settings_table()
    conn = get_db_connection()
    row = conn.execute('SELECT value FROM settings WHERE key = ?', (key,)).fetchone()
    return row['value'] if row else default

def set_setting(key, value):
    """Menyimpan/mengupdate setting di DB."""
    ensure_settings_table()
    conn = get_db_connection()
    conn.execute(
        'INSERT INTO settings (key, value) VALUES (?, ?) '
        'ON CONFLICT(key) DO UPDATE SET value = excluded.value',
        (key, value)
    )
    conn.commit()

def delete_setting(key):
    """Menghapus setting dari DB."""
    ensure_settings_table()
    conn = get_db_connection()
    conn.execute('DELETE FROM settings WHERE key = ?', (key,))
    conn.commit()

def init_app(app):
    """Mendaftarkan fungsi database dengan aplikasi Flask."""
    app.teardown_appcontext(close_db)
