import os, time, requests, pandas as pd, streamlit as st
from dotenv import load_dotenv

load_dotenv()
API = os.getenv("API_BASE_URL", "http://localhost:8000")
st.set_page_config(page_title="JurnalScope", page_icon="📚", layout="wide")
st.title("📚 JurnalScope")
st.caption("Indonesian Journal & Article Metadata Collector")

def get(path, params=None):
    try:
        r = requests.get(API + path, params=params, timeout=8); r.raise_for_status(); return r.json()
    except Exception as e:
        st.error(f"API belum terhubung: {e}")
        return None

page = st.sidebar.radio("Navigasi", ["Dashboard", "Pencarian Artikel", "Monitoring", "Tentang"])
if page == "Dashboard":
    stats = get("/api/stats") or {}
    a,b,c,d = st.columns(4)
    a.metric("Total Artikel", stats.get("total_articles", 0))
    b.metric("Artikel Hari Ini", stats.get("today_articles", 0))
    c.metric("Total Jurnal", stats.get("total_journals", 0))
    d.metric("Mesin Scraper", "Aktif" if stats.get("scraper_active") else "Tidak aktif")
    if st.button("Jalankan Scraping Sekarang"):
        try:
            requests.post(API+"/api/scrape-now", timeout=5); st.success("Scraping dimulai.")
        except Exception as e: st.error(str(e))
    st.subheader("Live Feed Artikel Terbaru")
    st.caption("Daftar diperbarui otomatis setiap 15 detik; WebSocket tersedia pada endpoint /ws/live.")
    placeholder = st.empty()
    for _ in range(1):
        rows = get("/api/articles", {"limit":30}) or []
        with placeholder.container():
            if rows:
                for row in rows:
                    st.markdown(f"**{row['title']}**")
                    st.caption(f"{row.get('journal_title') or 'Jurnal tidak diketahui'} · {row.get('publication_year') or 'Tahun tidak diketahui'} · {row['source']}")
                    st.divider()
            else: st.info("Belum ada artikel. Pastikan sumber diaktifkan pada config/sources.yaml.")
    st.info("Dashboard melakukan refresh berkala. Backend tetap mengumpulkan data meskipun dashboard tidak dibuka, selama server backend aktif.")
elif page == "Pencarian Artikel":
    st.subheader("Pencarian & Filter")
    q = st.text_input("Cari judul, penulis, atau jurnal")
    x,y,z = st.columns(3)
    year_from = x.number_input("Tahun dari", min_value=1900, max_value=2100, value=2000)
    year_to = y.number_input("Tahun sampai", min_value=1900, max_value=2100, value=2100)
    category = z.text_input("Kategori (opsional)")
    source = st.selectbox("Sumber", ["", "Crossref", "OpenAlex"])
    rows = get("/api/articles", {"q":q,"year_from":year_from,"year_to":year_to,
                                  "category":category,"source":source,"limit":500}) or []
    df = pd.DataFrame(rows)
    st.write(f"{len(df)} artikel ditemukan")
    if not df.empty:
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("Download CSV", df.to_csv(index=False).encode("utf-8-sig"),
                           "jurnalscope_articles.csv", "text/csv")
        xlsx = __import__("io").BytesIO()
        with pd.ExcelWriter(xlsx, engine="openpyxl") as writer: df.to_excel(writer, index=False)
        st.download_button("Download Excel", xlsx.getvalue(), "jurnalscope_articles.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
elif page == "Monitoring":
    st.subheader("Riwayat Scraping")
    logs = get("/api/logs", {"limit":100}) or []
    if logs: st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)
    else: st.info("Belum ada riwayat scraping.")
    st.subheader("Status API")
    health = get("/api/health")
    if health: st.json(health)
else:
    st.subheader("Tentang JurnalScope")
    st.write("JurnalScope mengumpulkan metadata bibliografi artikel ilmiah dari layanan metadata dan endpoint OAI-PMH jurnal yang dikonfigurasi pengguna.")
    st.write("Sistem memisahkan entitas jurnal dan artikel, memeriksa DOI/URL untuk mengurangi duplikasi, menyediakan pencarian rentang tahun, ekspor, log, scheduler, dan live feed.")
    st.write("Teknologi: Python, Streamlit, FastAPI, SQLAlchemy, APScheduler, WebSocket, Crossref, OpenAlex, dan OAI-PMH.")
