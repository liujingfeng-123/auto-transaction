"""
Unit tests for SQLite database module.
Tests ORM models, CRUD operations, and session management.
"""

import os
import sys
from pathlib import Path
from datetime import date, timedelta
from unittest.mock import patch, Mock

import pytest

# Add src directory to Python path
project_root = Path(__file__).parent.parent
src_path = project_root / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from data.database import (
    init_db,
    add_to_pool,
    get_pool,
    clear_old_pools,
    add_trading_day,
    get_trading_days,
    is_trading_day,
    get_db_info,
    get_session,
    StockPool,
    TradingCalendar,
    Base,
    DB_FILE
)
from utils.exceptions import DataError


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture(autouse=True)
def setup_test_database(tmp_path):
    """
    Setup test database in temporary directory.
    
    This fixture:
    - Creates a temporary directory
    - Overrides DB_FILE path to use temporary location
    - Initializes fresh database for each test
    - Cleans up after test
    """
    # Override database path for testing
    import data.database as db_module
    original_db_file = db_module.DB_FILE
    
    test_db_path = tmp_path / "test_quant.db"
    db_module.DB_FILE = str(test_db_path)
    db_module.DB_URL = f"sqlite:///{test_db_path}"
    
    # Reset engine and session factory
    db_module._engine = None
    db_module._SessionFactory = None
    
    # Initialize database
    init_db()
    
    yield test_db_path
    
    # Cleanup: restore original path
    db_module.DB_FILE = original_db_file
    db_module.DB_URL = f"sqlite:///{original_db_file}"
    db_module._engine = None
    db_module._SessionFactory = None


# =============================================================================
# Test Database Initialization
# =============================================================================

class TestDatabaseInit:
    """Test database initialization."""
    
    def test_init_creates_tables(self, setup_test_database):
        """Should create all required tables."""
        import data.database as db_module
        
        # Tables should be created
        assert 'stock_pool' in Base.metadata.tables
        assert 'trading_calendar' in Base.metadata.tables
    
    def test_init_creates_database_file(self, setup_test_database):
        """Should create database file."""
        assert setup_test_database.exists()
    
    def test_get_db_info(self, setup_test_database):
        """Should return database statistics."""
        info = get_db_info()
        
        assert 'db_file' in info
        assert 'stock_pool_count' in info
        assert 'trading_calendar_count' in info
        assert info['stock_pool_count'] == 0
        assert info['trading_calendar_count'] == 0


# =============================================================================
# Test Stock Pool CRUD Operations
# =============================================================================

