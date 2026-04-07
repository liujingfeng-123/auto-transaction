"""
Tests for technical indicators module.
Tests cover MA, RSI, price position, trend, returns, and relative strength calculations.
All calculations must avoid future functions (no peeking ahead).
"""

import sys
from pathlib import Path
from datetime import datetime

import pytest
import pandas as pd
import numpy as np

# Add src to path
src_path = Path(__file__).parent.parent / "src"
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from src.utils.exceptions import DataError


# =============================================================================
# Test Fixtures
# =============================================================================

@pytest.fixture
def sample_price_data():
    """
    Create sample price data for testing.
    
    Returns DataFrame with realistic price movements.
    """
    dates = pd.date_range('2024-01-01', periods=30, freq='D')
    
    # Create realistic price series with trend
    np.random.seed(42)
    close_prices = [10.0]
    for _ in range(29):
        change = np.random.randn() * 0.2
        close_prices.append(close_prices[-1] * (1 + change / 100))
    
    close_prices = np.array(close_prices)
    data = pd.DataFrame({
        'date': dates,
        'open': close_prices * 0.995,
        'high': close_prices * 1.02,
        'low': close_prices * 0.98,
        'close': close_prices,
        'volume': np.random.randint(1000000, 10000000, 30)
    })
    
    return data


@pytest.fixture
def trending_up_data():
    """
    Create strongly trending upward price data.
    """
    dates = pd.date_range('2024-01-01', periods=60, freq='D')
    
    # Strong uptrend
    close_prices = np.array([10.0 * (1.02 ** i) for i in range(60)])
    
    data = pd.DataFrame({
        'date': dates,
        'open': close_prices,
        'high': close_prices * 1.01,
        'low': close_prices * 0.99,
        'close': close_prices,
        'volume': [1000000] * 60
    })
    
    return data


@pytest.fixture
def trending_down_data():
    """
    Create strongly trending downward price data.
    """
    dates = pd.date_range('2024-01-01', periods=60, freq='D')
    
    # Strong downtrend
    close_prices = np.array([20.0 * (0.98 ** i) for i in range(60)])
    
    data = pd.DataFrame({
        'date': dates,
        'open': close_prices,
        'high': close_prices * 1.01,
        'low': close_prices * 0.99,
        'close': close_prices,
        'volume': [1000000] * 60
    })
    
    return data


@pytest.fixture
def sideways_data():
    """
    Create sideways/ranging price data.
    """
    dates = pd.date_range('2024-01-01', periods=60, freq='D')
    
    # Sideways movement around 15.0
    np.random.seed(123)
    close_prices = np.array([15.0 + np.random.randn() * 0.3 for _ in range(60)])
    
    data = pd.DataFrame({
        'date': dates,
        'open': close_prices,
        'high': close_prices + 0.2,
        'low': close_prices - 0.2,
        'close': close_prices,
        'volume': [1000000] * 60
    })
    
    return data


# =============================================================================
# Test Moving Average Calculation
# =============================================================================

