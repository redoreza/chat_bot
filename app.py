# app.py
import click
import os
import json
import markdown
from flask import Flask, render_template, request, jsonify, session
from werkzeug.utils import secure_filename

# Import from local modules
from database import (
    get_db_connection,
    init_db,
    init_app as init_db_app,
    get_setting,
    set_setting,
    delete_setting,
)
from openrouter_api import (
    get_free_models_from_openrouter,
    get_openrouter_chat_response,
    system_instruction,
    verify_api_key,
)
from config import OPENROUTER_API_KEY


def get_api_key():
    """
    Ambil API key dengan urutan prioritas:
    1. Tabel `settings` di DB (input lewat halaman Pengaturan)
    2. Variabel lingkungan dari .env (fallback)
    Return None jika keduanya tidak ada.
    """
    try:
        db_key = get_setting('openrouter_api_key')
        if db_key:
            return db_key
    except Exception as e:
        app.logger.warning(f"Gagal membaca API key dari DB: {e}")
    return OPENROUTER_API_KEY or None


def mask_key(key):
    """Mask API key untuk ditampilkan di UI (hanya 6 prefix + 4 suffix)."""
    if not key or len(key) < 12:
        return "****"
    return f"{key[:6]}...{key[-4:]}"

app = Flask(__name__)
# Menggunakan variabel lingkungan untuk secret key, dengan fallback
app.secret_key = os.getenv("FLASK_SECRET_KEY", "supersecretkey")

# Konfigurasi untuk unggahan file
UPLOAD_FOLDER = 'uploads'
# Hanya izinkan tipe file ini untuk contoh. Akan diperluas di Fase 3.
ALLOWED_EXTENSIONS = {'txt', 'csv', 'json'} 
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Pastikan folder uploads ada saat aplikasi dimulai
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# Inisialisasi database dengan aplikasi Flask
init_db_app(app)

@app.cli.command('init-db')
def init_db_command():
    """Bersihkan data yang ada dan buat tabel baru."""
    init_db()
    click.echo('Database initialized.')

@app.before_request
def before_request():
    """
    Fungsi ini berjalan sebelum setiap permintaan.
    Menginisialisasi 'proactive_read_enabled' di sesi jika belum ada.
    Defaultnya adalah False (dinonaktifkan).
    """
    if 'proactive_read_enabled' not in session:
        session['proactive_read_enabled'] = False

@app.route('/')
def index():
    """
    Rute utama untuk halaman chat.
    Mengambil riwayat pesan dari database dan merendernya.
    """
    conn = get_db_connection()
    messages_from_db = conn.execute('SELECT sender, content, model_used FROM messages ORDER BY timestamp ASC').fetchall()
    conn.close()

    processed_messages = []
    for msg in messages_from_db:
        # Render konten AI sebagai Markdown
        if msg['sender'] == 'ai':
            processed_content = markdown.markdown(msg['content'])
        else:
            processed_content = msg['content'] 
        
        processed_messages.append({
            'sender': msg['sender'],
            'content': processed_content,
            'model_used': msg['model_used']
        })

    # Dapatkan ID model yang dipilih dari sesi untuk ditampilkan di UI
    selected_model_id = session.get('selected_model_id', 'null')
    selected_model_name = "Belum Ada Model Dipilih"
    
    if selected_model_id != 'null':
        selected_model_name = selected_model_id 

    return render_template(
        'index.html', 
        messages=processed_messages, 
        selected_model_id=selected_model_id,
        selected_model_name=selected_model_name
    )

@app.route('/files')
def files_page():
    """
    Rute untuk halaman manajemen file.
    Melewatkan status 'proactive_read_enabled' ke template.
    """
    proactive_read_enabled = session.get('proactive_read_enabled', False)
    return render_template('files.html', proactive_read_enabled=proactive_read_enabled)

@app.route('/models_page')
def models_page():
    """
    Rute untuk halaman pemilihan model AI.
    Melewatkan ID model yang dipilih saat ini ke template.
    """
    selected_model_id = session.get('selected_model_id', 'null')
    return render_template('models.html', selected_model_id=selected_model_id)

