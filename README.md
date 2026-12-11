# JurnalScope V1 — Indonesian Journal Scraper

Proyek baru dari nol. Dashboard Streamlit, API FastAPI, WebSocket live feed,
APScheduler, SQLAlchemy, dan SQLite default (bisa diganti PostgreSQL).

## Fitur V1
- Dashboard artikel dan jurnal dengan statistik terpisah.
- Live feed melalui WebSocket (dashboard melakukan polling API sebagai fallback).
- Scheduler setiap 15 menit; aktif selama proses backend hidup.
- Sumber metadata: Crossref, OpenAlex, dan OAI-PMH/OJS.
- Anti-duplikasi DOI/URL, pencarian, filter tahun dari–sampai, kategori, sumber.
- Ekspor CSV dan Excel.
- Log proses scraping dan halaman Tentang.

## Menjalankan secara lokal

Python 3.10+ direkomendasikan.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env   # Windows; Linux/macOS: cp .env.example .env
```

Terminal 1 — backend + scheduler:
```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Terminal 2 — dashboard:
```bash
streamlit run dashboard/app.py
```

Buka URL Streamlit yang ditampilkan. API tersedia di `http://localhost:8000/docs`.

## Menambahkan target OJS
Edit `config/sources.yaml`. Masukkan URL OJS yang menyediakan endpoint OAI-PMH,
biasanya `https://domain-jurnal/oai`. Pastikan endpoint benar-benar diizinkan
untuk diakses dan patuhi kebijakan situs. Jangan menambahkan target yang
memerlukan login atau membatasi pengambilan otomatis.

## PostgreSQL
Ubah `DATABASE_URL` di `.env`, contoh:
`postgresql+psycopg://user:password@localhost:5432/jurnalscope`

SQLite dipakai secara default agar langsung bisa dicoba. Untuk server 24/7,
gunakan PostgreSQL dan jalankan backend sebagai service/container yang selalu aktif.

## Catatan operasional
- APScheduler berjalan di proses backend, bukan di browser. Jika backend mati,
  jadwal juga berhenti. Gunakan VPS/service manager atau Docker restart policy.
- WebSocket mengirim event ketika artikel baru disimpan. Dashboard juga refresh
  berkala sebagai fallback.
- Crossref/OpenAlex adalah agregator metadata, bukan katalog lengkap seluruh
  jurnal Indonesia. Hasil bergantung pada metadata yang tersedia dan query.
- SINTA tidak di-scrape otomatis pada V1. Kolom akreditasi tersedia untuk
  pengisian/impor data yang memiliki dasar sumber resmi. Jangan menganggap
  peringkat kosong sebagai tidak terakreditasi.
- Gunakan interval dan batas hasil secara wajar; identitas User-Agent dicantumkan.