class TestStockPoolCRUD:
    """Test stock pool CRUD operations."""
    
    def test_add_to_pool(self, setup_test_database):
        """Should add stock to pool."""
        today = date.today()
        entry = add_to_pool("000001", today, 85.5, "buy")
        
        # Entry should have all attributes
        assert entry.symbol == "000001"
        assert entry.date == today
        assert entry.score == 85.5
        assert entry.signal == "buy"
        assert entry.id is not None
    
    def test_get_pool_by_date(self, setup_test_database):
        """Should retrieve stocks by date."""
        today = date.today()
        
        # Add test data
        add_to_pool("000001", today, 85.5, "buy")
        add_to_pool("000002", today, 90.0, "buy")
        add_to_pool("600000", today - timedelta(days=1), 75.0, "hold")
        
        # Query by date
        results = get_pool(date=today)
        
        assert len(results) == 2
        assert all(r.date == today for r in results)
    
    def test_get_pool_by_symbol(self, setup_test_database):
        """Should retrieve stocks by symbol."""
        today = date.today()
        
        # Add test data
        add_to_pool("000001", today, 85.5, "buy")
        add_to_pool("000001", today - timedelta(days=1), 80.0, "hold")
        add_to_pool("000002", today, 90.0, "buy")
        
        # Query by symbol
        results = get_pool(symbol="000001")
        
        assert len(results) == 2
        assert all(r.symbol == "000001" for r in results)
    
    def test_get_pool_by_min_score(self, setup_test_database):
        """Should filter by minimum score."""
        today = date.today()
        
        # Add test data
        add_to_pool("000001", today, 85.5, "buy")
        add_to_pool("000002", today, 90.0, "buy")
        add_to_pool("600000", today, 70.0, "hold")
        
        # Query with minimum score
        results = get_pool(min_score=80.0)
        
        assert len(results) == 2
        assert all(r.score >= 80.0 for r in results)
    
    def test_get_pool_by_signal(self, setup_test_database):
        """Should filter by signal."""
        today = date.today()
        
        # Add test data
        add_to_pool("000001", today, 85.5, "buy")
        add_to_pool("000002", today, 90.0, "buy")
        add_to_pool("600000", today, 75.0, "hold")
        
        # Query by signal
        results = get_pool(signal="buy")
        
        assert len(results) == 2
        assert all(r.signal == "buy" for r in results)
    
    def test_get_pool_with_limit(self, setup_test_database):
        """Should limit results."""
        today = date.today()
        
        # Add test data
        add_to_pool("000001", today, 85.5, "buy")
        add_to_pool("000002", today, 90.0, "buy")
        add_to_pool("600000", today, 75.0, "hold")
        
        # Query with limit
        results = get_pool(limit=2)
        
        assert len(results) == 2
    
    def test_get_pool_ordered_by_score(self, setup_test_database):
        """Should return results ordered by score descending."""
        today = date.today()
        
        # Add test data
        add_to_pool("000001", today, 85.5, "buy")
        add_to_pool("000002", today, 90.0, "buy")
        add_to_pool("600000", today, 75.0, "hold")
        
        # Query
        results = get_pool()
        
        # Should be ordered by score descending
        scores = [r.score for r in results]
        assert scores == sorted(scores, reverse=True)
    
    def test_get_pool_no_filters(self, setup_test_database):
        """Should return all entries when no filters."""
        today = date.today()
        
        # Add test data
        add_to_pool("000001", today, 85.5, "buy")
        add_to_pool("000002", today - timedelta(days=1), 80.0, "hold")
        
        # Query without filters
        results = get_pool()
        
        assert len(results) == 2
    
    def test_clear_old_pools_by_date(self, setup_test_database):
        """Should clear entries before specified date."""
        today = date.today()
        
        # Add test data
        add_to_pool("000001", today, 85.5, "buy")
        add_to_pool("000002", today - timedelta(days=2), 80.0, "hold")
        add_to_pool("600000", today - timedelta(days=1), 75.0, "hold")
        
        # Clear entries before today
        removed = clear_old_pools(before_date=today)
        
        assert removed == 2
        
        # Verify remaining entries
        remaining = get_pool()
        assert len(remaining) == 1
        assert remaining[0].date == today
    
    def test_clear_old_pools_all(self, setup_test_database):
        """Should clear all entries."""
        today = date.today()
        
        # Add test data
        add_to_pool("000001", today, 85.5, "buy")
        add_to_pool("000002", today - timedelta(days=1), 80.0, "hold")
        
        # Clear all
        removed = clear_old_pools()
        
        assert removed == 2
        
        # Verify no entries
        remaining = get_pool()
        assert len(remaining) == 0


# =============================================================================
# Test Trading Calendar CRUD Operations
# =============================================================================

class TestTradingCalendarCRUD:
    """Test trading calendar CRUD operations."""
    
    def test_add_trading_day(self, setup_test_database):
        """Should add trading day entry."""
        today = date.today()
        entry = add_trading_day(today, True)
        
        # Entry should have attributes
        assert entry.date == today
        assert entry.is_trading_day == True
    
    def test_add_trading_day_updates_existing(self, setup_test_database):
        """Should update existing entry."""
        today = date.today()
        
        # Add initial entry
        add_trading_day(today, True)
        
        # Update entry
        add_trading_day(today, False)
        
        # Should have updated value
        result = is_trading_day(today)
        assert result == False
    
    def test_get_trading_days_by_range(self, setup_test_database):
        """Should retrieve by date range."""
        today = date.today()
        
        # Add test data
        add_trading_day(today, True)
        add_trading_day(today + timedelta(days=1), True)
        add_trading_day(today + timedelta(days=2), False)
        
        # Query range
        results = get_trading_days(
            start_date=today,
            end_date=today + timedelta(days=2)
        )
        
        assert len(results) == 3
    
    def test_get_trading_days_by_status(self, setup_test_database):
        """Should filter by trading day status."""
        today = date.today()
        
        # Add test data
        add_trading_day(today, True)
        add_trading_day(today + timedelta(days=1), True)
        add_trading_day(today + timedelta(days=2), False)
        
        # Query trading days only
        results = get_trading_days(
            start_date=today,
            end_date=today + timedelta(days=2),
            is_trading_day=True
        )
        
        assert len(results) == 2
        assert all(r.is_trading_day for r in results)
    
    def test_is_trading_day_existing(self, setup_test_database):
        """Should check trading day status."""
        today = date.today()
        
        # Add entry
        add_trading_day(today, True)
        
        # Check status
        result = is_trading_day(today)
        assert result == True
    
    def test_is_trading_day_not_found(self, setup_test_database):
        """Should raise error for missing date."""
        today = date.today()
        
        # Check missing date
        with pytest.raises(DataError) as exc_info:
            is_trading_day(today)
        
        assert "not found" in str(exc_info.value)