@app.route('/select_model', methods=['POST'])
def select_model():
    """
    Menangani pemilihan model AI oleh pengguna.
    Menyimpan ID model yang dipilih di sesi.
    """
    data = request.get_json()
    model_id = data.get('model_id')
    if model_id:
        session['selected_model_id'] = model_id
        app.logger.info(f"Model {model_id} selected and stored in session.")
        return jsonify({"status": "success", "message": f"Model {model_id} selected."})
    app.logger.error("No model ID provided for selection.")
    return jsonify({"status": "error", "message": "No model ID provided."}), 400

def allowed_file(filename):
    """
    Fungsi helper untuk memeriksa apakah ekstensi file diizinkan.
    """
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/upload_data', methods=['POST'])
def upload_data():
    """
    Menangani unggahan file dari pengguna.
    Menyimpan file ke folder UPLOAD_FOLDER.
    """
    app.logger.info("Menerima permintaan unggah file.")
    
    if 'file' not in request.files:
        app.logger.error("Tidak ada bagian file dalam permintaan.")
        return jsonify({"status": "error", "message": "Tidak ada bagian file dalam permintaan."}), 400
    
    file = request.files['file']
    
    if file.filename == '':
        app.logger.error("Tidak ada file yang dipilih.")
        return jsonify({"status": "error", "message": "Tidak ada file yang dipilih."}), 400
    
    if file and allowed_file(file.filename):
        try:
            # Mengamankan nama file untuk mencegah serangan path traversal
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath) # Simpan file ke disk

            app.logger.info(f"File '{filename}' berhasil diunggah dan disimpan di '{filepath}'.")
            return jsonify({"status": "success", "message": f"File '{filename}' berhasil diunggah dan siap dianalisis.", "file_name": filename}), 200
        except Exception as e:
            app.logger.exception(f"Error membaca atau menyimpan file: {e}")
            return jsonify({"status": "error", "message": f"Gagal membaca atau menyimpan file: {str(e)}"}), 500
    else:
        app.logger.error(f"Tipe file tidak diizinkan untuk '{file.filename}'.")
        return jsonify({"status": "error", "message": f"Tipe file tidak diizinkan. Hanya {', '.join(ALLOWED_EXTENSIONS)} yang diizinkan."}), 400

@app.route('/toggle_proactive_read', methods=['POST'])
def toggle_proactive_read():
    """
    Mengaktifkan atau menonaktifkan fitur pembacaan file proaktif.
    Status disimpan di sesi.
    """
    data = request.get_json()
    enabled = data.get('enabled')
    if isinstance(enabled, bool):
        session['proactive_read_enabled'] = enabled
        status_text = "diaktifkan" if enabled else "dinonaktifkan"
        app.logger.info(f"Pembacaan file proaktif {status_text}.")
        return jsonify({"status": "success", "message": f"Pembacaan file proaktif {status_text}.", "enabled": enabled})
    app.logger.error("Invalid input for toggle_proactive_read.")
    return jsonify({"status": "error", "message": "Input tidak valid."}), 400

@app.route('/get_uploaded_files', methods=['GET'])
def get_uploaded_files():
    """
    Mengembalikan daftar nama file yang ada di folder unggahan.
    """
    files_in_uploads = []
    try:
        # Iterasi melalui file di folder unggahan
        for filename in os.listdir(app.config['UPLOAD_FOLDER']):
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            # Pastikan itu adalah file dan ekstensi diizinkan
            if os.path.isfile(filepath) and allowed_file(filename):
                files_in_uploads.append(filename)
        app.logger.info(f"Berhasil mengambil {len(files_in_uploads)} file dari folder unggahan.")
        return jsonify({"status": "success", "files": files_in_uploads})
    except Exception as e:
        app.logger.error(f"Gagal mengambil daftar file unggahan: {e}")
        return jsonify({"status": "error", "message": "Gagal mengambil daftar file unggahan."}), 500