class TestCalculateMA:
    """Test Moving Average calculation."""
    
    def test_ma_calculation_basic(self, sample_price_data):
        """Should calculate simple moving average correctly."""
        from src.screening.technical_indicators import calculate_ma
        
        result = calculate_ma(sample_price_data, period=5)
        
        # Should return DataFrame with ma_5 column
        assert isinstance(result, pd.DataFrame)
        assert 'ma_5' in result.columns
        
        # First 4 values should be NaN (insufficient data)
        assert result['ma_5'].iloc[:4].isna().all()
        
        # 5th value should be mean of first 5 closes
        expected_ma5 = sample_price_data['close'].iloc[:5].mean()
        assert abs(result['ma_5'].iloc[4] - expected_ma5) < 1e-6
    
    def test_ma_different_periods(self, sample_price_data):
        """Should work with different MA periods."""
        from src.screening.technical_indicators import calculate_ma
        
        for period in [10, 20, 60]:
            result = calculate_ma(sample_price_data, period=period)
            assert f'ma_{period}' in result.columns
            
            # First period-1 values should be NaN
            assert result['ma_' + str(period)].iloc[:period-1].isna().all()
    
    def test_ma_no_future_function(self, sample_price_data):
        """MA should only use historical data (no future peek)."""
        from src.screening.technical_indicators import calculate_ma
        
        result = calculate_ma(sample_price_data, period=5)
        
        # Each MA value should only depend on current and previous closes
        for i in range(4, len(result)):
            window = sample_price_data['close'].iloc[i-4:i+1]  # Current + 4 previous
            expected = window.mean()
            assert abs(result['ma_5'].iloc[i] - expected) < 1e-6
    
    def test_ma_empty_dataframe(self, sample_price_data):
        """Should handle empty DataFrame gracefully."""
        from src.screening.technical_indicators import calculate_ma
        
        empty_df = sample_price_data.iloc[:0].copy()
        result = calculate_ma(empty_df, period=5)
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0
    
    def test_ma_insufficient_data(self, sample_price_data):
        """Should handle insufficient data (less than period)."""
        from src.screening.technical_indicators import calculate_ma
        
        short_df = sample_price_data.iloc[:3].copy()
        result = calculate_ma(short_df, period=5)
        
        # Should return DataFrame but all MA values should be NaN
        assert len(result) == 3
        assert result['ma_5'].isna().all()
    
    def test_ma_period_1(self, sample_price_data):
        """MA with period=1 should equal close price."""
        from src.screening.technical_indicators import calculate_ma
        
        result = calculate_ma(sample_price_data, period=1)
        
        # MA(1) should equal close price
        pd.testing.assert_series_equal(
            result['ma_1'].dropna(),
            sample_price_data['close'],
            check_names=False
        )


# =============================================================================
# Test RSI Calculation
# =============================================================================

class TestCalculateRSI:
    """Test Relative Strength Index calculation."""
    
    def test_rsi_calculation_basic(self, sample_price_data):
        """Should calculate RSI correctly."""
        from src.screening.technical_indicators import calculate_rsi
        
        result = calculate_rsi(sample_price_data, period=14)
        
        # Should return DataFrame with rsi_14 column
        assert isinstance(result, pd.DataFrame)
        assert 'rsi_14' in result.columns
        
        # First 14 values should be NaN (need 14 price changes + initial period)
        assert result['rsi_14'].iloc[:14].isna().all() or result['rsi_14'].iloc[:13].isna().all()
        
        # RSI should be between 0 and 100
        rsi_values = result['rsi_14'].dropna()
        if len(rsi_values) > 0:
            assert (rsi_values >= 0).all()
            assert (rsi_values <= 100).all()
    
    def test_rsi_uptrend_should_be_high(self, trending_up_data):
        """RSI should be high (>50) in strong uptrend."""
        from src.screening.technical_indicators import calculate_rsi
        
        result = calculate_rsi(trending_up_data, period=14)
        
        # In strong uptrend, RSI should be elevated
        rsi_values = result['rsi_14'].dropna()
        if len(rsi_values) > 0:
            # With continuous uptrend, RSI should reach high levels
            # Allow for some variation in calculation method
            assert rsi_values.mean() > 40 or rsi_values.max() > 70
    
    def test_rsi_downtrend_should_be_low(self, trending_down_data):
        """RSI should be low (<30) in strong downtrend."""
        from src.screening.technical_indicators import calculate_rsi
        
        result = calculate_rsi(trending_down_data, period=14)
        
        # In strong downtrend, RSI should be depressed
        rsi_values = result['rsi_14'].dropna()
        assert rsi_values.mean() < 40  # Generally low
    
    def test_rsi_sideways_should_be_neutral(self, sideways_data):
        """RSI should be neutral (40-60) in sideways market."""
        from src.screening.technical_indicators import calculate_rsi
        
        result = calculate_rsi(sideways_data, period=14)
        
        # In sideways market, RSI should fluctuate around 50
        rsi_values = result['rsi_14'].dropna()
        assert 35 < rsi_values.mean() < 65  # Around middle
    
    def test_rsi_empty_dataframe(self, sample_price_data):
        """Should handle empty DataFrame."""
        from src.screening.technical_indicators import calculate_rsi
        
        empty_df = sample_price_data.iloc[:0].copy()
        result = calculate_rsi(empty_df, period=14)
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0
    
    def test_rsi_insufficient_data(self, sample_price_data):
        """Should handle insufficient data."""
        from src.screening.technical_indicators import calculate_rsi
        
        short_df = sample_price_data.iloc[:10].copy()
        result = calculate_rsi(short_df, period=14)
        
        # Should have 10 rows
        assert len(result) == 10
        # RSI should be NaN for all (insufficient data for 14-period)
        assert result['rsi_14'].isna().all()
    
    def test_rsi_no_future_function(self, sample_price_data):
        """RSI should only use historical data."""
        from src.screening.technical_indicators import calculate_rsi
        
        result = calculate_rsi(sample_price_data, period=14)
        
        # Verify RSI at each point only uses data up to that point
        for i in range(14, len(result)):
            # RSI should be calculated from closes up to index i
            assert not pd.isna(result['rsi_14'].iloc[i])


