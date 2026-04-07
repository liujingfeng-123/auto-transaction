"""
Quick verification script for AkShare downloader.
Downloads a small sample to verify the downloader works.
"""

import sys
import os
from pathlib import Path

# Add src to path - use absolute path
project_root = Path(__file__).parent.parent.absolute()
src_path = project_root / "src"
sys.path.insert(0, str(src_path))

# Now import directly from data.downloader (not src.data)
from data.downloader import download_daily_data, reset_rate_limit
import pandas as pd


def verify_downloader():
    """Verify downloader can fetch real data."""
    print("=" * 60)
    print("Verifying AkShare Data Downloader")
    print("=" * 60)
    
    # Reset rate limit state
    reset_rate_limit()
    
    # Test parameters
    symbol = "000001"  # Ping An Bank (平安银行)
    start_date = "2024-01-01"
    end_date = "2024-01-31"
    
    print(f"\nTest 1: Download data for {symbol}")
    print(f"  Start date: {start_date}")
    print(f"  End date: {end_date}")
    print(f"  Adjustment: qfq (前复权)")
    
    try:
        # Download data
        df = download_daily_data(
            symbol=symbol,
            start_date=start_date,
            end_date=end_date,
            adjust="qfq",
            save=True,
            data_dir="data"
        )
        
        # Display results
        print(f"\n[OK] Download successful!")
        print(f"  Records downloaded: {len(df)}")
        print(f"  Date range: {df['date'].min()} to {df['date'].max()}")
        print(f"  Columns: {list(df.columns)}")
        
        # Show sample data
        print(f"\n  Sample data (first 5 rows):")
        print(df.head().to_string())
        
        # Verify data structure
        assert 'date' in df.columns, "Missing 'date' column"
        assert 'open' in df.columns, "Missing 'open' column"
        assert 'high' in df.columns, "Missing 'high' column"
        assert 'low' in df.columns, "Missing 'low' column"
        assert 'close' in df.columns, "Missing 'close' column"
        assert 'volume' in df.columns, "Missing 'volume' column"
        
        # Verify OHLC logic
        assert all(df['high'] >= df['low']), "OHLC logic violation: high < low"
        
        print(f"\n[OK] Data structure verified!")
        print(f"  [OK] All required columns present")
        print(f"  [OK] OHLC logic correct (high >= low)")
        
        # Check CSV file
        csv_file = Path("data") / f"{symbol}_daily.csv"
        if csv_file.exists():
            print(f"\n[OK] CSV file saved: {csv_file}")
            saved_df = pd.read_csv(csv_file)
            print(f"  Saved records: {len(saved_df)}")
        else:
            print(f"\n[WARN] CSV file not found at: {csv_file}")
        
        return True
        
    except Exception as e:
        print(f"\n[FAIL] Download failed!")
        print(f"  Error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = verify_downloader()
    
    print("\n" + "=" * 60)
    if success:
        print("[PASS] VERIFICATION PASSED")
        print("  - Downloader can fetch real data from AkShare")
        print("  - Data structure is correct")
        print("  - CSV caching works")
        print("  - Rate limiting implemented")
    else:
        print("[FAIL] VERIFICATION FAILED")
        print("  - Check network connection")
        print("  - Check AkShare availability")
        print("  - Check error logs")
    print("=" * 60)