@app.route('/delete_file', methods=['POST'])
def delete_file():
    """
    Menghapus file dari folder unggahan.
    """
    data = request.get_json()
    filename = data.get('filename')

    if not filename:
        app.logger.error("Nama file tidak disediakan untuk penghapusan.")
        return jsonify({"status": "error", "message": "Nama file tidak disediakan."}), 400

    # Mengamankan nama file untuk mencegah serangan path traversal
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(filename))

    if not os.path.exists(filepath):
        app.logger.warning(f"Percobaan menghapus file yang tidak ada: {filename}")
        return jsonify({"status": "error", "message": "File tidak ditemukan."}), 404

    try:
        os.remove(filepath)
        app.logger.info(f"File '{filename}' berhasil dihapus.")
        return jsonify({"status": "success", "message": f"File '{filename}' berhasil dihapus."}), 200
    except OSError as e:
        app.logger.error(f"Gagal menghapus file '{filename}': {e}")
        return jsonify({"status": "error", "message": f"Gagal menghapus file: {e}"}), 500
    except Exception as e:
        app.logger.error(f"Terjadi kesalahan tak terduga saat menghapus file '{filename}': {e}")
        return jsonify({"status": "error", "message": f"Terjadi kesalahan tak terduga: {e}"}), 500


@app.route('/chat', methods=['POST'])
def handle_chat():
    """
    Menangani permintaan chat dari pengguna.
    Mengirim pesan pengguna, riwayat chat, dan (opsional) konten file ke AI.
    """
    user_message = request.json.get('message')
    model_id = session.get('selected_model_id')

    if not user_message or not model_id or model_id == 'null':
        app.logger.warning("Pesan atau model tidak valid dalam permintaan chat.")
        return jsonify({"response": "Pesan atau model tidak valid. Silakan pilih model AI terlebih dahulu."}), 400

    conn = get_db_connection()
    
    # Ambil 10 pesan terakhir dari database untuk konteks
    history_rows = conn.execute('SELECT sender, content FROM messages ORDER BY timestamp DESC LIMIT 10').fetchall()
    
    messages_for_ai = []
    # Selalu tambahkan instruksi sistem di awal
    messages_for_ai.append(system_instruction)

    # Tambahkan riwayat chat (dalam urutan kronologis)
    for row in reversed(history_rows):
        role = "user" if row['sender'] == 'user' else "assistant"
        messages_for_ai.append({"role": role, "content": row['content']})
    
    # Jika pembacaan proaktif diaktifkan, baca semua file yang diizinkan
    if session.get('proactive_read_enabled', False): 
        all_uploaded_content = []
        for filename in os.listdir(app.config['UPLOAD_FOLDER']):
            if allowed_file(filename):
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                if os.path.isfile(filepath): # Pastikan itu adalah file
                    try:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            content = f.read()
                            # Format konten file sebagai blok kode Markdown untuk AI
                            all_uploaded_content.append(f"--- Konten dari file '{filename}' ---\n```\n{content}\n```\n")
                        app.logger.info(f"Berhasil membaca konten file '{filename}' untuk mode proaktif.")
                    except Exception as e:
                        app.logger.error(f"Gagal membaca konten file '{filename}' (proaktif): {e}")
                        all_uploaded_content.append(f"--- Error: Gagal membaca file '{filename}'. {str(e)} ---\n")
            else:
                app.logger.warning(f"File '{filename}' di folder unggahan diabaikan (ekstensi tidak diizinkan untuk mode proaktif).")

        if all_uploaded_content:
            # Gabungkan semua konten file menjadi satu pesan untuk AI
            combined_file_prompt = (
                "Berikut adalah kumpulan konten dari file-file yang tersedia di sistem:\n\n" +
                "\n\n".join(all_uploaded_content) +
                "\n\nSilakan gunakan informasi dari file-file di atas jika relevan dengan pertanyaan saya."
            )
            messages_for_ai.append({
                "role": "user", # Menggunakan 'user' role untuk konteks file
                "content": combined_file_prompt
            })
    else:
        app.logger.info("Pembacaan file proaktif dinonaktifkan.")

    # Tambahkan pesan pengguna saat ini
    messages_for_ai.append({"role": "user", "content": user_message})

    # --- DEBUG: Pesan yang dikirim ke AI ---
    print("\n--- DEBUG: Pesan yang dikirim ke AI ---")
    for msg in messages_for_ai:
        print(f"Role: {msg['role']}, Content Length: {len(msg['content'])} chars")
        # Jika ingin melihat konten lengkap, uncomment baris di bawah ini (hati-hati untuk file besar)
        # print(f"Content: {msg['content'][:500]}...") # Tampilkan 500 karakter pertama
    print("--- Akhir Pesan DEBUG ---")
    # --- Akhir penambahan ---

    # Simpan pesan pengguna ke database
    conn.execute('INSERT INTO messages (sender, content, model_used) VALUES (?, ?, ?)',
                 ('user', user_message, model_id))
    conn.commit()
    
    # Panggil API OpenRouter.ai untuk mendapatkan respons AI
    ai_response_text = get_openrouter_chat_response(messages_for_ai, model_id, get_api_key())
    
    # --- DEBUG: Respons Mentah dari AI ---
    print(f"\n--- DEBUG: Respons Mentah dari AI (Panjang: {len(ai_response_text)} chars) ---")
    print(ai_response_text[:1000]) # Tampilkan 1000 karakter pertama dari respons AI
    print("--- Akhir Respons DEBUG ---")
    # --- Akhir penambahan ---

    chart_data = None 

    # --- Simulasi logika AI untuk menghasilkan chart data ---
    # Logika ini akan bergantung pada status 'proactive_read_enabled'
    # agar tidak mencoba membaca file jika mode proaktif mati.
    first_chart_file_content = None
    first_chart_file_name = None

    if session.get('proactive_read_enabled', False):
        for filename in os.listdir(app.config['UPLOAD_FOLDER']):
            if allowed_file(filename):
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                if os.path.isfile(filepath):
                    try:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            content = f.read()
                        if filename.endswith('.csv') or filename.endswith('.json'):
                            first_chart_file_content = content
                            first_chart_file_name = filename
                            break # Ambil file pertama yang cocok untuk simulasi grafik
                    except Exception as e:
                        app.logger.error(f"Gagal membaca konten file '{filename}' untuk simulasi grafik: {e}")
    else:
        app.logger.info("Simulasi grafik diabaikan karena pembacaan file proaktif dinonaktifkan.")

    if ("grafik" in user_message.lower() or "chart" in user_message.lower()) and first_chart_file_content:
        if first_chart_file_name.endswith('.csv'):
            lines = first_chart_file_content.strip().split('\n')
            if len(lines) > 1:
                try:
                    headers = [h.strip() for h in lines[0].split(',')]
                    # Asumsi baris kedua adalah data numerik
                    values = [float(v.strip()) for v in lines[1].split(',')] 
                    chart_data = {
                        "chart_type": "bar",
                        "title": f"Data dari {first_chart_file_name}",
                        "labels": headers,
                        "data": values,
                        "data_label": "Nilai"
                    }
                    ai_response_text += f"\n\nBerikut adalah grafik dari data '{first_chart_file_name}'."
                except ValueError:
                    ai_response_text += "\n\nData CSV tidak dapat diurai sebagai angka untuk grafik."
            else:
                ai_response_text += "\n\nData CSV terlalu singkat untuk membuat grafik."
        elif first_chart_file_name.endswith('.json'):
            try:
                json_data = json.loads(first_chart_file_content)
                # Asumsi JSON adalah array objek dengan 'label' dan 'value'
                if isinstance(json_data, list) and len(json_data) > 0:
                    labels = [item.get('label', f'Item {i+1}') for i, item in enumerate(json_data)]
                    values = [item.get('value', 0) for item in json_data]
                    chart_data = {
                        "chart_type": "bar",
                        "title": f"Data dari {first_chart_file_name}",
                        "labels": labels,
                        "data": values,
                        "data_label": "Nilai"
                    }
                    ai_response_text += f"\n\nBerikut adalah grafik dari data '{first_chart_file_name}'."
                else:
                    ai_response_text += "\n\nFormat data JSON tidak didukung untuk grafik."
            except json.JSONDecodeError:
                ai_response_text += "\n\nTidak dapat membaca data JSON dari file."
        else:
            ai_response_text += "\n\nSaya dapat membaca file ini, tetapi saya tidak tahu bagaimana membuat grafik darinya tanpa instruksi lebih lanjut."

    # Simpan respons AI ke database
    conn.execute('INSERT INTO messages (sender, content, model_used) VALUES (?, ?, ?)',
                 ('ai', ai_response_text, model_id)) 
    conn.commit()
    conn.close()
    
    # Kirim respons kembali ke frontend
    return jsonify({
        "response": ai_response_text,
        "model_used": model_id,
        "chart_data": chart_data 
    })