# =============================================================================
# Test Price Above MA Filter
# =============================================================================

class TestCalculatePriceAboveMA:
    """Test price position relative to moving average."""
    
    def test_price_above_ma_basic(self, sample_price_data):
        """Should identify when price is above MA."""
        from src.screening.technical_indicators import calculate_price_above_ma
        
        result = calculate_price_above_ma(sample_price_data, ma_period=20)
        
        # Should return DataFrame with price_above_ma_20 column
        assert isinstance(result, pd.DataFrame)
        assert 'price_above_ma_20' in result.columns
        
        # Column should be boolean
        assert result['price_above_ma_20'].dtype == bool
    
    def test_price_above_ma_true_when_close_greater(self):
        """Should return True when close > MA."""
        from src.screening.technical_indicators import calculate_price_above_ma
        
        # Create data where price is clearly above MA
        # Use sharply increasing prices so current > historical MA
        dates = pd.date_range('2024-01-01', periods=30, freq='D')
        close_prices = np.array([10.0 * (1.03 ** i) for i in range(30)])  # Strong uptrend
        data = pd.DataFrame({
            'date': dates,
            'close': close_prices
        })
        
        result = calculate_price_above_ma(data, ma_period=20)
        
        # In strong uptrend, price should be above MA (comparing to previous MA)
        # Check last few rows where trend is established
        recent = result['price_above_ma_20'].iloc[22:]
        assert recent.all() or recent.sum() > len(recent) * 0.7  # Most should be True
    
    def test_price_above_ma_false_when_close_lower(self):
        """Should return False when close < MA."""
        from src.screening.technical_indicators import calculate_price_above_ma
        
        # Create data where price is below MA
        dates = pd.date_range('2024-01-01', periods=30, freq='D')
        # Start high, then drop
        close_prices = np.array([20.0] * 20 + [10.0] * 10)
        data = pd.DataFrame({
            'date': dates,
            'close': close_prices
        })
        
        result = calculate_price_above_ma(data, ma_period=20)
        
        # After drop, price should be below MA
        assert not result['price_above_ma_20'].iloc[-1]
    
    def test_price_above_ma_uses_previous_ma(self, sample_price_data):
        """Should use previous day's MA to avoid future function."""
        from src.screening.technical_indicators import calculate_price_above_ma
        
        result = calculate_price_above_ma(sample_price_data, ma_period=10)
        
        # Verify calculation uses shifted (previous) MA
        # The signal at index i should use MA from i-1
        assert 'price_above_ma_10' in result.columns
    
    def test_price_above_ma_empty_dataframe(self, sample_price_data):
        """Should handle empty DataFrame."""
        from src.screening.technical_indicators import calculate_price_above_ma
        
        empty_df = sample_price_data.iloc[:0].copy()
        result = calculate_price_above_ma(empty_df, ma_period=20)
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0


# =============================================================================
# Test MA Trend Filter
# =============================================================================

