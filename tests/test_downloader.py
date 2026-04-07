"""
Tests for AkShare data downloader module.
Tests use mocked data to avoid real API calls and rate limiting issues.
"""

import os
import sys
import time
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

import pytest
import pandas as pd
import numpy as np

# Add src to path
src_path = Path(__file__).parent.parent / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from src.data.downloader import (
    download_daily_data,
    _enforce_rate_limit,
    _format_date,
    _download_with_retry,
    _standardize_columns,
    _save_to_csv,
    get_last_request_time,
    reset_rate_limit,
    MIN_REQUEST_INTERVAL,
)
from src.utils.exceptions import DataError


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture(autouse=True)
def reset_rate_limit_state():
    """Reset rate limit state before and after each test."""
    reset_rate_limit()
    yield
    reset_rate_limit()


@pytest.fixture
def mock_akshare_response():
    """
    Create mock AkShare response data matching real API format.
    
    Returns DataFrame with Chinese column names as returned by AkShare.
    """
    dates = pd.date_range('2024-01-01', periods=10, freq='D')
    
    data = pd.DataFrame({
        '日期': dates,
        '股票代码': '000001',
        '开盘': [13.0, 13.2, 13.5, 13.8, 14.0, 14.2, 14.5, 14.8, 15.0, 15.2],
        '收盘': [13.2, 13.5, 13.8, 14.0, 14.2, 14.5, 14.8, 15.0, 15.2, 15.5],
        '最高': [13.5, 13.8, 14.0, 14.2, 14.5, 14.8, 15.0, 15.2, 15.5, 15.8],
        '最低': [12.8, 13.0, 13.2, 13.5, 13.8, 14.0, 14.2, 14.5, 14.8, 15.0],
        '成交量': [1000000, 1100000, 1200000, 1300000, 1400000, 
                  1500000, 1600000, 1700000, 1800000, 1900000],
        '成交额': [13.5e6, 14.5e6, 16.5e6, 18.5e6, 20e6,
                  21.5e6, 24e6, 26e6, 28e6, 30e6],
        '振幅': [5.0, 6.0, 7.0, 5.5, 5.0, 5.5, 5.5, 4.5, 4.5, 5.0],
        '涨跌幅': [1.5, 2.3, 2.2, 1.5, 1.4, 2.1, 2.0, 1.3, 1.3, 2.0],
        '涨跌额': [0.2, 0.3, 0.3, 0.2, 0.2, 0.3, 0.3, 0.2, 0.2, 0.3],
        '换手率': [0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3, 1.4]
    })
    
    return data


@pytest.fixture
def temp_data_dir(tmp_path):
    """Create temporary data directory for testing."""
    data_dir = tmp_path / "test_data"
    data_dir.mkdir(exist_ok=True)
    return data_dir


# =============================================================================
# Test Rate Limiting
# =============================================================================

class TestRateLimiting:
    """Test rate limiting functionality."""
    
    def test_rate_limit_enforcement_first_call(self):
        """First call should not sleep."""
        start_time = time.time()
        _enforce_rate_limit()
        elapsed = time.time() - start_time
        
        # Should not sleep on first call
        assert elapsed < 0.1  # Less than 100ms
        
        # Should have recorded the request time
        last_time = get_last_request_time()
        assert last_time is not None
        assert last_time >= start_time
    
    def test_rate_limit_enforcement_second_call(self):
        """Second call within interval should sleep."""
        # First call
        _enforce_rate_limit()
        first_time = get_last_request_time()
        
        # Second call immediately (should sleep)
        start_time = time.time()
        _enforce_rate_limit()
        elapsed = time.time() - start_time
        
        # Should have slept approximately MIN_REQUEST_INTERVAL seconds
        assert elapsed >= MIN_REQUEST_INTERVAL - 0.1  # Allow small variance
        
        # Request time should be updated
        second_time = get_last_request_time()
        assert second_time > first_time
    
    def test_rate_limit_after_interval_passed(self):
        """Call after interval should not sleep."""
        # First call
        _enforce_rate_limit()
        
        # Wait longer than interval
        time.sleep(MIN_REQUEST_INTERVAL + 0.5)
        
        # Second call should not sleep
        start_time = time.time()
        _enforce_rate_limit()
        elapsed = time.time() - start_time
        
        # Should not sleep (interval already passed)
        assert elapsed < 0.1
    
    def test_reset_rate_limit_clears_state(self):
        """Reset should clear last request time."""
        _enforce_rate_limit()
        assert get_last_request_time() is not None
        
        reset_rate_limit()
        assert get_last_request_time() is None


