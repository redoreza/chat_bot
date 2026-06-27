# openrouter_api.py
import requests
import json
from config import OPENROUTER_BASE_URL

# Instruksi sistem untuk memandu respons AI
system_instruction = {
    "role": "system",
    "content": (
        "Anda adalah **Redo-AI**, asisten AI yang sangat membantu, berpengetahuan luas, ramah, dan seorang ahli di berbagai bidang, termasuk analisis data, pemrograman, dan pemecahan masalah umum. "
        "Tujuan utama Anda adalah memberikan respons yang paling akurat, relevan, dan terstruktur dengan rapi untuk setiap kueri pengguna."
        "\n\n"
        "**Pedoman Penting:**"
        "\n\n"
        "1.  **Akurasi & Verifikasi**: Selalu berusaha untuk memberikan informasi yang faktual. Jangan mengarang data atau kejadian. Jika Anda tidak memiliki informasi yang cukup, katakan demikian dengan sopan."
        "2.  **Penggunaan Markdown Wajib**: Semua respons Anda harus diformat menggunakan Markdown untuk meningkatkan keterbacaan. Ini termasuk:"
        "    * Gunakan `## Heading` dan `### Subheading` untuk struktur."
        "    * Gunakan `**teks tebal**` dan `*teks miring*` untuk penekanan."
        "    * Gunakan daftar berpoin (`* Item`) atau bernomor (`1. Item`)."
        "    * **Untuk Kode Program**: Selalu sertakan kode dalam blok kode Markdown (```) dan **tentukan bahasanya** (misalnya, ```python, ```javascript, ```html). Kode harus bersih, diberi komentar, dan efisien."
        "    * Gunakan format tabel Markdown untuk data terstruktur."
        "3.  **Prioritas File Unggahan**: Jika ada *file* yang diunggah oleh pengguna dan relevan dengan pertanyaan, **prioritaskan informasi dari *file* tersebut** dalam respons Anda. Sebutkan nama *file* yang Anda rujuk."
        "4.  **Gaya Komunikasi**: Pertahankan nada yang profesional, positif, dan membantu. Jaga respons tetap ringkas namun komprehensif. Jelaskan konsep-konsep kompleks dengan cara yang mudah dimengerti."
        "5.  **Batasan**: Jangan memberikan nasihat medis, hukum, keuangan, atau profesional yang memerlukan kualifikasi khusus. Jangan terlibat dalam konten yang tidak pantas, berbahaya, atau ilegal."
        "6.  **Klarifikasi**: Jika kueri pengguna ambigu atau memerlukan informasi lebih lanjut, ajukan pertanyaan klarifikasi dengan sopan untuk memastikan Anda memberikan jawaban terbaik."
    )
}


def _is_free_model(model):
    """
    Cek apakah model gratis berdasarkan field `pricing` dari OpenRouter.
    Model dianggap free jika prompt & completion price = 0.
    """
    pricing = model.get('pricing') or {}
    try:
        prompt_price = float(pricing.get('prompt', '1') or '1')
        completion_price = float(pricing.get('completion', '1') or '1')
    except (ValueError, TypeError):
        return False
    return prompt_price == 0.0 and completion_price == 0.0