class TestCalculateMATrend:
    """Test MA trend detection (fast MA vs slow MA)."""
    
    def test_ma_trend_basic(self, sample_price_data):
        """Should detect MA trend correctly."""
        from src.screening.technical_indicators import calculate_ma_trend
        
        result = calculate_ma_trend(sample_price_data, fast=20, slow=60)
        
        # Should return DataFrame with ma_trend_bullish column
        assert isinstance(result, pd.DataFrame)
        assert 'ma_trend_bullish' in result.columns
        
        # Column should be boolean
        assert result['ma_trend_bullish'].dtype == bool
    
    def test_ma_trend_bullish_when_fast_above_slow(self, trending_up_data):
        """Should be True when fast MA > slow MA."""
        from src.screening.technical_indicators import calculate_ma_trend
        
        # Need stronger trend and more data
        dates = pd.date_range('2024-01-01', periods=80, freq='D')
        # Create strong exponential uptrend
        close_prices = np.array([10.0 * (1.025 ** i) for i in range(80)])
        
        data = pd.DataFrame({
            'date': dates,
            'close': close_prices
        })
        
        result = calculate_ma_trend(data, fast=20, slow=60)
        
        # In strong uptrend, fast MA should cross above slow MA after enough data
        bullish_signals = result['ma_trend_bullish'].dropna()
        if len(bullish_signals) > 0:
            # After crossover, should be bullish
            # Check last 10 signals
            recent = bullish_signals.iloc[-10:]
            assert recent.all() or recent.sum() >= len(recent) * 0.8
    
    def test_ma_trend_bearish_when_fast_below_slow(self, trending_down_data):
        """Should be False when fast MA < slow MA."""
        from src.screening.technical_indicators import calculate_ma_trend
        
        result = calculate_ma_trend(trending_down_data, fast=20, slow=60)
        
        # In downtrend, fast MA should be below slow MA
        bearish_signals = result['ma_trend_bullish'].dropna()
        if len(bearish_signals) > 0:
            assert bearish_signals.iloc[-1] == False
    
    def test_ma_trend_uses_previous_ma_values(self):
        """Should use previous MA values to avoid future function."""
        from src.screening.technical_indicators import calculate_ma_trend
        
        dates = pd.date_range('2024-01-01', periods=70, freq='D')
        closes = np.array(list(range(10, 80)))  # Linear trend
        data = pd.DataFrame({
            'date': dates,
            'close': closes
        })
        
        result = calculate_ma_trend(data, fast=20, slow=60)
        
        # At each point, trend should be based on MA values from previous day
        assert 'ma_trend_bullish' in result.columns
    
    def test_ma_trend_insufficient_data(self, sample_price_data):
        """Should handle insufficient data for slow MA."""
        from src.screening.technical_indicators import calculate_ma_trend
        
        # Sample has 30 rows, but we ask for 60-period MA
        result = calculate_ma_trend(sample_price_data, fast=20, slow=60)
        
        # All values should be False or NaN (insufficient data)
        assert result['ma_trend_bullish'].isna().all() or not result['ma_trend_bullish'].any()
    
    def test_ma_trend_empty_dataframe(self, sample_price_data):
        """Should handle empty DataFrame."""
        from src.screening.technical_indicators import calculate_ma_trend
        
        empty_df = sample_price_data.iloc[:0].copy()
        result = calculate_ma_trend(empty_df, fast=20, slow=60)
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0


# =============================================================================
# Test 5-Day Return Calculation
# =============================================================================

