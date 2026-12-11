from backend.database import Base, engine
from backend.scrapers import scrape_all

if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    scrape_all()
