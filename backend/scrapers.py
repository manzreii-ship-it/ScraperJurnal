import os, time, random, yaml, requests, xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from .database import SessionLocal
from .models import Article, Journal, ScrapeLog
from .hub import publish_from_sync

USER_AGENT = os.getenv("USER_AGENT", "JurnalScope/1.0 (metadata research)")
HEADERS = {"User-Agent": USER_AGENT, "Accept": "application/json, application/xml"}
TIMEOUT = 25

def clean_doi(value):
    if not value: return None
    value = str(value).strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if value.lower().startswith(prefix): value = value[len(prefix):]
    return value.lower() or None

def year_from_date(parts):
    try: return int(parts[0])
    except Exception: return None

def load_sources():
    path = Path("config/sources.yaml")
    if not path.exists(): return []
    return yaml.safe_load(path.read_text(encoding="utf-8")).get("sources", [])

def crossref_fetch(cfg, limit):
    url = "https://api.crossref.org/works"
    params = {"query": cfg.get("query", "Indonesia"), "rows": min(limit, 100), "select": "DOI,title,author,container-title,published,URL,abstract,publisher"}
    data = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT).json()
    for x in data.get("message", {}).get("items", []):
        title = (x.get("title") or [""])[0]
        if not title: continue
        authors = ", ".join(" ".join(filter(None, [a.get("given"), a.get("family")])) for a in x.get("author", [])) or None
        date = x.get("published", {}).get("date-parts", [[None]])[0]
        yield dict(title=title, authors=authors, journal_title=(x.get("container-title") or [None])[0],
                   doi=clean_doi(x.get("DOI")), url=x.get("URL"), publication_year=year_from_date(date),
                   source="Crossref", publisher=x.get("publisher"))

def openalex_fetch(cfg, limit):
    url = "https://api.openalex.org/works"
    params = {"search": cfg.get("query", "Indonesia"), "per-page": min(limit, 100),
              "select": "id,doi,title,publication_year,authorships,primary_location"}
    data = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT).json()
    for x in data.get("results", []):
        title = x.get("title")
        if not title: continue
        authors = ", ".join(a.get("author", {}).get("display_name", "") for a in x.get("authorships", [])) or None
        loc = x.get("primary_location") or {}
        src = loc.get("source") or {}
        yield dict(title=title, authors=authors, journal_title=src.get("display_name"),
                   doi=clean_doi(x.get("doi")), url=x.get("id"),
                   publication_year=x.get("publication_year"), source="OpenAlex")

def oai_pmh_fetch(cfg, limit):
    base = cfg["base_url"]
    params = {"verb": "ListRecords", "metadataPrefix": cfg.get("metadata_prefix", "oai_dc")}
    if cfg.get("set"): params["set"] = cfg["set"]
    count = 0
    while count < limit:
        root = ET.fromstring(requests.get(base, params=params, headers=HEADERS, timeout=TIMEOUT).text)
        ns = {"oai": "http://www.openarchives.org/OAI/2.0/", "dc": "http://purl.org/dc/elements/1.1/"}
        for rec in root.findall(".//oai:record", ns):
            md = rec.find("oai:metadata", ns)
            if md is None: continue
            get = lambda tag: [e.text for e in md.findall(".//dc:"+tag, ns) if e.text]
            titles, creators, dates, ids, sources = get("title"), get("creator"), get("date"), get("identifier"), get("source")
            title = titles[0] if titles else None
            if not title: continue
            year = None
            if dates:
                try: year = int(dates[0][:4])
                except Exception: pass
            url = next((v for v in ids if v.startswith("http")), None)
            yield dict(title=title, authors=", ".join(creators) or None,
                       journal_title=(sources[0] if sources else cfg.get("id")),
                       url=url, publication_year=year, source=f"OJS:{cfg.get('id')}")
            count += 1
            if count >= limit: return
        token = root.find(".//oai:resumptionToken", ns)
        if token is None or not token.text: return
        params = {"verb": "ListRecords", "resumptionToken": token.text}
        time.sleep(random.uniform(1.0, 2.5))

def scrape_all():
    limit = int(os.getenv("MAX_RESULTS_PER_SOURCE", "100"))
    for cfg in load_sources():
        if not cfg.get("enabled", False): continue
        source_id = cfg.get("id", cfg.get("type", "source"))
        db = SessionLocal()
        log = ScrapeLog(source=source_id, status="running")
        db.add(log); db.commit()
        try:
            kind = cfg.get("type")
            fetcher = {"crossref": crossref_fetch, "openalex": openalex_fetch, "oai_pmh": oai_pmh_fetch}.get(kind)
            if not fetcher: raise ValueError(f"Tipe sumber tidak dikenal: {kind}")
            found = inserted = 0
            for item in fetcher(cfg, limit):
                found += 1
                time.sleep(random.uniform(0.15, 0.45))
                doi, url = clean_doi(item.get("doi")), item.get("url")
                if (doi and db.scalar(select(Article.id).where(Article.doi == doi))) or (url and db.scalar(select(Article.id).where(Article.url == url))):
                    continue
                journal_title = item.get("journal_title")
                journal_id = None
                if journal_title:
                    journal = db.scalar(select(Journal).where(Journal.title == journal_title))
                    if not journal:
                        journal = Journal(title=journal_title, publisher=item.get("publisher"), source=item["source"])
                        db.add(journal); db.flush()
                    journal_id = journal.id
                article = Article(title=item["title"], authors=item.get("authors"), journal_title=journal_title,
                    journal_id=journal_id, doi=doi, url=url, publication_year=item.get("publication_year"),
                    source=item["source"], category=cfg.get("category"))
                db.add(article)
                try:
                    db.commit(); inserted += 1
                    publish_from_sync({"type":"article_new", "article":{"id":article.id, "title":article.title,
                        "journal_title":article.journal_title, "publication_year":article.publication_year, "source":article.source}})
                except IntegrityError:
                    db.rollback()
            log.status, log.found, log.inserted = "success", found, inserted
            log.message = "Siklus selesai."
        except Exception as e:
            db.rollback()
            log.status, log.message = "error", str(e)[:2000]
        finally:
            log.finished_at = datetime.now(timezone.utc)
            db.add(log); db.commit(); db.close()