@app.route('/get_models', methods=['GET'])
def get_models():
    """
    Mengambil daftar model AI gratis dari OpenRouter.ai.
    """
    api_key = get_api_key()
    if not api_key:
        return jsonify([])
    models = get_free_models_from_openrouter(api_key)
    return jsonify(models)


@app.route('/settings')
def settings_page():
    """Halaman pengaturan aplikasi (saat ini: API key OpenRouter)."""
    api_key = get_api_key()
    has_key = bool(api_key)
    # Sumber key: 'db' kalau di-input lewat aplikasi, 'env' kalau dari .env, atau None
    source = None
    if has_key:
        try:
            source = 'db' if get_setting('openrouter_api_key') else 'env'
        except Exception:
            source = 'env'
    return render_template(
        'settings.html',
        has_key=has_key,
        masked_key=mask_key(api_key) if has_key else None,
        source=source,
    )


@app.route('/save_api_key', methods=['POST'])
def save_api_key():
    """Simpan API key OpenRouter ke DB."""
    data = request.get_json(silent=True) or {}
    new_key = (data.get('api_key') or '').strip()

    if not new_key:
        return jsonify({"status": "error", "message": "API key tidak boleh kosong."}), 400
    if not new_key.startswith('sk-or-'):
        return jsonify({"status": "error", "message": "Format API key tidak valid (harus diawali 'sk-or-')."}), 400
    if len(new_key) > 200:
        return jsonify({"status": "error", "message": "API key terlalu panjang."}), 400

    # Verifikasi ke OpenRouter sebelum disimpan
    is_valid, msg = verify_api_key(new_key)
    if not is_valid:
        return jsonify({"status": "error", "message": f"API key tidak valid: {msg}"}), 400

    try:
        set_setting('openrouter_api_key', new_key)
        app.logger.info("API key OpenRouter berhasil disimpan ke DB.")
        return jsonify({
            "status": "success",
            "message": "API key tersimpan dan terverifikasi.",
            "masked_key": mask_key(new_key),
        })
    except Exception as e:
        app.logger.error(f"Gagal menyimpan API key: {e}")
        return jsonify({"status": "error", "message": "Gagal menyimpan API key."}), 500


