from datetime import datetime, timezone
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import select, func, or_, desc
from apscheduler.schedulers.background import BackgroundScheduler
from .database import Base, engine, get_db
from .models import Article, Journal, ScrapeLog
from .scrapers import scrape_all
from .hub import hub

scheduler = BackgroundScheduler(timezone="Asia/Jakarta")

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if not scheduler.running:
        scheduler.add_job(scrape_all, "interval", minutes=15, id="scrape_job",
                          replace_existing=True, max_instances=1, coalesce=True)
        scheduler.start()
    yield
    if scheduler.running: scheduler.shutdown(wait=False)

app = FastAPI(title="JurnalScope API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/api/health")
def health():
    return {"status":"ok", "scheduler_running":scheduler.running,
            "next_run": str(scheduler.get_job("scrape_job").next_run_time) if scheduler.get_job("scrape_job") else None}

@app.get("/api/stats")
def stats(db: Session = Depends(get_db)):
    today = datetime.now(timezone.utc).date()
    total = db.scalar(select(func.count(Article.id))) or 0
    today_count = db.scalar(select(func.count(Article.id)).where(func.date(Article.collected_at) == today)) or 0
    journals = db.scalar(select(func.count(Journal.id))) or 0
    return {"total_articles":total, "today_articles":today_count, "total_journals":journals,
            "scraper_active":scheduler.running}

@app.get("/api/articles")
def articles(q: str = "", year_from: int | None = None, year_to: int | None = None,
             category: str = "", source: str = "", limit: int = 100, offset: int = 0,
             db: Session = Depends(get_db)):
    stmt = select(Article)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Article.title.ilike(like), Article.authors.ilike(like), Article.journal_title.ilike(like)))
    if year_from is not None: stmt = stmt.where(Article.publication_year >= year_from)
    if year_to is not None: stmt = stmt.where(Article.publication_year <= year_to)
    if category: stmt = stmt.where(Article.category == category)
    if source: stmt = stmt.where(Article.source == source)
    rows = db.scalars(stmt.order_by(desc(Article.collected_at)).offset(offset).limit(min(limit, 500))).all()
    return [{"id":a.id,"title":a.title,"authors":a.authors,"journal_title":a.journal_title,"doi":a.doi,
             "url":a.url,"publication_year":a.publication_year,"source":a.source,"category":a.category} for a in rows]

@app.get("/api/logs")
def logs(limit: int = 50, db: Session = Depends(get_db)):
    rows = db.scalars(select(ScrapeLog).order_by(desc(ScrapeLog.started_at)).limit(min(limit,200))).all()
    return [{"source":x.source,"status":x.status,"found":x.found,"inserted":x.inserted,
             "message":x.message,"started_at":str(x.started_at),"finished_at":str(x.finished_at)} for x in rows]

@app.post("/api/scrape-now")
def scrape_now():
    # Menjalankan satu siklus manual; APScheduler tetap mencegah siklus terjadwal bertumpuk.
    import threading
    threading.Thread(target=scrape_all, daemon=True).start()
    return {"message":"Siklus scraping dimulai."}

@app.websocket("/ws/live")
async def live(ws: WebSocket):
    await hub.connect(ws)
    try:
        while True: await ws.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(ws)
