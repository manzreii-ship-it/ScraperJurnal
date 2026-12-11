# JurnalScope V1 — GitHub Actions + Streamlit + Neon (tanpa Render)

Versi ini dirancang untuk deployment gratis tanpa Render:
- GitHub: menyimpan kode dan menjalankan scraping terjadwal melalui GitHub Actions.
- Streamlit Community Cloud: menjalankan dashboard.
- Neon: menyimpan data PostgreSQL.
- Tidak membutuhkan Render, VPS, atau kartu pembayaran Render.

## Catatan penting tentang gratis
Untuk repository **public**, GitHub Actions menyediakan kuota runner standar gratis. Workflow berjalan tiap 15 menit sebagai jadwal best-effort, bukan proses 24/7. GitHub dapat menunda jadwal saat sibuk; kuota dan kebijakan layanan dapat berubah. Neon dan Streamlit juga memiliki batas free tier. Jangan menganggap ini jaminan scraping tanpa henti.

## Deploy

### A. GitHub
1. Buat repository public bernama `JurnalScope-V1`.
2. Upload semua isi folder ZIP ini ke root repository (termasuk folder `.github`).
3. Buka Settings → Secrets and variables → Actions → New repository secret.
4. Name: `DATABASE_URL`.
5. Value: connection string Neon (gunakan pooled connection string jika tersedia; SSL aktif).
6. Simpan.

### B. Neon
1. Buat project PostgreSQL di Neon.
2. Salin connection string dari tombol Connect.
3. Simpan string itu sebagai GitHub Actions secret `DATABASE_URL`.
4. Jangan menaruh password database langsung di file kode atau repository.

### C. Jalankan scraper
1. Buka tab Actions di repository GitHub.
2. Jika diminta, aktifkan GitHub Actions.
3. Pilih `JurnalScope Scheduled Scraper`.
4. Tekan `Run workflow` untuk tes pertama.
5. Buka hasil run dan pastikan status hijau.
6. Setelah itu GitHub mencoba menjalankan workflow setiap 15 menit. Jadwal bisa terlambat/terlewat; cek tab Actions.

### D. Deploy dashboard Streamlit
1. Buka Streamlit Community Cloud dan login dengan GitHub.
2. Create app, pilih repository `JurnalScope-V1`, branch `main`.
3. Main file path: `dashboard/app.py`.
4. Sebelum/atau sesudah deploy, buka App Settings → Secrets.
5. Isi:
   ```toml
   DATABASE_URL = "postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require"
   ```
   Gunakan connection string Neon. Jangan bagikan secret ini.
6. Deploy/reboot app.

## Mengubah sumber OJS
Edit `config/sources.yaml`, tambahkan endpoint OAI-PMH resmi yang memang mengizinkan akses otomatis. Hindari request berlebihan dan patuhi ketentuan situs.

## Lokal
`pip install -r requirements.txt`
Set `DATABASE_URL` di `.env` (SQLite default untuk uji lokal).
Jalankan dashboard: `streamlit run dashboard/app.py`
Jalankan satu siklus scraping manual: `python run_scraper.py`

## Batasan fitur saat ini
- Sumber yang aktif secara default: Crossref dan OpenAlex. OAI-PMH/OJS tersedia sebagai konfigurasi manual.
- Ini pencarian metadata, bukan katalog lengkap seluruh jurnal Indonesia.
- SINTA/accreditation belum diambil otomatis; kolomnya hanya disediakan.
- Dashboard membaca database langsung dan memuat ulang saat halaman di-refresh; WebSocket tidak digunakan pada arsitektur GitHub Actions.
- Statistik jurnal dihitung terpisah, tetapi jurnal baru dikenali dari metadata artikel yang masuk. Belum ada crawler direktori jurnal mandiri.
