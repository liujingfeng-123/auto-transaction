"""
SQLite database access layer for A-share quantitative trading system.
Manages application state (stock pool, trading calendar) using SQLAlchemy ORM.
"""

import os
import sys
from pathlib import Path
from datetime import date, datetime
from typing import List, Optional
from contextlib import contextmanager

from sqlalchemy import create_engine, String, Date, Float, Boolean, Index
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session, sessionmaker
from sqlalchemy.exc import SQLAlchemyError

# Ensure src path is in sys.path for imports
src_path = Path(__file__).parent.parent
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from utils.logger import get_logger
from utils.exceptions import DataError


# Initialize logger
logger = get_logger(__name__)


# ============================================================================
# ORM Models
# ============================================================================

class Base(DeclarativeBase):
    """Declarative base class for ORM models."""
    pass


class StockPool(Base):
    """
    Stock pool model - stores candidate stocks for trading.
    
    Represents stocks selected by screening strategies with scores and signals.
    """
    __tablename__ = "stock_pool"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False, comment="Stock symbol (6-digit code)")
    date: Mapped[date] = mapped_column(Date, nullable=False, comment="Selection date")
    score: Mapped[float] = mapped_column(Float, nullable=False, comment="Stock score from screening")
    signal: Mapped[str] = mapped_column(String(20), nullable=False, comment="Trading signal (buy/sell/hold)")
    
    # Composite index for efficient querying by symbol and date
    __table_args__ = (
        Index('idx_symbol_date', 'symbol', 'date'),
        Index('idx_date', 'date'),
    )
    
    def __repr__(self) -> str:
        return f"<StockPool(symbol={self.symbol}, date={self.date}, score={self.score}, signal={self.signal})>"


class TradingCalendar(Base):
    """
    Trading calendar model - stores trading day information.
    
    Tracks which days are trading days for the Chinese A-share market.
    """
    __tablename__ = "trading_calendar"
    
    date: Mapped[date] = mapped_column(Date, primary_key=True, comment="Date")
    is_trading_day: Mapped[bool] = mapped_column(Boolean, nullable=False, comment="Whether it's a trading day")
    
    def __repr__(self) -> str:
        return f"<TradingCalendar(date={self.date}, is_trading_day={self.is_trading_day})>"


# ============================================================================
# Database Engine and Session Management
# ============================================================================

# Database file path
DB_FILE = os.path.join("data", "quant.db")
DB_URL = f"sqlite:///{DB_FILE}"

# Engine and session factory (initialized lazily)
_engine = None
_SessionFactory = None


def _get_engine():
    """
    Get or create the database engine.
    
    Returns:
        SQLAlchemy Engine instance
    """
    global _engine
    
    if _engine is None:
        # Ensure data directory exists
        os.makedirs(os.path.dirname(DB_FILE), exist_ok=True)
        
        # Create engine with SQLite-specific settings
        _engine = create_engine(
            DB_URL,
            echo=False,  # Set to True for SQL debugging
            connect_args={"check_same_thread": False}  # SQLite multi-threading support
        )
        logger.info(f"Database engine created: {DB_URL}")
    
    return _engine


def _get_session_factory():
    """
    Get or create the session factory.
    
    Returns:
        SQLAlchemy sessionmaker instance
    """
    global _SessionFactory
    
    if _SessionFactory is None:
        engine = _get_engine()
        _SessionFactory = sessionmaker(bind=engine)
        logger.debug("Session factory created")
    
    return _SessionFactory


@contextmanager
def get_session():
    """
    Context manager for database session.
    
    Provides automatic session management with proper cleanup.
    Commits on success, rolls back on exception.
    
    Yields:
        SQLAlchemy Session instance
        
    Example:
        >>> with get_session() as session:
        ...     session.add(StockPool(symbol="000001", date=date.today(), score=85.5, signal="buy"))
        ...     # Auto-commits on exit
    """
    session_factory = _get_session_factory()
    session = session_factory()
    
    try:
        yield session
        session.commit()
        logger.debug("Session committed successfully")
    except SQLAlchemyError as e:
        session.rollback()
        logger.error(f"Session rolled back due to error: {e}")
        raise DataError(
            "Database operation failed",
            {"error": str(e), "error_type": type(e).__name__}
        )
    finally:
        session.close()
        logger.debug("Session closed")


# ============================================================================
# Database Initialization
# ============================================================================