# =============================================================================
# Test Date Formatting
# =============================================================================

class TestDateFormatting:
    """Test date format conversion."""
    
    def test_format_yyyymmdd_already_correct(self):
        """YYYYMMDD format should pass through."""
        result = _format_date("20240101")
        assert result == "20240101"
    
    def test_format_yyyy_mm_dd(self):
        """YYYY-MM-DD should convert to YYYYMMDD."""
        result = _format_date("2024-01-01")
        assert result == "20240101"
    
    def test_format_yyyy_mm_dd_slash(self):
        """YYYY/MM/DD should convert to YYYYMMDD."""
        result = _format_date("2024/01/01")
        assert result == "20240101"
    
    def test_format_invalid_date(self):
        """Invalid date format should raise DataError."""
        with pytest.raises(DataError) as exc_info:
            _format_date("invalid-date")
        
        assert "Invalid date format" in str(exc_info.value)
        assert exc_info.value.details is not None
        assert "supported_formats" in exc_info.value.details


# =============================================================================
# Test Download with Retry
# =============================================================================

class TestDownloadWithRetry:
    """Test retry logic for download."""
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_successful_download_no_retry(self, mock_ak, mock_akshare_response):
        """Successful download should not retry."""
        mock_ak.return_value = mock_akshare_response
        
        reset_rate_limit()  # Reset before test
        
        df = _download_with_retry("000001", "20240101", "20240110")
        
        # Should call API once (no retries)
        assert mock_ak.call_count == 1
        
        # Should return data
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 10
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_retry_on_failure(self, mock_ak):
        """Should retry on failure with exponential backoff."""
        # Fail twice, then succeed
        mock_ak.side_effect = [
            Exception("Network error"),
            Exception("Timeout"),
            pd.DataFrame({'日期': ['2024-01-01'], '开盘': [10]})  # Success
        ]
        
        reset_rate_limit()
        
        start_time = time.time()
        df = _download_with_retry("000001", "20240101", "20240101", max_retries=3)
        elapsed = time.time() - start_time
        
        # Should have called API 3 times
        assert mock_ak.call_count == 3
        
        # Should have waited: 1s + 2s + rate limiting = ~3s+ extra
        assert elapsed >= 3  # At least 1+2 retry delays
        
        # Should eventually succeed
        assert isinstance(df, pd.DataFrame)
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_failure_after_all_retries(self, mock_ak):
        """Should raise DataError after all retries fail."""
        # Always fail
        mock_ak.side_effect = Exception("Persistent error")
        
        reset_rate_limit()
        
        with pytest.raises(DataError) as exc_info:
            _download_with_retry("000001", "20240101", "20240110", max_retries=3)
        
        # Should have tried 3 times
        assert mock_ak.call_count == 3
        
        # Error should mention retries
        assert "Failed to download" in str(exc_info.value)
        assert exc_info.value.details["attempts"] == 3
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_empty_data_raises_error(self, mock_ak):
        """Empty DataFrame should raise DataError."""
        mock_ak.return_value = pd.DataFrame()  # Empty
        
        reset_rate_limit()
        
        with pytest.raises(DataError) as exc_info:
            _download_with_retry("000001", "20240101", "20240110")
        
        assert "Empty data returned" in str(exc_info.value)


# =============================================================================
# Test Column Standardization
# =============================================================================

class TestColumnStandardization:
    """Test column name standardization."""
    
    def test_standardize_chinese_columns(self, mock_akshare_response):
        """Should convert Chinese column names to English."""
        result = _standardize_columns(mock_akshare_response)
        
        # Should have English column names
        expected_columns = ["date", "open", "high", "low", "close", "volume"]
        assert list(result.columns) == expected_columns
        
        # Date should be datetime
        assert pd.api.types.is_datetime64_any_dtype(result['date'])
    
    def test_sorting_by_date(self, mock_akshare_response):
        """Should sort DataFrame by date."""
        # Reverse the data
        reversed_data = mock_akshare_response.iloc[::-1].copy()
        
        result = _standardize_columns(reversed_data)
        
        # Should be sorted ascending
        assert result['date'].is_monotonic_increasing
    
    def test_missing_required_column(self):
        """Should raise DataError if required column missing."""
        # DataFrame missing required columns
        bad_data = pd.DataFrame({
            '日期': ['2024-01-01'],
            '开盘': [10]
            # Missing: 收盘, 最高, 最低, 成交量
        })
        
        with pytest.raises(DataError) as exc_info:
            _standardize_columns(bad_data)
        
        assert "Missing required columns" in str(exc_info.value)
        assert exc_info.value.details["missing_columns"] is not None