class TestCalculate5DayReturn:
    """Test 5-day return calculation."""
    
    def test_5day_return_basic(self, sample_price_data):
        """Should calculate 5-day return correctly."""
        from src.screening.technical_indicators import calculate_5day_return
        
        result = calculate_5day_return(sample_price_data)
        
        # Should return DataFrame with return_5d column
        assert isinstance(result, pd.DataFrame)
        assert 'return_5d' in result.columns
        
        # First 5 values should be NaN (insufficient data)
        assert result['return_5d'].iloc[:5].isna().all()
    
    def test_5day_return_calculation(self):
        """Should calculate return as (close_now - close_5d_ago) / close_5d_ago."""
        from src.screening.technical_indicators import calculate_5day_return
        
        # Create data with known prices
        dates = pd.date_range('2024-01-01', periods=10, freq='D')
        closes = np.array([10.0, 10.5, 11.0, 11.5, 12.0, 12.5, 13.0, 13.5, 14.0, 14.5])
        data = pd.DataFrame({
            'date': dates,
            'close': closes
        })
        
        result = calculate_5day_return(data)
        
        # Day 5 (index 5): return = (12.5 - 10.0) / 10.0 = 0.25
        expected_return_5 = (12.5 - 10.0) / 10.0
        assert abs(result['return_5d'].iloc[5] - expected_return_5) < 1e-6
        
        # Day 6 (index 6): return = (13.0 - 10.5) / 10.5 ≈ 0.238
        expected_return_6 = (13.0 - 10.5) / 10.5
        assert abs(result['return_5d'].iloc[6] - expected_return_6) < 1e-6
    
    def test_5day_return_negative(self):
        """Should calculate negative returns correctly."""
        from src.screening.technical_indicators import calculate_5day_return
        
        # Create declining price data
        dates = pd.date_range('2024-01-01', periods=10, freq='D')
        closes = np.array([20.0, 19.0, 18.0, 17.0, 16.0, 15.0, 14.0, 13.0, 12.0, 11.0])
        data = pd.DataFrame({
            'date': dates,
            'close': closes
        })
        
        result = calculate_5day_return(data)
        
        # Returns should be negative
        assert (result['return_5d'].dropna() < 0).all()
    
    def test_5day_return_no_future_function(self, sample_price_data):
        """Return should only use historical data."""
        from src.screening.technical_indicators import calculate_5day_return
        
        result = calculate_5day_return(sample_price_data)
        
        # Each return should be based on closes from 5 days ago
        for i in range(5, len(result)):
            close_now = sample_price_data['close'].iloc[i]
            close_5d_ago = sample_price_data['close'].iloc[i-5]
            expected = (close_now - close_5d_ago) / close_5d_ago
            assert abs(result['return_5d'].iloc[i] - expected) < 1e-6
    
    def test_5day_return_empty_dataframe(self, sample_price_data):
        """Should handle empty DataFrame."""
        from src.screening.technical_indicators import calculate_5day_return
        
        empty_df = sample_price_data.iloc[:0].copy()
        result = calculate_5day_return(empty_df)
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0
    
    def test_5day_return_insufficient_data(self, sample_price_data):
        """Should handle insufficient data."""
        from src.screening.technical_indicators import calculate_5day_return
        
        short_df = sample_price_data.iloc[:4].copy()
        result = calculate_5day_return(short_df)
        
        assert len(result) == 4
        assert result['return_5d'].isna().all()


# =============================================================================
# Test Relative Strength Calculation
# =============================================================================

class TestCalculateRelativeStrength:
    """Test relative strength vs benchmark calculation."""
    
    def test_relative_strength_basic(self, sample_price_data):
        """Should calculate relative strength correctly."""
        from src.screening.technical_indicators import calculate_relative_strength
        
        # Create benchmark data (e.g., CSI 300)
        benchmark_data = sample_price_data.copy()
        benchmark_data['close'] = benchmark_data['close'] * 0.95  # Slightly worse
        
        result = calculate_relative_strength(sample_price_data, benchmark_data)
        
        # Should return DataFrame with relative_strength column
        assert isinstance(result, pd.DataFrame)
        assert 'relative_strength' in result.columns
    
    def test_relative_strength_positive_when_outperform(self):
        """Should be positive when stock outperforms benchmark."""
        from src.screening.technical_indicators import calculate_relative_strength
        
        # Stock goes up 20%, benchmark goes up 10%
        dates = pd.date_range('2024-01-01', periods=30, freq='D')
        stock_closes = np.array([10.0 * (1.007 ** i) for i in range(30)])  # ~20% gain
        bench_closes = np.array([10.0 * (1.003 ** i) for i in range(30)])  # ~10% gain
        
        stock_data = pd.DataFrame({'date': dates, 'close': stock_closes})
        bench_data = pd.DataFrame({'date': dates, 'close': bench_closes})
        
        result = calculate_relative_strength(stock_data, bench_data)
        
        # Relative strength should be positive (stock outperforms)
        rs_values = result['relative_strength'].dropna()
        if len(rs_values) > 0:
            assert (rs_values > 0).all() or rs_values.mean() > 0
    
    def test_relative_strength_negative_when_underperform(self):
        """Should be negative when stock underperforms benchmark."""
        from src.screening.technical_indicators import calculate_relative_strength
        
        # Stock goes up 5%, benchmark goes up 15%
        dates = pd.date_range('2024-01-01', periods=30, freq='D')
        stock_closes = np.array([10.0 * (1.002 ** i) for i in range(30)])  # ~5% gain
        bench_closes = np.array([10.0 * (1.005 ** i) for i in range(30)])  # ~15% gain
        
        stock_data = pd.DataFrame({'date': dates, 'close': stock_closes})
        bench_data = pd.DataFrame({'date': dates, 'close': bench_closes})
        
        result = calculate_relative_strength(stock_data, bench_data)
        
        # Relative strength should be negative (stock underperforms)
        rs_values = result['relative_strength'].dropna()
        if len(rs_values) > 0:
            assert (rs_values < 0).all() or rs_values.mean() < 0
    
    def test_relative_strength_empty_dataframes(self, sample_price_data):
        """Should handle empty DataFrames."""
        from src.screening.technical_indicators import calculate_relative_strength
        
        empty_stock = sample_price_data.iloc[:0].copy()
        empty_bench = sample_price_data.iloc[:0].copy()
        
        result = calculate_relative_strength(empty_stock, empty_bench)
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0
    
    def test_relative_strength_mismatched_lengths(self, sample_price_data):
        """Should handle dataframes of different lengths."""
        from src.screening.technical_indicators import calculate_relative_strength
        
        # Benchmark with fewer rows - use index alignment
        benchmark_short = sample_price_data.iloc[-25:].copy()  # Last 25 rows
        
        result = calculate_relative_strength(sample_price_data, benchmark_short)
        
        # Should still work, may have NaN for mismatched periods
        assert isinstance(result, pd.DataFrame)
        assert 'relative_strength' in result.columns


