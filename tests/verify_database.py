"""
Verification script for database module.
Tests CRUD operations and database initialization.
"""

import sys
import os
from datetime import date, timedelta
from pathlib import Path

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
    TradingCalendar
)

# Use ASCII checkmarks instead of Unicode for Windows compatibility
OK = "[OK]"
FAIL = "[FAIL]"


def test_database_initialization():
    """Test database initialization."""
    print("=" * 60)
    print("TEST 1: Database Initialization")
    print("=" * 60)
    
    try:
        init_db()
        print(f"{OK} Database initialized successfully")
        
        # Check database info
        info = get_db_info()
        print(f"{OK} Database file: {info['db_file']}")
        print(f"{OK} Stock pool entries: {info['stock_pool_count']}")
        print(f"{OK} Trading calendar entries: {info['trading_calendar_count']}")
        return True
    except Exception as e:
        print(f"{FAIL} Failed: {e}")
        return False


def test_stock_pool_operations():
    """Test stock pool CRUD operations."""
    print("\n" + "=" * 60)
    print("TEST 2: Stock Pool CRUD Operations")
    print("=" * 60)
    
    try:
        # Test add_to_pool
        today = date.today()
        yesterday = today - timedelta(days=1)
        
        print("\nAdding stocks to pool...")
        entry1 = add_to_pool("000001", today, 85.5, "buy")
        print(f"[OK] Added {entry1.symbol} with score {entry1.score}")
        
        entry2 = add_to_pool("000002", today, 90.0, "buy")
        print(f"[OK] Added {entry2.symbol} with score {entry2.score}")
        
        entry3 = add_to_pool("600000", yesterday, 75.0, "hold")
        print(f"[OK] Added {entry3.symbol} with score {entry3.score}")
        
        # Test get_pool with filters
        print("\nQuerying stock pool...")
        
        # Get today's stocks
        today_stocks = get_pool(date=today)
        print(f"[OK] Retrieved {len(today_stocks)} stocks for today")
        
        # Get specific symbol
        pingan = get_pool(symbol="000001")
        print(f"[OK] Retrieved {len(pingan)} entries for symbol 000001")
        
        # Get with minimum score
        high_score = get_pool(min_score=80.0)
        print(f"[OK] Retrieved {len(high_score)} stocks with score >= 80")
        
        # Get buy signals
        buy_signals = get_pool(signal="buy")
        print(f"[OK] Retrieved {len(buy_signals)} stocks with buy signal")
        
        # Get with limit
        top_stocks = get_pool(limit=5)
        print(f"[OK] Retrieved top {len(top_stocks)} stocks")
        
        # Test clear_old_pools
        print("\nClearing old entries...")
        removed = clear_old_pools(before_date=today)
        print(f"[OK] Removed {removed} entries before today")
        
        # Verify remaining entries
        remaining = get_pool()
        print(f"[OK] Remaining entries: {len(remaining)}")
        
        # Clear all for clean test
        clear_old_pools()
        final_count = len(get_pool())
        print(f"[OK] Final cleanup: {final_count} entries")
        
        return True
    except Exception as e:
        print(f"[FAIL] Failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_trading_calendar_operations():
    """Test trading calendar CRUD operations."""
    print("\n" + "=" * 60)
    print("TEST 3: Trading Calendar CRUD Operations")
    print("=" * 60)
    
    try:
        # Test add_trading_day
        print("\nAdding trading calendar entries...")
        today = date.today()
        
        # Add some test dates
        cal1 = add_trading_day(today, True)
        print(f"[OK] Added {cal1.date} as trading day")
        
        cal2 = add_trading_day(today + timedelta(days=1), True)
        print(f"[OK] Added {cal2.date} as trading day")
        
        cal3 = add_trading_day(today + timedelta(days=2), False)  # Weekend
        print(f"[OK] Added {cal3.date} as non-trading day")
        
        # Test get_trading_days
        print("\nQuerying trading calendar...")
        
        # Get all trading days in range
        week_start = today - timedelta(days=7)
        week_end = today + timedelta(days=7)
        trading_days = get_trading_days(week_start, week_end, is_trading_day=True)
        print(f"[OK] Retrieved {len(trading_days)} trading days in range")
        
        # Get all entries in range
        all_days = get_trading_days(week_start, week_end)
        print(f"[OK] Retrieved {len(all_days)} calendar entries in range")
        
        # Test is_trading_day
        print("\nChecking individual dates...")
        result = is_trading_day(today)
        print(f"[OK] {today} is trading day: {result}")
        
        return True
    except Exception as e:
        print(f"[FAIL] Failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_session_context_manager():
    """Test session context manager."""
    print("\n" + "=" * 60)
    print("TEST 4: Session Context Manager")
    print("=" * 60)
    
    try:
        print("\nTesting session management...")
        
        # Test successful transaction
        with get_session() as session:
            entry = StockPool(
                symbol="TEST001",
                date=date.today(),
                score=50.0,
                signal="test"
            )
            session.add(entry)
        print("[OK] Session committed successfully")
        
        # Verify entry was saved
        test_entries = get_pool(symbol="TEST001")
        print(f"[OK] Entry persisted: {len(test_entries)} entries found")
        
        # Cleanup
        clear_old_pools()
        
        return True
    except Exception as e:
        print(f"[FAIL] Failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all verification tests."""
    print("DATABASE MODULE VERIFICATION")
    print("=" * 60)
    
    tests = [
        test_database_initialization,
        test_stock_pool_operations,
        test_trading_calendar_operations,
        test_session_context_manager
    ]
    
    results = []
    for test in tests:
        results.append(test())
    
    # Summary
    print("\n" + "=" * 60)
    print("VERIFICATION SUMMARY")
    print("=" * 60)
    passed = sum(results)
    total = len(results)
    print(f"Passed: {passed}/{total}")
    
    if passed == total:
        print("[OK] ALL TESTS PASSED")
        return 0
    else:
        print("[FAIL] SOME TESTS FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(main())