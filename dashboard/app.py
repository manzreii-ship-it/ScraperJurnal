import os
import sys
from pathlib import Path

# Streamlit Cloud may start the app with dashboard/ as its working directory.
# Add the repository root so imports such as `backend.database` resolve.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from datetime import datetime, timezone, date
from urllib.parse import quote_plus

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, select, func, or_, desc
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()
st.set_page_config(page_title="JurnalScope", page_icon="📚", layout="wide")
st.title("📚 JurnalScope")
st.caption("Pengumpul metadata jurnal dan artikel ilmiah Indonesia")

def get_database_url():
    # Streamlit Cloud: Settings > Secrets. Local: .env
    try:
        secret_url = st.secrets.get("DATABASE_URL", "")
    except Exception:
        secret_url = ""
    return secret_url or os.getenv("DATABASE_URL", "")

@st.cache_resource
def get_session_factory(url):
    if not url:
        return None
    # Neon accepts the standard postgresql URL; normalize driver.
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    engine = create_engine(url, pool_pre_ping=True, pool_recycle=300)
    from backend.database import Base
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)

db_url = get_database_url()
SessionLocal = get_session_factory(db_url) if db_url else None

if not SessionLocal:
    st.error("DATABASE_URL belum diatur. Tambahkan connection string Neon di Streamlit Secrets.")
    st.code('DATABASE_URL = "postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require"')
    st.stop()

from backend.models import Article, Journal, ScrapeLog

def load_data(q="", year_from=None, year_to=None, category="", source="", limit=100):
    with SessionLocal() as db:
        stmt = select(Article)
        if q:
            like = f"%{q}%"
            stmt = stmt.where(or_(Article.title.ilike(like),
                                  Article.authors.ilike(like),
                                  Article.journal_title.ilike(like)))
        if year_from is not None:
            stmt = stmt.where(Article.publication_year >= year_from)
        if year_to is not None:
            stmt = stmt.where(Article.publication_year <= year_to)
        if category:
            stmt = stmt.where(Article.category == category)
        if source:
            stmt = stmt.where(Article.source == source)
        rows = db.scalars(stmt.order_by(desc(Article.collected_at)).limit(limit)).all()
        return [{
            "Judul": a.title, "Penulis": a.authors, "Jurnal": a.journal_title,
            "DOI": a.doi, "URL": a.url, "Tahun": a.publication_year,
            "Sumber": a.source, "Kategori": a.category,
            "Dikumpulkan": str(a.collected_at)
        } for a in rows]

def stats():
    with SessionLocal() as db:
        total_articles = db.scalar(select(func.count(Article.id))) or 0
        total_journals = db.scalar(select(func.count(Journal.id))) or 0
        today_count = db.scalar(
            select(func.count(Article.id)).where(func.date(Article.collected_at) == date.today())
        ) or 0
        last_log = db.scalar(select(ScrapeLog).order_by(desc(ScrapeLog.started_at)).limit(1))
        return total_articles, total_journals, today_count, last_log

page = st.sidebar.radio("Navigasi", ["Dashboard", "Pencarian Artikel", "Monitoring", "Tentang"])
if page == "Dashboard":
    total, journals, today_count, last_log = stats()
    a, b, c, d = st.columns(4)
    a.metric("Total Artikel", f"{total:,}")
    b.metric("Total Jurnal", f"{journals:,}")
    c.metric("Artikel Dikumpulkan Hari Ini", f"{today_count:,}")
    d.metric("Status Siklus Terakhir", (last_log.status.title() if last_log else "Belum ada"))
    st.caption("Data disegarkan saat halaman dibuka ulang. GitHub Actions menjalankan scraping terjadwal setiap 15 menit (best-effort).")
    if st.button("Muat ulang data"):
        st.rerun()
    st.subheader("Artikel Terbaru")
    rows = load_data(limit=30)
    if rows:
        for row in rows:
            st.markdown(f"**{row['Judul']}**")
            st.caption(f"{row['Jurnal'] or 'Jurnal tidak diketahui'} · {row['Tahun'] or 'Tahun tidak diketahui'} · {row['Sumber']}")
            st.divider()
    else:
        st.info("Belum ada artikel. Jalankan workflow scraping dari tab Actions di GitHub.")
elif page == "Pencarian Artikel":
    st.subheader("Pencarian & Filter")
    q = st.text_input("Cari judul, penulis, atau jurnal")
    x, y, z = st.columns(3)
    year_from = x.number_input("Tahun dari", 1900, 2100, 2000)
    year_to = y.number_input("Tahun sampai", 1900, 2100, 2100)
    category = z.text_input("Kategori (opsional)")
    source = st.selectbox("Sumber", ["", "Crossref", "OpenAlex"])
    rows = load_data(q, int(year_from), int(year_to), category, source, 500)
    df = pd.DataFrame(rows)
    st.write(f"{len(df)} artikel ditampilkan (maksimal 500).")
    if not df.empty:
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("Download CSV", df.to_csv(index=False).encode("utf-8-sig"),
                           "jurnalscope_articles.csv", "text/csv")
        import io
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False)
        st.download_button("Download Excel", output.getvalue(), "jurnalscope_articles.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
elif page == "Monitoring":
    st.subheader("Riwayat Scraping")
    with SessionLocal() as db:
        logs = db.scalars(select(ScrapeLog).order_by(desc(ScrapeLog.started_at)).limit(100)).all()
        log_rows = [{
            "Sumber": x.source, "Status": x.status, "Ditemukan": x.found,
            "Artikel Baru": x.inserted, "Pesan": x.message,
            "Mulai": str(x.started_at), "Selesai": str(x.finished_at)
        } for x in logs]
    if log_rows:
        st.dataframe(pd.DataFrame(log_rows), use_container_width=True, hide_index=True)
    else:
        st.info("Belum ada log scraping.")
    st.info("Untuk menjalankan scraping manual: GitHub → repository → Actions → JurnalScope Scheduled Scraper → Run workflow.")
else:
    st.subheader("Tentang JurnalScope")
    st.write("JurnalScope mengumpulkan metadata bibliografi dari Crossref, OpenAlex, dan endpoint OAI-PMH/OJS yang dikonfigurasi.")
    st.write("Jumlah jurnal dihitung terpisah dari jumlah artikel. DOI/URL digunakan untuk mengurangi duplikasi.")
    st.write("GitHub Actions menjalankan siklus terjadwal; Streamlit menampilkan data dari Neon PostgreSQL.")
    st.warning("Jadwal GitHub Actions bukan layanan 24/7 yang dijamin. Eksekusi dapat terlambat atau terlewat, dan kuota gratis tetap berlaku.")