def init_db():
    """
    Initialize the database.
    
    Creates all tables if they don't exist.
    Sets up indexes for optimal query performance.
    
    Raises:
        DataError: If database initialization fails
    """
    try:
        engine = _get_engine()
        
        # Create all tables
        Base.metadata.create_all(engine)
        
        logger.info("Database initialized successfully")
        logger.info(f"Created tables: {[table.name for table in Base.metadata.tables.values()]}")
        
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise DataError(
            "Database initialization failed",
            {"error": str(e), "db_url": DB_URL}
        )


# ============================================================================
# Stock Pool CRUD Operations
# ============================================================================

def add_to_pool(
    symbol: str,
    date: date,
    score: float,
    signal: str
) -> StockPool:
    """
    Add a stock to the stock pool.
    
    Args:
        symbol: Stock symbol (6-digit code, e.g., "000001")
        date: Selection date
        score: Stock score from screening
        signal: Trading signal ("buy", "sell", "hold")
        
    Returns:
        Created StockPool instance (detached from session, attributes accessible)
        
    Raises:
        DataError: If database operation fails
        
    Example:
        >>> from datetime import date
        >>> pool_entry = add_to_pool("000001", date.today(), 85.5, "buy")
    """
    try:
        with get_session() as session:
            pool_entry = StockPool(
                symbol=symbol,
                date=date,
                score=score,
                signal=signal
            )
            session.add(pool_entry)
            session.flush()  # Flush to get the id assigned
            # Make a detached copy with all attributes loaded
            session.refresh(pool_entry)
            # Expunge to detach from session while keeping attributes loaded
            session.expunge(pool_entry)
            # Session auto-commits on context exit
            
        logger.info(f"Added to stock pool: {symbol} on {date} with score {score}")
        return pool_entry
        
    except DataError:
        raise
    except Exception as e:
        logger.error(f"Failed to add stock to pool: {e}")
        raise DataError(
            "Failed to add stock to pool",
            {"symbol": symbol, "date": str(date), "error": str(e)}
        )


def get_pool(
    date: Optional[date] = None,
    symbol: Optional[str] = None,
    min_score: Optional[float] = None,
    signal: Optional[str] = None,
    limit: Optional[int] = None
) -> List[StockPool]:
    """
    Retrieve stocks from the stock pool with optional filters.
    
    Args:
        date: Filter by selection date (default: None, returns all dates)
        symbol: Filter by stock symbol (default: None, returns all symbols)
        min_score: Filter by minimum score (default: None, no minimum)
        signal: Filter by trading signal (default: None, all signals)
        limit: Maximum number of results (default: None, no limit)
        
    Returns:
        List of StockPool instances matching the filters (detached, with attributes loaded)
        
    Example:
        >>> # Get all stocks from today
        >>> today_stocks = get_pool(date=date.today())
        
        >>> # Get specific stock across all dates
        >>> pingan = get_pool(symbol="000001")
        
        >>> # Get top scoring buy signals
        >>> top_buys = get_pool(min_score=80.0, signal="buy", limit=10)
    """
    try:
        with get_session() as session:
            query = session.query(StockPool)
            
            # Apply filters
            if date is not None:
                query = query.filter(StockPool.date == date)
            
            if symbol is not None:
                query = query.filter(StockPool.symbol == symbol)
            
            if min_score is not None:
                query = query.filter(StockPool.score >= min_score)
            
            if signal is not None:
                query = query.filter(StockPool.signal == signal)
            
            # Order by score descending (best scores first)
            query = query.order_by(StockPool.score.desc())
            
            # Apply limit
            if limit is not None:
                query = query.limit(limit)
            
            results = query.all()
            
            # Detach objects while keeping attributes loaded
            for obj in results:
                session.expunge(obj)
            
        logger.debug(f"Retrieved {len(results)} stocks from pool")
        return results
        
    except Exception as e:
        logger.error(f"Failed to query stock pool: {e}")
        raise DataError(
            "Failed to query stock pool",
            {
                "date": str(date) if date else None,
                "symbol": symbol,
                "min_score": min_score,
                "signal": signal,
                "error": str(e)
            }
        )


def clear_old_pools(before_date: Optional[date] = None) -> int:
    """
    Remove old stock pool entries.
    
    Args:
        before_date: Remove entries before this date (default: None, removes all)
        
    Returns:
        Number of entries removed
        
    Example:
        >>> # Clear all entries before 2024-01-01
        >>> removed = clear_old_pools(date(2024, 1, 1))
        
        >>> # Clear all entries
        >>> removed = clear_old_pools()
    """
    try:
        with get_session() as session:
            query = session.query(StockPool)
            
            if before_date is not None:
                query = query.filter(StockPool.date < before_date)
            
            count = query.count()
            query.delete()
            # Session auto-commits on context exit
            
        logger.info(f"Cleared {count} entries from stock pool")
        return count
        
    except Exception as e:
        logger.error(f"Failed to clear old stock pools: {e}")
        raise DataError(
            "Failed to clear old stock pools",
            {"before_date": str(before_date) if before_date else None, "error": str(e)}
        )


