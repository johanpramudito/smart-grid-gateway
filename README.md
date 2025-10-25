# Smart Grid Gateway

Gateway ini menjembatani data telemetri dari perangkat IoT melalui MQTT dan meneruskannya ke REST API aplikasi Smart Grid Monitor. Skrip `gateway.py` berperan sebagai bridge yang mendengarkan topik MQTT `/device/+/telemetry`, memvalidasi payload, lalu mengirimkannya ke endpoint HTTP dengan header `X-Api-Key`.

## Fitur Utama

- Subscribes ke broker MQTT dan otomatis resubscribe saat koneksi terputus.
- Mendukung pemetaan API key per perangkat melalui variabel lingkungan `DEVICE_API_KEYS`.
- Mengirim data ke endpoint `APP_URL/api/device/telemetry` menggunakan sesi HTTP yang dapat digunakan ulang.
- Menampilkan log ringkas agar mudah dipantau lewat terminal.

## Prasyarat

- Python 3.9 atau yang lebih baru.
- Akses ke broker MQTT yang sama dengan perangkat Anda.
- Endpoint REST API yang menerima data telemetri dengan header `X-Api-Key`.

## Instalasi

1. **Klon repositori (opsional jika sudah berada di dalamnya):**
   ```bash
   git clone https://github.com/johanpramudito/smart-grid-gateway.git
   cd smart-grid-gateway
   ```
2. **Buat dan aktifkan virtual environment:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   ```
3. **Instal dependensi Python:**
   ```bash
   pip install -r requirements.txt
   ```

## Konfigurasi Lingkungan

Semua konfigurasi dibaca dari file `.env` (atau `bridge.env` jika Anda ingin memisahkan konfigurasi khusus gateway). Contoh isi `.env`:

```
APP_URL=https://app.smartgrid.local
MQTT_BROKER=test.mosquitto.org
MQTT_PORT=1883
DEVICE_API_KEYS={"ac1b15fc":"sgm_xxxxx","70f460bd":"sgm_yyyyy","df8f6261":"sgm_zzzzz","68a3fd30":"sgm_aaaaa"}
```

Keterangan variabel:

- `APP_URL`: Base URL aplikasi yang menyediakan endpoint `POST /api/device/telemetry`.
- `MQTT_BROKER`: Host broker MQTT.
- `MQTT_PORT`: Port broker (default 1883).
- `DEVICE_API_KEYS`: JSON object yang memetakan device key pada MQTT ke API key yang valid. DEVICE_API_KEYS bisa didapatkan melalui skrip node ini pada repository [smart-grid-monitor](https://github.com/johanpramudito/smart-grid-monitor/).
  ```bash
  scripts/register-device.js
  ```

> Tip: Simpan kredensial sensitif di `bridge.env`. Skrip akan memuat `bridge.env` terlebih dahulu, lalu `.env` sebagai fallback.

## Cara Menjalankan

1. Pastikan virtual environment sudah aktif dan variabel lingkungan sudah diatur.
2. Jalankan gateway:
   ```bash
   python gateway.py
   ```
3. Terminal akan menampilkan konfigurasi yang dipakai, daftar device yang sudah memiliki API key, lalu mulai mendengarkan topik `/device/+/telemetry`.

Selama berjalan, setiap payload JSON yang diterima akan dikirim ke REST API. Jika API key perangkat belum didefinisikan, gateway akan menampilkan peringatan tanpa menghentikan proses.

## Cara Kerja Singkat

1. Memuat konfigurasi dari `.env`/`bridge.env`.
2. Membuat koneksi MQTT dan subscribe ke `/device/+/telemetry`.
3. Untuk setiap pesan:
   - Parsing payload JSON.
   - Mencari API key berdasarkan device key.
   - Mengirim data ke `APP_URL/api/device/telemetry` menggunakan `requests.Session`.
4. Menampilkan log hasil pengiriman, termasuk kesalahan jaringan atau respons HTTP.

## Troubleshooting

- **Tidak ada log koneksi MQTT:** Periksa `MQTT_BROKER` dan `MQTT_PORT`, serta pastikan jaringan tidak memblokir port tersebut.
- **Peringatan `no API key mapped`:** Tambahkan device key terkait ke `DEVICE_API_KEYS`.
- **Respons HTTP 4xx/5xx:** Cek log di sisi aplikasi `APP_URL` untuk memahami alasan penolakan.

Selamat mencoba! Jika perlu mengintegrasikan perangkat baru, cukup tambahkan pasangan key baru di `DEVICE_API_KEYS` tanpa mengubah kode.
