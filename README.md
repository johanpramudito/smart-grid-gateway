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

## Containerization

### Build & test image locally

1. Pastikan `DEVICE_API_KEYS` dan variabel lain tersedia sebagai variabel lingkungan (atau file `.env` hanya untuk pengujian lokal).
2. Bangun image:
   ```bash
   docker build -t smart-grid-gateway:latest .
   ```
3. Jalankan container lokal untuk uji coba:
   ```bash
   docker run --rm -p 8000:8000 --env-file .env smart-grid-gateway:latest
   ```
   Endpoint health-check tersedia di `http://localhost:8000/`.

> **Catatan:** Jangan commit `.env` atau `bridge.env`. File tersebut sudah dikecualikan di `.dockerignore`.

## Deploy ke Azure Container Apps

Langkah berikut mengasumsikan Anda sudah login ke Azure CLI (`az login`) dan memiliki Resource Group aktif.

1. **Buat Azure Container Registry (opsional jika belum ada):**
   ```bash
   az acr create \
     --resource-group <resource-group> \
     --name <acr-name> \
     --sku Basic
   ```
2. **Bangun dan push image ke ACR:**
   ```bash
   az acr build --registry <acr-name> --image smart-grid-gateway:latest .
   ```
   Atau bangun lokal lalu push:
   ```bash
   docker build -t <acr-name>.azurecr.io/smart-grid-gateway:latest .
   az acr login --name <acr-name>
   docker push <acr-name>.azurecr.io/smart-grid-gateway:latest
   ```
3. **Siapkan Container Apps Environment (sekali saja per group):**
   ```bash
   az containerapp env create \
     --name <aca-env-name> \
     --resource-group <resource-group> \
     --location <azure-region>
   ```
4. **Ambil kredensial ACR:**
   ```bash
   az acr credential show --name <acr-name> --resource-group <resource-group>
   ```
   Simpan `username` dan `passwords[0].value` untuk parameter template.
5. **Deploy Container App memakai Bicep:**
   ```bash
   az deployment group create \
     --resource-group <resource-group> \
     --template-file deploy/containerapp.bicep \
     --parameters \
       containerAppName=smart-grid-gateway \
       managedEnvName=<aca-env-name> \
       containerImage=<acr-name>.azurecr.io/smart-grid-gateway:latest \
       containerRegistryServer=<acr-name>.azurecr.io \
       containerRegistryUsername=<acr-username> \
       containerRegistryPassword=<acr-password> \
       appUrl=https://app.smartgrid.local \
       deviceApiKeys='{"ac1b15fc":"sgm_xxxxx","70f460bd":"sgm_yyyyy"}'
   ```
   Parameter opsional:
   - `mqttBroker` (default `test.mosquitto.org`)
   - `mqttPort` (default `1883`)
   - `minReplicas` / `maxReplicas` untuk mengontrol skala.

Container App akan mengekspos port 8000 secara publik. Anda bisa memverifikasi status lewat:
   ```bash
   az containerapp show --name smart-grid-gateway --resource-group <resource-group> --query properties.configuration.ingress.fqdn -o tsv
   ```

### Otomasi dengan GitHub Actions

1. Konfigurasikan secret repo GitHub Anda agar workflow `Build and Deploy (Azure Container Apps)` bisa login ke Azure dan mengisi parameter Bicep:
   - `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` - kredensial federated workload identity/service principal.
   - `AZURE_ACR_NAME`, `AZURE_ACR_USERNAME`, `AZURE_ACR_PASSWORD` - detail ACR untuk push image dan auth Container App.
   - `AZURE_RESOURCE_GROUP`, `AZURE_CONTAINERAPP_NAME`, `AZURE_CONTAINERAPP_ENV` - resource target.
   - `AZURE_APP_URL`, `AZURE_DEVICE_API_KEYS` - nilai konfigurasi runtime.
   - Opsional: `AZURE_MQTT_BROKER`, `AZURE_MQTT_PORT`, `AZURE_ACA_MIN_REPLICAS`, `AZURE_ACA_MAX_REPLICAS`.
2. Push ke branch `main` (atau jalankan manual lewat tab *Actions*). Workflow akan:
   - Build image menggunakan Docker, push ke `<ACR_NAME>.azurecr.io`.
   - Men-deploy template `deploy/containerapp.bicep` dengan tag image terbaru.

## Troubleshooting

- **Tidak ada log koneksi MQTT:** Periksa `MQTT_BROKER` dan `MQTT_PORT`, serta pastikan jaringan tidak memblokir port tersebut.
- **Peringatan `no API key mapped`:** Tambahkan device key terkait ke `DEVICE_API_KEYS`.
- **Respons HTTP 4xx/5xx:** Cek log di sisi aplikasi `APP_URL` untuk memahami alasan penolakan.

Selamat mencoba! Jika perlu mengintegrasikan perangkat baru, cukup tambahkan pasangan key baru di `DEVICE_API_KEYS` tanpa mengubah kode.