# =============================================================================
# Test Session Context Manager
# =============================================================================

class TestSessionManager:
    """Test session context manager."""
    
    def test_session_auto_commit(self, setup_test_database):
        """Should auto-commit on success."""
        with get_session() as session:
            entry = StockPool(
                symbol="TEST001",
                date=date.today(),
                score=50.0,
                signal="test"
            )
            session.add(entry)
        
        # Entry should be persisted
        results = get_pool(symbol="TEST001")
        assert len(results) == 1
    
    def test_session_auto_rollback_on_error(self, setup_test_database):
        """Should auto-rollback on exception."""
        try:
            with get_session() as session:
                entry = StockPool(
                    symbol="TEST001",
                    date=date.today(),
                    score=50.0,
                    signal="test"
                )
                session.add(entry)
                # Force error
                raise ValueError("Test error")
        except ValueError:
            pass
        
        # Entry should not be persisted
        results = get_pool(symbol="TEST001")
        assert len(results) == 0
    
    def test_session_cleanup(self, setup_test_database):
        """Should close session after use."""
        with get_session() as session:
            assert session is not None
        
        # Session should be closed
        # (No direct way to verify, but no exception means it worked)


# =============================================================================
# Test Error Handling
# =============================================================================

class TestErrorHandling:
    """Test error handling."""
    
    @patch('data.database._get_engine')
    def test_init_db_error(self, mock_engine, setup_test_database):
        """Should raise DataError on initialization failure."""
        mock_engine.side_effect = Exception("Connection failed")
        
        with pytest.raises(DataError) as exc_info:
            init_db()
        
        assert "Database initialization failed" in str(exc_info.value)
    
    def test_add_to_pool_error(self, setup_test_database):
        """Should raise DataError on add failure."""
        # Invalid data (missing required field)
        # This should be caught by SQLAlchemy validation
        # We'll simulate by mocking session.add
        import data.database as db_module
        
        with patch.object(db_module, 'get_session') as mock_session_ctx:
            mock_session = Mock()
            mock_session.add.side_effect = Exception("DB error")
            mock_session_ctx.return_value.__enter__ = Mock(return_value=mock_session)
            mock_session_ctx.return_value.__exit__ = Mock(return_value=False)
            
            with pytest.raises(DataError):
                add_to_pool("INVALID", date.today(), 0.0, "invalid")


# =============================================================================
# Test Model Classes
# =============================================================================

class TestModelClasses:
    """Test ORM model classes."""
    
    def test_stock_pool_repr(self, setup_test_database):
        """Should have string representation."""
        entry = StockPool(
            symbol="000001",
            date=date.today(),
            score=85.5,
            signal="buy"
        )
        
        repr_str = repr(entry)
        assert "StockPool" in repr_str
        assert "000001" in repr_str
    
    def test_trading_calendar_repr(self, setup_test_database):
        """Should have string representation."""
        entry = TradingCalendar(
            date=date.today(),
            is_trading_day=True
        )
        
        repr_str = repr(entry)
        assert "TradingCalendar" in repr_str
        assert str(date.today()) in repr_str


# =============================================================================
# Integration Tests
# =============================================================================

class TestIntegration:
    """Integration tests for database operations."""
    
    def test_multiple_operations(self, setup_test_database):
        """Should handle multiple sequential operations."""
        today = date.today()
        
        # Add stocks
        for i in range(5):
            symbol = f"{i:06d}"
            add_to_pool(symbol, today, 80.0 + i, "buy")
        
        # Add calendar
        add_trading_day(today, True)
        
        # Query
        stocks = get_pool(date=today)
        assert len(stocks) == 5
        
        # Check trading day
        assert is_trading_day(today) == True
        
        # Clear
        removed = clear_old_pools()
        assert removed == 5
        
        # Verify empty
        assert len(get_pool()) == 0
    
    def test_concurrent_access(self, setup_test_database):
        """Should handle concurrent session access."""
        # Open multiple sessions
        with get_session() as session1:
            entry1 = StockPool(
                symbol="000001",
                date=date.today(),
                score=85.0,
                signal="buy"
            )
            session1.add(entry1)
        
        with get_session() as session2:
            entry2 = StockPool(
                symbol="000002",
                date=date.today(),
                score=90.0,
                signal="buy"
            )
            session2.add(entry2)
        
        # Both should be persisted
        results = get_pool(date=date.today())
        assert len(results) == 2