@app.route('/clear_api_key', methods=['POST'])
def clear_api_key():
    """Hapus API key dari DB. Fallback ke .env akan tetap berfungsi jika ada."""
    try:
        delete_setting('openrouter_api_key')
        app.logger.info("API key OpenRouter dihapus dari DB.")
        return jsonify({"status": "success", "message": "API key dihapus dari aplikasi."})
    except Exception as e:
        app.logger.error(f"Gagal menghapus API key: {e}")
        return jsonify({"status": "error", "message": "Gagal menghapus API key."}), 500

@app.route('/clear_chat', methods=['POST'])
def clear_chat():
    """
    Menghapus riwayat chat dari database.
    Tidak menghapus file dari folder 'uploads' secara otomatis.
    """
    try:
        conn = get_db_connection()
        conn.execute('DELETE FROM messages')
        conn.commit()
        conn.close()
        
        # Menghapus nama file yang terakhir diunggah dari sesi (jika ada)
        session.pop('uploaded_file_name', None) 
        # Menghapus konten file yang diunggah dari sesi (jika ada dari implementasi sebelumnya)
        if 'uploaded_file_content' in session:
            del session['uploaded_file_content']

        app.logger.info("Riwayat chat berhasil dihapus.")
        return jsonify({"status": "success", "message": "Chat history cleared."})
    except Exception as e:
        app.logger.error(f"Error clearing chat history: {e}")
        return jsonify({"status": "error", "message": "Failed to clear chat history."}), 500

if __name__ == '__main__':
    # Instruksi untuk menjalankan aplikasi
    print("Jalankan aplikasi ini menggunakan 'flask run' setelah menjalankan 'flask init-db'.")