# ============================================================================
# Trading Calendar CRUD Operations
# ============================================================================

def add_trading_day(date: date, is_trading_day: bool) -> TradingCalendar:
    """
    Add a trading day entry to the calendar.
    
    Args:
        date: Date to add
        is_trading_day: Whether it's a trading day
        
    Returns:
        Created TradingCalendar instance
        
    Raises:
        DataError: If database operation fails
        
    Example:
        >>> from datetime import date
        >>> cal = add_trading_day(date(2024, 1, 2), True)
    """
    try:
        with get_session() as session:
            calendar_entry = TradingCalendar(
                date=date,
                is_trading_day=is_trading_day
            )
            session.merge(calendar_entry)  # Use merge to handle duplicates
            # Session auto-commits on context exit
            
        logger.debug(f"Added trading calendar entry: {date} -> {is_trading_day}")
        return calendar_entry
        
    except Exception as e:
        logger.error(f"Failed to add trading day: {e}")
        raise DataError(
            "Failed to add trading day",
            {"date": str(date), "is_trading_day": is_trading_day, "error": str(e)}
        )


def get_trading_days(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    is_trading_day: Optional[bool] = None
) -> List[TradingCalendar]:
    """
    Retrieve trading calendar entries with optional filters.
    
    Args:
        start_date: Filter by start date (inclusive)
        end_date: Filter by end date (inclusive)
        is_trading_day: Filter by trading day status
        
    Returns:
        List of TradingCalendar instances (detached, with attributes loaded)
        
    Example:
        >>> # Get all trading days in January 2024
        >>> jan_trading = get_trading_days(
        ...     date(2024, 1, 1),
        ...     date(2024, 1, 31),
        ...     is_trading_day=True
        ... )
    """
    try:
        with get_session() as session:
            query = session.query(TradingCalendar)
            
            if start_date is not None:
                query = query.filter(TradingCalendar.date >= start_date)
            
            if end_date is not None:
                query = query.filter(TradingCalendar.date <= end_date)
            
            if is_trading_day is not None:
                query = query.filter(TradingCalendar.is_trading_day == is_trading_day)
            
            # Order by date
            query = query.order_by(TradingCalendar.date)
            
            results = query.all()
            
            # Detach objects while keeping attributes loaded
            for obj in results:
                session.expunge(obj)
            
        logger.debug(f"Retrieved {len(results)} trading calendar entries")
        return results
        
    except Exception as e:
        logger.error(f"Failed to query trading calendar: {e}")
        raise DataError(
            "Failed to query trading calendar",
            {
                "start_date": str(start_date) if start_date else None,
                "end_date": str(end_date) if end_date else None,
                "is_trading_day": is_trading_day,
                "error": str(e)
            }
        )


def is_trading_day(date: date) -> bool:
    """
    Check if a specific date is a trading day.
    
    Args:
        date: Date to check
        
    Returns:
        True if trading day, False otherwise
        
    Raises:
        DataError: If date not found in calendar or database error
        
    Example:
        >>> is_trading_day(date(2024, 1, 2))
        True
    """
    try:
        with get_session() as session:
            entry = session.query(TradingCalendar).filter(
                TradingCalendar.date == date
            ).first()
            
            if entry is None:
                raise DataError(
                    f"Date {date} not found in trading calendar",
                    {"date": str(date)}
                )
            
            return entry.is_trading_day
            
    except DataError:
        raise
    except Exception as e:
        logger.error(f"Failed to check trading day: {e}")
        raise DataError(
            "Failed to check trading day",
            {"date": str(date), "error": str(e)}
        )


# ============================================================================
# Utility Functions
# ============================================================================

def get_db_info() -> dict:
    """
    Get database information and statistics.
    
    Returns:
        Dictionary with database info
        
    Example:
        >>> info = get_db_info()
        >>> print(info)
        {
            'db_file': 'data/quant.db',
            'stock_pool_count': 100,
            'trading_calendar_count': 365
        }
    """
    try:
        with get_session() as session:
            pool_count = session.query(StockPool).count()
            calendar_count = session.query(TradingCalendar).count()
            
        return {
            "db_file": DB_FILE,
            "stock_pool_count": pool_count,
            "trading_calendar_count": calendar_count
        }
        
    except Exception as e:
        logger.error(f"Failed to get database info: {e}")
        raise DataError(
            "Failed to get database info",
            {"error": str(e)}
        )