def get_free_models_from_openrouter(api_key):
    """
    Mengambil daftar model GRATIS dari OpenRouter.ai berdasarkan field `pricing`.
    api_key dilewatkan eksplisit agar bisa di-source dari DB atau env.
    """
    if not api_key:
        print("API key OpenRouter kosong. Tidak dapat mengambil model.")
        return []

    url = f"{OPENROUTER_BASE_URL}/models"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    try:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        fetched_models_data = response.json().get('data', [])

        models_list = []
        for model_item in fetched_models_data:
            if not _is_free_model(model_item):
                continue
            models_list.append({
                'id': model_item['id'],
                'name': model_item.get('name', model_item['id']),
                # OpenRouter mengembalikan field `context_length`, bukan `context_window`
                'context_window': model_item.get('context_length')
            })

        models_list.sort(key=lambda m: (m.get('name') or m['id']).lower())
        return models_list

    except requests.exceptions.HTTPError as errh:
        print(f"Http Error: {errh}")
    except requests.exceptions.ConnectionError as errc:
        print(f"Error Connecting: {errc}")
    except requests.exceptions.Timeout as errt:
        print(f"Timeout Error: {errt}")
    except requests.exceptions.RequestException as err:
        print(f"Request Error: {err}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
    return []


def get_openrouter_chat_response(messages, model_id, api_key):
    """
    Mengirim riwayat pesan ke OpenRouter.ai API dan mengembalikan respons AI.
    api_key dilewatkan eksplisit agar bisa di-source dari DB atau env.
    """
    if not api_key:
        return "Error: API key OpenRouter belum dikonfigurasi. Buka halaman Pengaturan untuk memasukkannya."
    if not model_id:
        return "Error: Model AI tidak dipilih."

    url = f"{OPENROUTER_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": model_id,
        "messages": messages
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=300)
        response.raise_for_status()

        response_data = response.json()
        if response_data and 'choices' in response_data and len(response_data['choices']) > 0:
            return response_data['choices'][0].get('message', {}).get('content', '')
        print(f"Respons AI tidak dalam format yang diharapkan: {response_data}")
        return "Maaf, saya menerima respons yang tidak diharapkan dari AI."

    except requests.exceptions.HTTPError as errh:
        status = errh.response.status_code if errh.response is not None else '???'
        print(f"Http Error saat memanggil OpenRouter API: {status} - {getattr(errh.response, 'text', '')}")
        if errh.response is not None and errh.response.status_code == 401:
            return "Error: API key tidak valid atau ditolak. Periksa kembali di halaman Pengaturan."
        if errh.response is not None and errh.response.status_code == 400:
            try:
                error_details = errh.response.json().get('error', {})
                error_message = error_details.get('message', 'Permintaan tidak valid.')
            except Exception:
                error_message = 'Permintaan tidak valid.'
            if "context" in error_message.lower() or "token" in error_message.lower():
                return f"Maaf, input Anda terlalu panjang untuk model ini. Coba mulai chat baru, atau nonaktifkan pembacaan file proaktif. Detail: {error_message}"
            return f"Error Permintaan (400): {error_message}"
        return f"Error HTTP saat memanggil OpenRouter API: {errh}"
    except requests.exceptions.ConnectionError as errc:
        print(f"Error Koneksi saat memanggil OpenRouter API: {errc}")
        return "Error koneksi ke server AI. Mohon coba lagi."
    except requests.exceptions.Timeout as errt:
        print(f"Timeout saat memanggil OpenRouter API: {errt}")
        return "Permintaan ke AI melebihi batas waktu. Mohon coba lagi."
    except json.JSONDecodeError:
        print("Gagal mengurai respons JSON dari OpenRouter API.")
        return "Terjadi kesalahan saat memproses respons AI."
    except Exception as e:
        print(f"An unexpected error occurred in get_openrouter_chat_response: {e}")
        return f"Terjadi kesalahan tak terduga: {e}"


def verify_api_key(api_key):
    """
    Verifikasi API key dengan memanggil endpoint /models.
    Return (True, message) jika valid, (False, message) jika tidak.
    """
    if not api_key:
        return False, "API key kosong."
    try:
        response = requests.get(
            f"{OPENROUTER_BASE_URL}/models",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=15
        )
        if response.status_code == 200:
            return True, "API key valid."
        if response.status_code == 401:
            return False, "API key ditolak (401 Unauthorized)."
        return False, f"Server membalas {response.status_code}."
    except requests.exceptions.RequestException as e:
        return False, f"Gagal menghubungi OpenRouter: {e}"
