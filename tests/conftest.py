"""
Shared pytest fixtures for A股量化交易系统测试

This module provides common fixtures for:
- Temporary database instances
- Mock AKShare data for testing without API calls
- Sample configuration objects
"""

import os
import sys
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any, Generator, Optional

import pytest
import pandas as pd
import numpy as np


# Add src directory to Python path for imports
project_root = Path(__file__).parent.parent
src_path = project_root / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))


# =============================================================================
# Database Fixtures
# =============================================================================

@pytest.fixture
def temp_database() -> Generator[Path, None, None]:
    """
    Create a temporary directory for database files during tests.
    
    This fixture:
    - Creates a temporary directory before each test
    - Yields the path to the temporary directory
    - Cleans up the directory after test completion
    
    Usage:
        def test_database_operations(temp_database):
            db_path = temp_database / "test.db"
            # Use db_path for testing
    
    Yields:
        Path: Path to temporary database directory
    """
    temp_dir = Path(tempfile.mkdtemp(prefix="test_db_"))
    yield temp_dir
    # Cleanup after test
    if temp_dir.exists():
        shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def temp_database_with_data(temp_database: Path) -> Path:
    """
    Create a temporary database directory with sample data.
    
    Extends temp_database fixture by creating sample CSV files
    with mock stock data for testing data loading functionality.
    
    Args:
        temp_database: Path to temporary database directory
    
    Returns:
        Path: Path to temporary database with sample data
    """
    # Create sample stock data
    sample_data = pd.DataFrame({
        'date': pd.date_range('2024-01-01', periods=10, freq='D'),
        'open': np.random.uniform(10, 100, 10),
        'high': np.random.uniform(10, 100, 10),
        'low': np.random.uniform(10, 100, 10),
        'close': np.random.uniform(10, 100, 10),
        'volume': np.random.randint(1000000, 10000000, 10)
    })
    
    # Save sample data to temporary database
    sample_data.to_csv(temp_database / "sample_stock.csv", index=False)
    
    return temp_database


# =============================================================================
# Mock AKShare Data Fixtures
# =============================================================================

@pytest.fixture
def mock_akshare_data() -> Dict[str, Any]:
    """
    Provide mock AKShare data for testing without real API calls.
    
    This fixture returns a dictionary containing:
    - stock_info: Mock stock basic information
    - stock_history: Mock historical price data
    - stock_realtime: Mock real-time price data
    
    Using this fixture prevents:
    - Rate limiting from AKShare API
    - Network dependency in tests
    - Flaky tests due to data changes
    
    Returns:
        Dict[str, Any]: Dictionary containing mock data structures
    """
    # Mock stock basic information
    stock_info = pd.DataFrame({
        'code': ['000001', '000002', '600000'],
        'name': ['平安银行', '万科A', '浦发银行'],
        'industry': ['银行', '房地产', '银行'],
        'market': ['sz', 'sz', 'sh']
    })
    
    # Mock historical price data
    dates = pd.date_range('2024-01-01', periods=30, freq='D')
    stock_history = pd.DataFrame({
        'date': dates,
        'open': np.random.uniform(10, 50, 30),
        'high': np.random.uniform(10, 50, 30),
        'low': np.random.uniform(10, 50, 30),
        'close': np.random.uniform(10, 50, 30),
        'volume': np.random.randint(1000000, 10000000, 30),
        'amount': np.random.uniform(1e8, 1e9, 30)
    })
    
    # Mock real-time data
    stock_realtime = pd.DataFrame({
        'code': ['000001'],
        'name': ['平安银行'],
        'price': [12.34],
        'change_percent': [1.23],
        'volume': [5000000],
        'amount': [60000000],
        'timestamp': [pd.Timestamp.now()]
    })
    
    return {
        'stock_info': stock_info,
        'stock_history': stock_history,
        'stock_realtime': stock_realtime
    }


@pytest.fixture
def mock_akshare_stock_zh_a_hist(mock_akshare_data: Dict[str, Any]) -> pd.DataFrame:
    """
    Mock specific AKShare function: stock_zh_a_hist
    
    This fixture provides data matching the format returned by
    akshare.stock_zh_a_hist() function.
    
    Args:
        mock_akshare_data: Dictionary containing mock data
    
    Returns:
        pd.DataFrame: Mock historical stock data
    """
    return mock_akshare_data['stock_history'].copy()


# =============================================================================
# Configuration Fixtures
# =============================================================================