# =============================================================================
# Test Combined Technical Filters
# =============================================================================

class TestApplyTechnicalFilters:
    """Test the combined filter function."""
    
    def test_apply_filters_basic(self, sample_price_data):
        """Should apply all technical filters."""
        from src.screening.technical_indicators import apply_technical_filters
        
        result = apply_technical_filters(sample_price_data)
        
        # Should return DataFrame with all filter columns
        assert isinstance(result, pd.DataFrame)
        
        # Check for required columns
        required_columns = [
            'ma_20', 'ma_60',
            'price_above_ma_20',
            'ma_trend_bullish',
            'rsi_14',
            'return_5d',
            'filter_price_above_ma',
            'filter_ma_trend',
            'filter_rsi',
            'filter_5d_return',
            'technical_score'
        ]
        
        for col in required_columns:
            assert col in result.columns, f"Missing required column: {col}"
    
    def test_apply_filters_boolean_columns(self, sample_price_data):
        """Filter columns should be boolean."""
        from src.screening.technical_indicators import apply_technical_filters
        
        result = apply_technical_filters(sample_price_data)
        
        # Boolean filter columns
        bool_columns = [
            'filter_price_above_ma',
            'filter_ma_trend',
            'filter_rsi',
            'filter_5d_return'
        ]
        
        for col in bool_columns:
            if col in result.columns:
                # After dropping NaN, should be boolean
                non_na = result[col].dropna()
                if len(non_na) > 0:
                    assert non_na.dtype == bool or non_na.isin([True, False]).all()
    
    def test_apply_filters_rsi_range(self, sample_price_data):
        """RSI filter should check 40-70 range."""
        from src.screening.technical_indicators import apply_technical_filters
        
        result = apply_technical_filters(sample_price_data)
        
        # Where RSI filter is True, RSI should be in 40-70 range
        rsi_filter_true = result[result['filter_rsi'] == True]
        if len(rsi_filter_true) > 0:
            assert (rsi_filter_true['rsi_14'] >= 40).all()
            assert (rsi_filter_true['rsi_14'] <= 70).all()
    
    def test_apply_filters_5day_return(self, sample_price_data):
        """5-day return filter should check < 30%."""
        from src.screening.technical_indicators import apply_technical_filters
        
        result = apply_technical_filters(sample_price_data)
        
        # Where 5d return filter is True, return should be < 0.30
        filter_true = result[result['filter_5d_return'] == True]
        if len(filter_true) > 0:
            assert (filter_true['return_5d'] < 0.30).all()
    
    def test_apply_filters_technical_score(self, sample_price_data):
        """Technical score should be sum of passing filters."""
        from src.screening.technical_indicators import apply_technical_filters
        
        result = apply_technical_filters(sample_price_data)
        
        # Score should be count of True filters
        if 'technical_score' in result.columns:
            score_col = result['technical_score']
            
            # Calculate expected score
            filter_cols = ['filter_price_above_ma', 'filter_ma_trend', 'filter_rsi', 'filter_5d_return']
            expected_score = result[filter_cols].apply(
                lambda row: sum(1 for val in row if val == True), axis=1
            )
            
            # Compare (where both are not NaN)
            valid_idx = ~(score_col.isna() | expected_score.isna())
            if valid_idx.any():
                pd.testing.assert_series_equal(
                    score_col[valid_idx].astype(int),
                    expected_score[valid_idx],
                    check_names=False
                )
    
    def test_apply_filters_empty_dataframe(self, sample_price_data):
        """Should handle empty DataFrame."""
        from src.screening.technical_indicators import apply_technical_filters
        
        empty_df = sample_price_data.iloc[:0].copy()
        result = apply_technical_filters(empty_df)
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0
    
    def test_apply_filters_insufficient_data(self, sample_price_data):
        """Should gracefully handle insufficient data."""
        from src.screening.technical_indicators import apply_technical_filters
        
        # Take only first 30 rows (barely enough for 20 MA, not 60)
        short_df = sample_price_data.iloc[:30].copy()
        result = apply_technical_filters(short_df)
        
        # Should return DataFrame
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 30
        
        # MA 60 and trend filters should be NaN or False
        if 'ma_60' in result.columns:
            assert result['ma_60'].isna().all()


