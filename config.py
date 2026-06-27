# config.py
import os
from dotenv import load_dotenv

# Memuat variabel lingkungan dari file .env
load_dotenv()

# Konfigurasi API Key OpenRouter.ai
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
if not OPENROUTER_API_KEY:
    print("Peringatan: Variabel lingkungan OPENROUTER_API_KEY tidak diatur. Beberapa fitur mungkin tidak berfungsi.")

# Base URL untuk OpenRouter.ai API
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Konfigurasi Database SQLite
DATABASE = 'database.db'