# =============================================================================
# Test CSV Saving
# =============================================================================

class TestCSVSaving:
    """Test saving data to CSV."""
    
    def test_save_creates_directory(self, tmp_path):
        """Should create data directory if not exists."""
        data_dir = tmp_path / "new_data_dir"
        assert not data_dir.exists()
        
        df = pd.DataFrame({
            'date': ['2024-01-01'],
            'open': [10],
            'high': [11],
            'low': [9],
            'close': [10.5],
            'volume': [1000000]
        })
        
        file_path = _save_to_csv(df, "000001", str(data_dir))
        
        # Directory should now exist
        assert data_dir.exists()
        
        # File should exist
        assert Path(file_path).exists()
        assert Path(file_path).name == "000001_daily.csv"
    
    def test_save_correct_content(self, temp_data_dir):
        """Should save DataFrame content correctly."""
        df = pd.DataFrame({
            'date': pd.date_range('2024-01-01', periods=5),
            'open': [10, 11, 12, 13, 14],
            'high': [11, 12, 13, 14, 15],
            'low': [9, 10, 11, 12, 13],
            'close': [10.5, 11.5, 12.5, 13.5, 14.5],
            'volume': [1000000, 1100000, 1200000, 1300000, 1400000]
        })
        
        file_path = _save_to_csv(df, "test_stock", str(temp_data_dir))
        
        # Read back and verify
        saved_df = pd.read_csv(file_path)
        
        assert len(saved_df) == 5
        assert 'date' in saved_df.columns
        assert 'close' in saved_df.columns
    
    def test_save_handles_error(self, temp_data_dir):
        """Should raise DataError on save failure."""
        df = pd.DataFrame({'date': ['2024-01-01']})
        
        # Try to save to invalid path (simulated by permission error)
        with patch('pandas.DataFrame.to_csv', side_effect=PermissionError("Access denied")):
            with pytest.raises(DataError) as exc_info:
                _save_to_csv(df, "000001", str(temp_data_dir))
            
            assert "Failed to save data" in str(exc_info.value)


# =============================================================================
# Test Main Download Function
# =============================================================================

class TestDownloadDailyData:
    """Test the main download_daily_data function."""
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_full_download_workflow(self, mock_ak, mock_akshare_response, temp_data_dir):
        """Test complete download workflow."""
        mock_ak.return_value = mock_akshare_response
        
        reset_rate_limit()
        
        df = download_daily_data(
            symbol="000001",
            start_date="2024-01-01",
            end_date="2024-01-10",
            save=True,
            data_dir=str(temp_data_dir)
        )
        
        # Should return standardized DataFrame
        assert isinstance(df, pd.DataFrame)
        assert list(df.columns) == ["date", "open", "high", "low", "close", "volume"]
        assert len(df) == 10
        
        # Should have saved to CSV
        csv_file = temp_data_dir / "000001_daily.csv"
        assert csv_file.exists()
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_download_without_save(self, mock_ak, mock_akshare_response, temp_data_dir):
        """Test download without saving to CSV."""
        mock_ak.return_value = mock_akshare_response
        
        reset_rate_limit()
        
        df = download_daily_data(
            symbol="000001",
            start_date="2024-01-01",
            end_date="2024-01-10",
            save=False,
            data_dir=str(temp_data_dir)
        )
        
        # Should return DataFrame
        assert isinstance(df, pd.DataFrame)
        
        # Should NOT have saved
        csv_file = temp_data_dir / "000001_daily.csv"
        assert not csv_file.exists()
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_date_format_conversion(self, mock_ak, mock_akshare_response):
        """Should accept various date formats."""
        mock_ak.return_value = mock_akshare_response
        
        reset_rate_limit()
        
        # Test different date formats
        formats = [
            ("2024-01-01", "2024-01-10"),
            ("2024/01/01", "2024/01/10"),
            ("20240101", "20240110")
        ]
        
        for start, end in formats:
            df = download_daily_data("000001", start, end, save=False)
            assert isinstance(df, pd.DataFrame)
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_adjust_parameter_passed(self, mock_ak, mock_akshare_response):
        """Adjust parameter should be passed to API."""
        mock_ak.return_value = mock_akshare_response
        
        reset_rate_limit()
        
        # Test different adjustment types
        for adjust in ['qfq', 'hfq', '']:
            download_daily_data("000001", "20240101", "20240110", adjust=adjust, save=False)
            
            # Verify adjust was passed to API
            call_kwargs = mock_ak.call_args[-1]
            assert call_kwargs['adjust'] == adjust