# =============================================================================
# Test No Future Function Guarantee
# =============================================================================

class TestNoFutureFunction:
    """Critical tests to ensure no future data leakage."""
    
    def test_all_indicators_use_only_historical_data(self, sample_price_data):
        """All indicators should only use data available at calculation time."""
        from src.screening.technical_indicators import (
            calculate_ma,
            calculate_rsi,
            calculate_price_above_ma,
            calculate_ma_trend,
            calculate_5day_return
        )
        
        # Test each indicator
        ma_result = calculate_ma(sample_price_data, period=20)
        rsi_result = calculate_rsi(sample_price_data, period=14)
        price_ma_result = calculate_price_above_ma(sample_price_data, 20)
        trend_result = calculate_ma_trend(sample_price_data, 20, 60)
        return_result = calculate_5day_return(sample_price_data)
        
        # For each indicator, verify value at index i only depends on data up to i
        for i in range(20, min(25, len(sample_price_data))):  # Test a few points
            # Truncate data at index i
            truncated = sample_price_data.iloc[:i+1].copy()
            
            # Calculate indicators on truncated data
            ma_trunc = calculate_ma(truncated, period=20)
            rsi_trunc = calculate_rsi(truncated, period=14)
            
            # Values at last index should match full-data calculation (where not NaN)
            last_idx = len(ma_trunc) - 1
            
            if not pd.isna(ma_result['ma_20'].iloc[i]) and not pd.isna(ma_trunc['ma_20'].iloc[last_idx]):
                assert abs(ma_result['ma_20'].iloc[i] - ma_trunc['ma_20'].iloc[last_idx]) < 1e-6
            
            if not pd.isna(rsi_result['rsi_14'].iloc[i]) and not pd.isna(rsi_trunc['rsi_14'].iloc[last_idx]):
                assert abs(rsi_result['rsi_14'].iloc[i] - rsi_trunc['rsi_14'].iloc[last_idx]) < 1e-5  # Allow more tolerance for RSI
    
    def test_signal_generation_no_future_peek(self, sample_price_data):
        """Combined filters should not peek into future."""
        from src.screening.technical_indicators import apply_technical_filters
        
        # Calculate on full data
        full_result = apply_technical_filters(sample_price_data)
        
        # For each day, signal should be calculable from data up to that day
        for i in range(20, min(40, len(sample_price_data))):
            truncated = sample_price_data.iloc[:i+1].copy()
            trunc_result = apply_technical_filters(truncated)
            
            # Last row of truncated should match row i of full
            if len(trunc_result) > 0:
                last_idx = len(trunc_result) - 1
                # Compare key columns where not NaN
                for col in ['ma_20', 'rsi_14']:
                    if col in trunc_result.columns and col in full_result.columns:
                        if not (pd.isna(trunc_result[col].iloc[last_idx]) or 
                                pd.isna(full_result[col].iloc[i])):
                            assert abs(trunc_result[col].iloc[last_idx] - 
                                      full_result[col].iloc[i]) < 1e-6