@pytest.fixture
def sample_config() -> Dict[str, Any]:
    """
    Provide sample configuration for testing.
    
    This fixture returns a complete configuration dictionary
    matching the expected structure for the trading system.
    
    Returns:
        Dict[str, Any]: Sample configuration dictionary
    """
    return {
        'database': {
            'type': 'sqlite',
            'path': 'data/stocks.db',
            'pool_size': 5
        },
        'trading': {
            'initial_capital': 1000000,
            'commission_rate': 0.0003,
            'stamp_tax': 0.001,
            'min_trade_amount': 100
        },
        'strategy': {
            'name': 'default_strategy',
            'params': {
                'ma_short': 5,
                'ma_long': 20,
                'rsi_period': 14,
                'rsi_overbought': 70,
                'rsi_oversold': 30
            }
        },
        'risk': {
            'max_position_size': 0.1,
            'stop_loss_percent': 0.05,
            'take_profit_percent': 0.1,
            'max_drawdown': 0.2
        },
        'data': {
            'source': 'akshare',
            'cache_enabled': True,
            'cache_expire_hours': 24,
            'retry_times': 3,
            'retry_delay': 1
        },
        'logging': {
            'level': 'INFO',
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            'file': 'logs/trading.log',
            'console': True
        }
    }


@pytest.fixture
def sample_config_file(tmp_path: Path, sample_config: Dict[str, Any]) -> Optional[Path]:
    """
    Create a temporary configuration file for testing.
    
    Creates a YAML configuration file in a temporary directory
    and returns the path to the file.
    
    Args:
        tmp_path: pytest's built-in temporary path fixture
        sample_config: Sample configuration dictionary
    
    Returns:
        Path: Path to temporary configuration file
    
    Note:
        Requires PyYAML to be installed
    """
    try:
        import yaml
        
        config_file = tmp_path / "config.yaml"
        with open(config_file, 'w', encoding='utf-8') as f:
            yaml.dump(sample_config, f, default_flow_style=False, allow_unicode=True)
        
        return config_file
    except ImportError:
        pytest.skip("PyYAML not installed, skipping config file test")


# =============================================================================
# Test Data Fixtures
# =============================================================================

@pytest.fixture
def sample_stock_codes() -> list:
    """
    Provide a list of sample stock codes for testing.
    
    Returns:
        list: List of stock codes in standard format
    """
    return ['000001.SZ', '000002.SZ', '600000.SH', '600519.SH']


@pytest.fixture
def sample_trading_dates() -> pd.DatetimeIndex:
    """
    Provide sample trading dates for testing.
    
    Returns:
        pd.DatetimeIndex: DatetimeIndex of sample trading dates
    """
    return pd.date_range('2024-01-01', periods=20, freq='B')  # Business days


# =============================================================================
# Environment Fixtures
# =============================================================================

@pytest.fixture(autouse=True)
def reset_environment():
    """
    Automatically reset environment variables before and after each test.
    
    This fixture ensures tests run in isolation without interference
    from environment variables set by other tests.
    """
    # Store original environment
    original_env = os.environ.copy()
    
    yield
    
    # Restore original environment
    os.environ.clear()
    os.environ.update(original_env)


@pytest.fixture
def test_data_dir(tmp_path: Path) -> Path:
    """
    Create a temporary directory for test data files.
    
    Args:
        tmp_path: pytest's built-in temporary path fixture
    
    Returns:
        Path: Path to temporary data directory
    """
    data_dir = tmp_path / "test_data"
    data_dir.mkdir(exist_ok=True)
    return data_dir


# =============================================================================
# Utility Fixtures
# =============================================================================

@pytest.fixture
def assert_dataframe_equal():
    """
    Provide a utility function for comparing DataFrames in tests.
    
    Returns:
        Callable: Function to compare two DataFrames
    """
    def _compare(df1: pd.DataFrame, df2: pd.DataFrame, **kwargs):
        """Compare two DataFrames for equality."""
        pd.testing.assert_frame_equal(df1, df2, **kwargs)
    return _compare


@pytest.fixture
def assert_series_equal():
    """
    Provide a utility function for comparing Series in tests.
    
    Returns:
        Callable: Function to compare two Series
    """
    def _compare(s1: pd.Series, s2: pd.Series, **kwargs):
        """Compare two Series for equality."""
        pd.testing.assert_series_equal(s1, s2, **kwargs)
    return _compare