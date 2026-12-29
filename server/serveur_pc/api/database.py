import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Charge server/.env en priorité, puis un éventuel .env à la racine du dépôt
_SERVER_ENV = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(_SERVER_ENV)
load_dotenv()

# Utilise DATABASE_URL (PostgreSQL) si défini, sinon bascule sur SQLite local
DATABASE_URL = os.getenv("DATABASE_URL")

if DATABASE_URL:
    # SQLAlchemy attend le schéma postgresql:// et non postgres://
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

    engine = create_engine(DATABASE_URL)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    DB_PATH = os.path.join(BASE_DIR, "trackwatch.db")
    DATABASE_URL = f"sqlite:///{DB_PATH}"

    engine = create_engine(
        DATABASE_URL, connect_args={"check_same_thread": False}
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# Dépendance FastAPI fournissant une session SQLAlchemy par requête
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
