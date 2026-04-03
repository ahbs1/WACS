# 🤖 WACS (WhatsApp AI Agent Course)

Proyek ini adalah implementasi sistem agen AI canggih di WhatsApp. Agen (AI Companion) ini dirancang menggunakan arsitektur workflow yang mampu memproses teks, gambar, suara, serta memiliki sistem memori jangka panjang (Long-term Memory) agar mampu mengingat detail obrolan di kemudian hari.

---

## 🏗️ Arsitektur Proyek

Sistem dibangun menggunakan ekosistem Modern AI Agent dan memiliki beberapa modul utama yang mengatur alur kerjanya:

1. **Graph (LangGraph) - `src/ai_companion/graph`**: Otak utama dari agen ini. Menggunakan LangGraph untuk mengatur workflow agen (state, nodes, dan edges) yang menangani pesan konteks, memanggil tools, dan memberikan respon akhir.
2. **Modules - `src/ai_companion/modules`**: Bagian ini berisi fungsionalitas utama agen, yaitu:
    - `image`: Kemampuan untuk membaca gambar (Vision / VLM) dan menciptakan gambar (Image Generation).
    - `speech`: Mengonversi pesan suara ke teks (STT via Whisper) dan teks ke suara (TTS via ElevenLabs).
    - `memory`: Sistem memori jangka panjang agent menggunakan *Vector Store* (seperti Qdrant atau pgvector) sehingga agen tetap mengingat preferensi atau obrolan lampau dengan interaksi Anda.
    - `handoff`: Sub-sistem integrasi pengaturan rute agen (mengarahkan pesan).
    - `schedules`: Pembuatan penjadwalan / *context generation* (misalnya bot menyapa Anda secara rutin).
3. **Interfaces - `src/ai_companion/interfaces/whatsapp`**: Bertugas menghubungkan engine AI (*core system*) ini ke WhatsApp. Mengatur webhook, endpoint FastAPI, dan pengelolaan logic WhatsApp Client / *Neonize*.
4. **Core - `src/ai_companion/core`**: Berisi konfigurasi prompt, object bot configuration, exception logic, dll.

**Infrastruktur Sistem:**
- **FastAPI**: Endpoint utama untuk webhook API.
- **Postgres (pgvector)**: Database untuk menyimpan percakapan dan metadata *memory* AI.
- **Docker & Docker Compose**: Orkestrator infrastruktur - memudahkan deployment aplikasi secara instan ke dalam container server.

---

## 🚀 Cara Instalasi dan Penggunaan di Server

Jika Anda ingin mendeploy atau menjalankan WACS di Virtual Private Server (VPS) / Cloud Server Anda (seperti Ubuntu/Debian), ikuti langkah-langkah praktis dan fundamental berikut:

### 1. Persiapan Server
Pastikan Server sudah terinstall **Git**, **Docker**, dan **Docker Compose plugin**.
Jika belum menginstal Docker, Anda dapat menginstalnya di server Ubuntu/Linux dengan perintah:
```bash
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh
```

### 2. Clone Repositori
Silakan *clone* repository kode ke server Anda dan masuk ke foldernya:
```bash
git clone https://github.com/ahbs1/WACS.git
cd WACS
```

### 3. Konfigurasi Server (`.env`)
Sistem ini membutuhkan beberapa *Credential Key* (Opsional menyesuaikan tools yang akan Anda nyalakan, misal Groq/OpenAI, ElevenLabs, atau WhatsApp API Token).
Karena default repository menyembunyikan passkeys kita, buat file environment anda (jika ada file `.env.example`, Anda bisa meng-copynya):
```bash
cat <<EOF > .env
GROQ_API_KEY=""
ELEVENLABS_API_KEY=""
TOGETHER_API_KEY=""
OPENAI_API_KEY=""
DATABASE_URL="postgresql://wacs:wacs@postgres:5432/wacs"
WHATSAPP_TOKEN=""
WHATSAPP_PHONE_NUMBER_ID=""
EOF
```
Catatan: Silakan isikan kredensial yang Anda butuhkan (seperti OPENAI_API_KEY) dengan menggunakan editor `nano`. 

### 4. Menjalankan Layanan (Docker Compose)
Untuk merakit *system image* dan menyalakan server secara utuh, jalankan perintah ini di direktori project:
```bash
docker compose up -d --build
```
Proses *build* dapat memakan waktu selama instruksi. Setelah selesai, perintah di atas akan secara *background* menjalankan komponen ini:
- `postgres`: Database pada port `5432`.
- `wacs`: FastAPI Bot Backend pada port `8080`.

Tandanya backend WhatsApp agen Anda telah siap berjalan di IP Server Publik Anda pada port `8080`.

### 5. Mengatur Webhook Web
Berikan IP Publik server Anda di platform Webhook / API WhatsApp Dashboard mengarah ke API webhook server Anda (IP Anda diikuti dengan path `/`), sehingga setiap kali ada pesan datang ke nomor tersebut, server Agent LangGraph Anda siap memberikan respons mutakhir yang pintar!

### Command Manajemen Server:
- **Melihat status kontainer aktif:** `docker compose ps`
- **Melihat Log Aplikasi Bot secara *Realtime*:** `docker compose logs -f wacs`
- **Menghentikan Server Sementara:** `docker compose down`
- **Me-Restart Server:** `docker compose restart`

---
*Powered by Modern AI Tech Stack and Automation.*