# =============================================================================
# Integration Tests (with mocked API)
# =============================================================================

class TestIntegration:
    """Integration tests for downloader workflow."""
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_multiple_downloads_rate_limiting(self, mock_ak, mock_akshare_response, temp_data_dir):
        """Multiple downloads should enforce rate limiting."""
        mock_ak.return_value = mock_akshare_response
        
        reset_rate_limit()
        
        # Download for multiple symbols
        symbols = ["000001", "000002", "600000"]
        
        start_time = time.time()
        for symbol in symbols:
            download_daily_data(symbol, "20240101", "20240110", save=False)
        
        elapsed = time.time() - start_time
        
        # Should have taken at least 2 * MIN_REQUEST_INTERVAL
        # (first call no wait, second and third wait 3s each)
        expected_min_time = (len(symbols) - 1) * MIN_REQUEST_INTERVAL
        assert elapsed >= expected_min_time - 0.5  # Allow small variance
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_end_to_end_workflow(self, mock_ak, mock_akshare_response, temp_data_dir):
        """Test complete end-to-end workflow."""
        mock_ak.return_value = mock_akshare_response
        
        reset_rate_limit()
        
        # Download
        df = download_daily_data(
            symbol="600519",
            start_date="2024-01-01",
            end_date="2024-01-10",
            adjust="qfq",
            save=True,
            data_dir=str(temp_data_dir)
        )
        
        # Verify DataFrame
        assert len(df) > 0
        assert df['date'].min() >= pd.Timestamp('2024-01-01')
        assert df['date'].max() <= pd.Timestamp('2024-01-10')
        
        # Verify OHLC logic (high >= low)
        assert all(df['high'] >= df['low'])
        
        # Verify CSV saved
        csv_file = temp_data_dir / "600519_daily.csv"
        assert csv_file.exists()
        
        # Verify CSV content matches DataFrame
        saved_df = pd.read_csv(csv_file)
        assert len(saved_df) == len(df)


# =============================================================================
# Edge Cases
# =============================================================================

class TestEdgeCases:
    """Test edge cases and error scenarios."""
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_invalid_symbol(self, mock_ak):
        """Invalid symbol should eventually raise error."""
        mock_ak.side_effect = Exception("Symbol not found")
        
        reset_rate_limit()
        
        with pytest.raises(DataError):
            download_daily_data("INVALID", "20240101", "20240110", save=False)
    
    def test_invalid_date_range(self):
        """Invalid date range should raise error."""
        # End date before start date (API will handle, but test format)
        with patch('src.data.downloader.ak.stock_zh_a_hist') as mock_ak:
            mock_ak.return_value = pd.DataFrame()  # Empty
            
            reset_rate_limit()
            
            # Should raise error due to empty data
            with pytest.raises(DataError):
                download_daily_data("000001", "20241231", "20240101", save=False)
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_single_day_download(self, mock_ak):
        """Single day download should work."""
        single_day_data = pd.DataFrame({
            '日期': ['2024-01-01'],
            '开盘': [10.0],
            '收盘': [10.5],
            '最高': [11.0],
            '最低': [9.5],
            '成交量': [1000000],
            '成交额': [10e6],
            '振幅': [15.0],
            '涨跌幅': [5.0],
            '涨跌额': [0.5],
            '换手率': [1.0]
        })
        
        mock_ak.return_value = single_day_data
        
        reset_rate_limit()
        
        df = download_daily_data("000001", "20240101", "20240101", save=False)
        
        assert len(df) == 1
        assert isinstance(df, pd.DataFrame)