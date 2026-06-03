"""
SQLAlchemy ORM models — production-ready configuration.

Key changes for scalability:
- WAL mode enabled: allows concurrent reads while writing (critical for 100+ users)
- Connection pool: QueuePool with 20 connections, 40 overflow
- Pool pre-ping: detects stale connections before using them
- SQLite pragmas: tuned for concurrent access
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, event, text
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import QueuePool

Base = declarative_base()

DATABASE_URL = "sqlite:///./data/shipping.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={
        "check_same_thread": False,
        "timeout": 30,           # wait up to 30s if DB is locked
    },
    poolclass=QueuePool,
    pool_size=20,                # 20 persistent connections
    max_overflow=40,             # up to 40 extra under load
    pool_pre_ping=True,          # test connection before using
    pool_recycle=3600,           # recycle connections every hour
)


@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_conn, connection_record):
    """
    Set SQLite performance pragmas on every new connection.
    WAL mode is the single biggest win for concurrent users —
    readers never block writers and writers never block readers.
    """
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")       # concurrent reads + writes
    cursor.execute("PRAGMA synchronous=NORMAL")      # faster writes, still safe
    cursor.execute("PRAGMA cache_size=-64000")       # 64MB page cache
    cursor.execute("PRAGMA temp_store=MEMORY")       # temp tables in RAM
    cursor.execute("PRAGMA mmap_size=268435456")     # 256MB memory-mapped I/O
    cursor.execute("PRAGMA busy_timeout=30000")      # 30s busy timeout
    cursor.close()


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables and apply schema."""
    Base.metadata.create_all(bind=engine)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class TonnageRecord(Base):
    __tablename__ = "tonnage_records"

    id             = Column(Integer, primary_key=True, index=True)
    vessel_name    = Column(String(200), nullable=True, index=True)
    account_name   = Column(String(200), nullable=True, index=True)
    open_port      = Column(String(200), nullable=True, index=True)
    open_date      = Column(String(100), nullable=True)
    vessel_type    = Column(String(100), nullable=True, default="BULK CARRIER")
    vessel_size_dwt = Column(Integer, nullable=True)
    built_year     = Column(Integer, nullable=True)
    flag           = Column(String(100), nullable=True)
    grain_capacity = Column(Integer, nullable=True)
    speed_ballast  = Column(String(100), nullable=True)
    speed_laden    = Column(String(100), nullable=True)
    raw_email      = Column(Text, nullable=True)
    confidence     = Column(Float, nullable=True)
    created_at     = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)


class CargoVCRecord(Base):
    __tablename__ = "cargo_vc_records"

    id             = Column(Integer, primary_key=True, index=True)
    account_name   = Column(String(200), nullable=True, index=True)
    cargo_name     = Column(String(200), nullable=True, index=True)
    loading_port   = Column(String(200), nullable=True, index=True)
    discharge_port = Column(String(200), nullable=True, index=True)
    laycan         = Column(String(200), nullable=True)
    cargo_type     = Column(String(100), nullable=True)
    quantity       = Column(String(100), nullable=True)
    load_rate      = Column(String(100), nullable=True)
    discharge_rate = Column(String(100), nullable=True)
    raw_email      = Column(Text, nullable=True)
    confidence     = Column(Float, nullable=True)
    created_at     = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)


class CargoTCRecord(Base):
    __tablename__ = "cargo_tc_records"

    id               = Column(Integer, primary_key=True, index=True)
    account_name     = Column(String(200), nullable=True, index=True)
    cargo_name       = Column(String(200), nullable=True, index=True)
    delivery_port    = Column(String(200), nullable=True, index=True)
    redelivery_port  = Column(String(200), nullable=True, index=True)
    duration         = Column(String(100), nullable=True)
    laycan           = Column(String(200), nullable=True)
    cargo_type       = Column(String(100), nullable=True)
    raw_email        = Column(Text, nullable=True)
    confidence       = Column(Float, nullable=True)
    created_at       = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
