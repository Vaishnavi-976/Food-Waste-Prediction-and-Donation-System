import logging
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session
from config import Config

logger = logging.getLogger(__name__)

# Declarative base for ORM models
Base = declarative_base()

_engine = None
_SessionFactory = None

def get_engine():
    """Lazily initializes and returns the SQLAlchemy engine with graceful SQLite fallback."""
    global _engine
    if _engine is None:
        db_uri = Config.get_database_uri()
        connect_args = {}
        if db_uri.startswith("sqlite"):
            connect_args = {"check_same_thread": False}

        try:
            test_engine = create_engine(
                db_uri,
                connect_args=connect_args,
                **Config.SQLALCHEMY_ENGINE_OPTIONS if not db_uri.startswith("sqlite") else {}
            )
            # Test immediate connectivity
            from sqlalchemy import text
            with test_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            _engine = test_engine
            logger.info(f"Database engine successfully connected to: {Config.DB_TYPE}")
            ensure_schema_compatibility(_engine)
        except Exception as e:
            if Config.DB_TYPE != 'sqlite':
                logger.warning(f"Could not connect to {Config.DB_TYPE} ({e}). Falling back to local SQLite at {Config.SQLITE_PATH}")
                Config.DB_TYPE = 'sqlite'
                fallback_uri = f"sqlite:///{Config.SQLITE_PATH}"
                _engine = create_engine(fallback_uri, connect_args={"check_same_thread": False})
                ensure_schema_compatibility(_engine)
            else:
                raise e
    return _engine

def ensure_schema_compatibility(engine):
    """Ensures newly added tables and columns exist in SQLite or relational DB."""
    try:
        from models import DeliveryPartner, User, NGO, FoodPrediction, Donation, DonationRequest, StatusHistory
        Base.metadata.create_all(engine)

        from sqlalchemy import inspect, text
        inspector = inspect(engine)
        if 'donations' in inspector.get_table_names():
            columns = [c['name'] for c in inspector.get_columns('donations')]
            new_donation_cols = [
                ("delivery_partner_id", "INTEGER"),
                ("packaging_type", "VARCHAR(100)"),
                ("package_count", "INTEGER"),
                ("estimated_meals", "INTEGER"),
                ("packed_at", "DATETIME"),
                ("partner_assigned_at", "DATETIME"),
                ("pickup_scheduled_at", "DATETIME"),
                ("picked_up_at", "DATETIME"),
                ("in_transit_at", "DATETIME"),
                ("received_at", "DATETIME"),
                ("distributed_at", "DATETIME"),
                ("completed_at", "DATETIME"),
                ("distribution_beneficiaries", "INTEGER"),
                ("distribution_location", "TEXT")
            ]

            with engine.connect() as conn:
                for col_name, col_type in new_donation_cols:
                    if col_name not in columns:
                        try:
                            conn.execute(text(f"ALTER TABLE donations ADD COLUMN {col_name} {col_type}"))
                            conn.commit()
                        except Exception as col_err:
                            logger.warning(f"Could not add column {col_name}: {col_err}")
    except Exception as e:
        logger.warning(f"Schema compatibility check notice: {e}")

def get_session_factory():
    """Returns a thread-safe scoped session factory."""
    global _SessionFactory
    if _SessionFactory is None:
        engine = get_engine()
        _SessionFactory = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=engine))
    return _SessionFactory

@contextmanager
def get_db():
    """Provide a transactional scope around a series of operations."""
    session_factory = get_session_factory()
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error(f"Database session error: {e}")
        raise
    finally:
        session.close()

def check_connection():
    """Tests if the database connection can be established."""
    try:
        from sqlalchemy import text
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "Database connection successful."
    except Exception as e:
        return False, str(e)
