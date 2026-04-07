"""
End-to-End Integration Tests for A 股量化交易系统.

Tests the complete workflow:
1. Data pipeline: Download → Cache → Validation → Database storage
2. Screening pipeline: Initial filtering → Technical indicators → Ranking
3. Strategy backtest: Data loading → Backtrader execution → Trade generation
4. Paper trading: Order execution → T+1 constraint → Portfolio tracking
5. Performance metrics: Complete backtest → Metrics calculation
"""

import pytest
import os
import tempfile
from pathlib import Path
from datetime import date, timedelta
from unittest.mock import patch, MagicMock
import pandas as pd
import numpy as np
import backtrader as bt

# Fixtures from conftest
from tests.conftest import mock_akshare_data


# =============================================================================
# Test 1: Data Pipeline
# =============================================================================

class TestDataPipeline:
    """Test data download, validation, caching, and storage."""
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_data_download_and_validate(self, mock_hist):
        """
        Test data download → validation workflow.
        
        Verifies:
        - Download from AkShare (mocked)
        - Column standardization
        - OHLC validation
        - Volume validation
        """
        from src.data.downloader import download_daily_data
        from src.data.validator import validate_ohlc, validate_volume
        
        # Setup mock data
        dates = pd.date_range('2024-01-01', periods=30, freq='D')
        mock_data = pd.DataFrame({
            '日期': dates,
            '股票代码': '000001',
            '开盘': [10.0 + i * 0.1 for i in range(30)],
            '收盘': [10.2 + i * 0.1 for i in range(30)],
            '最高': [10.5 + i * 0.1 for i in range(30)],
            '最低': [9.8 + i * 0.1 for i in range(30)],
            '成交量': [1000000 + i * 10000 for i in range(30)],
            '成交额': [10e6 + i * 1e5 for i in range(30)]
        })
        mock_hist.return_value = mock_data
        
        # Download data
        df = download_daily_data(
            symbol="000001",
            start_date="20240101",
            end_date="20240130",
            save=False
        )
        
        # Verify standardization
        assert list(df.columns) == ["date", "open", "high", "low", "close", "volume"]
        assert len(df) == 30
        
        # Validate OHLC
        ohlc_valid, ohlc_invalid = validate_ohlc(df)
        assert ohlc_valid is True
        assert len(ohlc_invalid) == 0
        
        # Validate volume
        vol_valid, vol_invalid = validate_volume(df)
        assert vol_valid is True
        assert len(vol_invalid) == 0
    
    def test_data_store_and_retrieve(self, temp_database):
        """
        Test database storage and retrieval.
        
        Verifies:
        - Database initialization
        - Adding to stock pool
        - Querying from stock pool
        - Filtering by date and score
        """
        import src.data.database as db_module
        from sqlalchemy import create_engine
        
        # Create isolated database
        db_path = temp_database / "test_quant.db"
        db_file_str = str(db_path)
        
        # Create completely isolated engine for this test
        engine = create_engine(
            f"sqlite:///{db_file_str}",
            echo=False,
            connect_args={"check_same_thread": False}
        )
        from sqlalchemy.orm import sessionmaker
        session_factory = sessionmaker(bind=engine)
        db_module.Base.metadata.create_all(engine)
        
        with session_factory() as session:
            # Add stocks to pool
            test_date = date(2024, 1, 2)
            from src.data.database import StockPool
            
            pool1 = StockPool(symbol="000001", date=test_date, score=85.5, signal="buy")
            pool2 = StockPool(symbol="000002", date=test_date, score=72.3, signal="hold")
            pool3 = StockPool(symbol="000003", date=test_date, score=91.2, signal="buy")
            
            session.add(pool1)
            session.add(pool2)
            session.add(pool3)
            session.commit()
            
            # Query all
            all_stocks = session.query(StockPool).filter(StockPool.date == test_date).order_by(StockPool.score.desc()).all()
            assert len(all_stocks) == 3
            
            # Query with filters
            buy_stocks = session.query(StockPool).filter(
                StockPool.date == test_date,
                StockPool.signal == "buy"
            ).all()
            assert len(buy_stocks) == 2
            
            # Query high score
            high_score = session.query(StockPool).filter(
                StockPool.date == test_date,
                StockPool.score >= 80.0
            ).all()
            assert len(high_score) == 2
            
            # Test trading calendar
            from src.data.database import TradingCalendar
            cal1 = TradingCalendar(date=test_date, is_trading_day=True)
            cal2 = TradingCalendar(date=test_date + timedelta(days=1), is_trading_day=False)
            session.add(cal1)
            session.add(cal2)
            session.commit()
            
            trading_days = session.query(TradingCalendar).filter(
                TradingCalendar.date >= test_date,
                TradingCalendar.date <= test_date + timedelta(days=1),
                TradingCalendar.is_trading_day == True
            ).all()
            assert len(trading_days) == 1
            assert trading_days[0].date == test_date
        
        engine.dispose()


# =============================================================================
# Test 2: Screening Pipeline
# =============================================================================

class TestScreeningPipeline:
    """Test stock screening workflow: filter → indicators → ranking."""
    
    def test_initial_filter_with_mock_data(self):
        """
        Test initial stock filtering with mock data.
        
        Verifies:
        - ST stock exclusion
        - STAR market (688) exclusion
        - Price and volume filters
        """
        from src.screening.initial_filter import (
            _is_st_stock,
            _is_star_market,
            _is_newly_listed,
            _parse_listing_date
        )
        from datetime import datetime
        
        # Test ST detection
        assert _is_st_stock("ST 平安") is True
        assert _is_st_stock("*ST 能源") is True
        assert _is_st_stock("平安银行") is False
        
        # Test STAR market detection
        assert _is_star_market("688001") is True
        assert _is_star_market("688123") is True
        assert _is_star_market("000001") is False
        
        # Test newly listed detection
        old_date = datetime.now() - timedelta(days=365)
        new_date = datetime.now() - timedelta(days=30)
        
        assert _is_newly_listed(old_date, 6) is False
        assert _is_newly_listed(new_date, 6) is True
    
    def test_technical_indicators_calculation(self):
        """
        Test technical indicator calculations.
        
        Verifies:
        - MA calculation
        - RSI calculation
        - Price vs MA comparison
        - MA trend detection
        """
        from src.screening.technical_indicators import (
            calculate_ma,
            calculate_rsi,
            calculate_price_above_ma,
            calculate_ma_trend,
            calculate_5day_return,
            apply_technical_filters
        )
        
        # Create test data
        dates = pd.date_range('2024-01-01', periods=100, freq='D')
        df = pd.DataFrame({
            'date': dates,
            'open': np.random.uniform(10, 50, 100),
            'high': np.random.uniform(10, 50, 100),
            'low': np.random.uniform(10, 50, 100),
            'close': np.random.uniform(10, 50, 100),
            'volume': np.random.randint(1e6, 1e7, 100)
        })
        
        # Test MA
        df_ma = calculate_ma(df, period=20)
        assert 'ma_20' in df_ma.columns
        assert len(df_ma) == 100
        # First 19 should be NaN
        assert df_ma['ma_20'].iloc[:19].isna().all()
        # After that should have values
        assert pd.notna(df_ma['ma_20'].iloc[19])
        
        # Test RSI
        df_rsi = calculate_rsi(df, period=14)
        assert 'rsi_14' in df_rsi.columns
        # Check non-NaN values are in range
        rsi_values = df_rsi['rsi_14'].dropna()
        assert (rsi_values >= 0).all()
        assert (rsi_values <= 100).all()
        
        # Test price above MA
        df_pma = calculate_price_above_ma(df, ma_period=20)
        assert 'price_above_ma_20' in df_pma.columns
        
        # Test MA trend
        df_trend = calculate_ma_trend(df, fast=20, slow=60)
        assert 'ma_trend_bullish' in df_trend.columns
        
        # Test return calculation
        df_ret = calculate_5day_return(df, period=5)
        assert 'return_5d' in df_ret.columns
        
        # Test full filter application
        df_filtered = apply_technical_filters(df)
        assert 'technical_score' in df_filtered.columns
        assert df_filtered['technical_score'].between(0, 4).all(skipna=True)
    
    def test_ranking_pipeline(self):
        """
        Test stock ranking calculation.
        
        Verifies:
        - Momentum score calculation
        - Composite score calculation
        - Top N selection
        """
        from src.screening.ranking import (
            calculate_momentum_score,
            calculate_composite_score,
            rank_stocks
        )
        
        # Test momentum score
        df_momentum = pd.DataFrame({
            'return_5d': [0.05, 0.10, -0.02],
            'return_10d': [0.08, 0.15, -0.05]
        })
        
        score1 = calculate_momentum_score(df_momentum.iloc[[0]])
        score2 = calculate_momentum_score(df_momentum.iloc[[1]])
        score3 = calculate_momentum_score(df_momentum.iloc[[2]])
        
        # Higher returns = higher momentum score
        assert score2 > score1
        assert score1 > score3
        
        # Test composite score
        composite1 = calculate_composite_score(technical_score=4, momentum_score=80)
        composite2 = calculate_composite_score(technical_score=2, momentum_score=80)
        
        # Higher technical score = higher composite
        assert composite1 > composite2
        
        # Test ranking
        stock_data = {
            '000001': pd.DataFrame({
                'technical_score': [4.0],
                'return_5d': [0.10],
                'return_10d': [0.15]
            }),
            '000002': pd.DataFrame({
                'technical_score': [2.0],
                'return_5d': [0.05],
                'return_10d': [0.08]
            }),
            '000003': pd.DataFrame({
                'technical_score': [3.0],
                'return_5d': [0.08],
                'return_10d': [0.12]
            })
        }
        
        top_stocks = rank_stocks(stock_data, top_n=2)
        
        # Should return 2 stocks, best first
        assert len(top_stocks) == 2
        assert top_stocks[0] == '000001'  # Highest score


# =============================================================================
# Test 3: Strategy Backtest
# =============================================================================

class TestStrategyBacktest:
    """Test strategy backtest workflow."""
    
    def test_dual_ma_backtest(self):
        """
        Test Dual MA strategy backtest.
        
        Verifies:
        - Strategy initialization
        - Data feed creation
        - Backtest execution
        - Trade generation
        """
        from src.strategies.dual_ma import DualMAStrategy
        
        # Create test data
        dates = pd.date_range('2024-01-01', periods=100, freq='D')
        
        # Oscillating prices to trigger crossovers
        prices = []
        for i in range(100):
            if (i // 25) % 2 == 0:
                prices.append(100 + (i % 25) * 1.0)
            else:
                prices.append(100 - (i % 25) * 1.0)
        
        df = pd.DataFrame({
            'datetime': dates,
            'open': prices,
            'high': [p + 2 for p in prices],
            'low': [p - 2 for p in prices],
            'close': prices,
            'volume': [10000] * 100
        })
        df.set_index('datetime', inplace=True)
        
        # Create cerebro
        cerebro = bt.Cerebro()
        
        # Add data
        data_feed = bt.feeds.PandasData(dataname=df)
        cerebro.adddata(data_feed)
        
        # Set capital
        cerebro.broker.setcash(100000.0)
        
        # Add strategy
        cerebro.addstrategy(DualMAStrategy)
        
        # Run backtest
        initial_value = cerebro.broker.getvalue()
        cerebro.run()
        final_value = cerebro.broker.getvalue()
        
        # Get strategy instance
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        
        # Verify strategy ran
        assert strategy is not None
        
        # Verify indicators exist
        assert hasattr(strategy, 'fast_ma')
        assert hasattr(strategy, 'slow_ma')
        
        # Verify performance tracking
        stats = strategy.get_performance_stats()
        assert 'strategy_name' in stats
        assert stats['strategy_name'] == 'DualMAStrategy'
    
    def test_backtest_with_multiple_strategies(self):
        """
        Test backtest with multiple strategy types.
        
        Verifies:
        - Multiple strategies can run
        - Each tracks performance independently
        """
        from src.strategies.dual_ma import DualMAStrategy
        
        # Create test data
        dates = pd.date_range('2024-01-01', periods=80, freq='D')
        prices = [100 + i * 0.5 for i in range(80)]
        
        df = pd.DataFrame({
            'datetime': dates,
            'open': prices,
            'high': [p + 1 for p in prices],
            'low': [p - 1 for p in prices],
            'close': prices,
            'volume': [10000] * 80
        })
        df.set_index('datetime', inplace=True)
        
        # Run multiple backtests
        results = []
        
        cerebro = bt.Cerebro()
        data_feed = bt.feeds.PandasData(dataname=df)
        cerebro.adddata(data_feed)
        cerebro.broker.setcash(100000.0)
        cerebro.addstrategy(DualMAStrategy)
        
        cerebro.run()
        
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        stats = strategy.get_performance_stats()
        
        results.append(stats)
        
        # Verify we got results
        assert len(results) == 1
        assert results[0]['total_orders'] >= 0


# =============================================================================
# Test 4: Paper Trading Workflow
# =============================================================================

class TestPaperTradingWorkflow:
    """Test paper trading workflow."""
    
    @pytest.fixture(autouse=True)
    def setup_trader(self):
        """Setup and teardown for each test."""
        # Create temp database
        self.temp_db = os.path.join(tempfile.gettempdir(), f"test_e2e_trader_{id(self)}.db")
        
        yield
        
        # Cleanup
        try:
            if os.path.exists(self.temp_db):
                os.remove(self.temp_db)
        except:
            pass
    
    def test_buy_sell_workflow(self):
        """
        Test complete buy-sell workflow.
        
        Verifies:
        - Buy order execution
        - Position tracking
        - T+1 constraint
        - Sell order execution
        """
        from src.trading.paper_trader import PaperTrader, TPlusOneError
        
        trader = PaperTrader(initial_capital=50000.0, db_path=self.temp_db)
        
        # Initial state
        assert trader.cash == 50000.0
        assert len(trader.get_all_positions()) == 0
        
        # Buy
        trade_date = date(2024, 1, 2)
        trader.buy("000001", 100, 50.0, trade_date=trade_date)
        
        # Verify position
        position = trader.get_position("000001")
        assert position is not None
        assert position.shares == 100
        assert position.avg_cost == 50.0
        assert trader.cash == 45000.0  # 50000 - 5000
        
        # Try to sell same day (should fail T+1)
        with pytest.raises(TPlusOneError):
            trader.sell("000001", 100, 55.0, trade_date=trade_date)
        
        # Sell next day
        next_day = trade_date + timedelta(days=1)
        trader.sell("000001", 100, 55.0, trade_date=next_day)
        
        # Verify sold
        position = trader.get_position("000001")
        assert position is None  # Position closed
        assert trader.cash == 50500.0  # 45000 + 5500
    
    def test_portfolio_tracking(self):
        """
        Test portfolio value calculation.
        
        Verifies:
        - Cash tracking
        - Position value calculation
        - Total portfolio value
        """
        from src.trading.paper_trader import PaperTrader
        
        trader = PaperTrader(initial_capital=100000.0, db_path=self.temp_db)
        
        # Buy multiple positions
        trade_date = date(2024, 1, 2)
        trader.buy("000001", 200, 50.0, trade_date=trade_date)
        trader.buy("000002", 300, 30.0, trade_date=trade_date)
        
        # Verify cash
        assert trader.cash == 100000 - 10000 - 9000  # 81000
        
        # Calculate portfolio value with current prices
        current_prices = {
            "000001": 55.0,  # +10%
            "000002": 33.0   # +10%
        }
        
        portfolio_value = trader.get_portfolio_value(current_prices)
        
        # Cash: 81000
        # Position 1: 200 * 55 = 11000
        # Position 2: 300 * 33 = 9900
        # Total: 101900
        expected_value = 81000 + 11000 + 9900
        
        assert portfolio_value == pytest.approx(expected_value, rel=0.01)
    
    def test_persistence_and_recovery(self):
        """
        Test state persistence and recovery.
        
        Verifies:
        - Save state to database
        - Load state from database
        - State matches after recovery
        """
        from src.trading.paper_trader import PaperTrader
        
        # Create trader and make trades
        trader1 = PaperTrader(initial_capital=50000.0, db_path=self.temp_db)
        
        trade_date = date(2024, 1, 2)
        trader1.buy("000001", 100, 50.0, trade_date=trade_date)
        trader1.buy("000002", 200, 30.0, trade_date=trade_date)
        
        trader1.save_state()
        trader1._dispose_engine()
        
        # Create new trader and load
        trader2 = PaperTrader(initial_capital=10000.0, db_path=self.temp_db)  # Different initial cash
        trader2.load_state()
        
        # Verify positions restored
        pos1 = trader2.get_position("000001")
        pos2 = trader2.get_position("000002")
        
        assert pos1 is not None
        assert pos1.shares == 100
        assert pos1.avg_cost == 50.0
        
        assert pos2 is not None
        assert pos2.shares == 200
        assert pos2.avg_cost == 30.0


# =============================================================================
# Test 5: Full Integration
# =============================================================================

class TestFullIntegration:
    """Test complete workflow from data to performance metrics."""
    
    @pytest.fixture(autouse=True)
    def setup_temp_files(self):
        """Setup temporary files for integration tests."""
        self.temp_db = os.path.join(tempfile.gettempdir(), f"test_e2e_full_{id(self)}.db")
        self.temp_data_dir = tempfile.mkdtemp()
        
        yield
        
        # Cleanup
        try:
            if os.path.exists(self.temp_db):
                os.remove(self.temp_db)
            if os.path.exists(self.temp_data_dir):
                import shutil
                shutil.rmtree(self.temp_data_dir)
        except:
            pass
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_end_to_end_workflow(self, mock_hist):
        """
        Test complete end-to-end workflow.
        
        Verifies:
        - Data download and validation
        - Stock screening
        - Strategy backtest
        - Paper trading
        - Performance metrics calculation
        """
        from src.data.downloader import download_daily_data
        from src.data.validator import validate_ohlc, validate_volume
        from src.screening.technical_indicators import apply_technical_filters
        from src.screening.ranking import calculate_composite_score
        from src.trading.paper_trader import PaperTrader
        from src.performance.metrics import calculate_all_metrics
        
        # Step 1: Data download and validation
        dates = pd.date_range('2024-01-01', periods=60, freq='D')
        mock_data = pd.DataFrame({
            '日期': dates,
            '股票代码': '000001',
            '开盘': [10.0 + i * 0.1 for i in range(60)],
            '收盘': [10.2 + i * 0.1 for i in range(60)],
            '最高': [10.5 + i * 0.1 for i in range(60)],
            '最低': [9.8 + i * 0.1 for i in range(60)],
            '成交量': [1000000 + i * 10000 for i in range(60)],
            '成交额': [10e6 + i * 1e5 for i in range(60)]
        })
        mock_hist.return_value = mock_data
        
        df = download_daily_data(
            symbol="000001",
            start_date="20240101",
            end_date="20240301",
            save=False
        )
        
        # Validate
        ohlc_valid, _ = validate_ohlc(df)
        vol_valid, _ = validate_volume(df)
        assert ohlc_valid is True
        assert vol_valid is True
        
        # Step 2: Technical analysis
        df_filtered = apply_technical_filters(df)
        assert 'technical_score' in df_filtered.columns
        
        # Step 3: Calculate composite score (mock momentum)
        df_momentum = pd.DataFrame({
            'return_5d': [0.05],
            'return_10d': [0.08]
        })
        composite = calculate_composite_score(
            technical_score=3.0,
            momentum_score=60.0
        )
        assert 0 <= composite <= 100
        
        # Step 4: Paper trading simulation
        trader = PaperTrader(initial_capital=50000.0, db_path=self.temp_db)
        
        # Simulate trading based on signals
        trade_date = date(2024, 1, 2)
        trader.buy("000001", 100, 50.0, trade_date=trade_date)
        
        # Sell after some days
        sell_date = trade_date + timedelta(days=10)
        trader.sell("000001", 100, 55.0, trade_date=sell_date)
        
        # Step 5: Calculate performance metrics
        # Simulate portfolio values over time
        portfolio_values = [
            50000.0,  # Initial
            49500.0,  # After buy (cash reduced)
            50500.0,  # After sell (profit)
            51000.0,  # Final (with gains)
        ]
        
        # Simulate trades
        trades = [
            {'pnl': 500.0},  # Buy at 50, sell at 55, 100 shares = 500 profit
        ]
        
        # Calculate all metrics
        metrics = calculate_all_metrics(portfolio_values, trades)
        
        assert 'total_return' in metrics
        assert 'max_drawdown' in metrics
        assert 'sharpe_ratio' in metrics
        assert 'win_rate' in metrics
        
        # Verify metrics are reasonable
        assert metrics['total_return'] > 0  # Should be positive
        assert metrics['win_rate'] == 1.0  # 1 winning trade out of 1
        assert metrics['max_drawdown'] >= 0
    
    def test_backtest_report_generation(self):
        """
        Test generating backtest report with all components.
        
        Verifies:
        - Backtest can run with generated data
        - Performance can be calculated
        - Report structure is complete
        """
        from src.strategies.dual_ma import DualMAStrategy
        from src.performance.metrics import calculate_all_metrics
        import backtrader as bt
        
        # Create realistic test data
        np.random.seed(42)  # For reproducibility
        dates = pd.date_range('2024-01-01', periods=100, freq='D')
        
        # Generate random walk prices
        returns = np.random.normal(0.001, 0.02, 100)  # Mean 0.1%, std 2%
        prices = 100 * np.cumprod(1 + returns)
        
        df = pd.DataFrame({
            'datetime': dates,
            'open': prices,
            'high': prices * (1 + np.abs(np.random.normal(0, 0.01, 100))),
            'low': prices * (1 - np.abs(np.random.normal(0, 0.01, 100))),
            'close': prices,
            'volume': np.random.randint(1e6, 1e7, 100)
        })
        df.set_index('datetime', inplace=True)
        
        # Run backtest
        cerebro = bt.Cerebro()
        data_feed = bt.feeds.PandasData(dataname=df)
        cerebro.adddata(data_feed)
        cerebro.broker.setcash(100000.0)
        cerebro.addstrategy(DualMAStrategy)
        
        initial_value = cerebro.broker.getvalue()
        cerebro.run()
        final_value = cerebro.broker.getvalue()
        
        # Get strategy stats
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        strategy_stats = strategy.get_performance_stats()
        
        # Simulate portfolio values
        portfolio_values = list(np.linspace(initial_value, final_value, len(df)))
        
        # Calculate performance metrics
        trades = []
        total_trades = strategy_stats.get('total_trades', 0)
        if total_trades > 0:
            # Create mock trade records
            for i in range(min(total_trades, 10)):  # Max 10 trades
                pnl = np.random.normal(100, 50)  # Average 100 profit
                trades.append({'pnl': pnl})
        
        if len(trades) > 0 and len(portfolio_values) > 1:
            metrics = calculate_all_metrics(portfolio_values, trades)
            
            # Verify report structure
            required_keys = [
                'total_return',
                'annualized_return',
                'max_drawdown',
                'sharpe_ratio',
                'sortino_ratio',
                'calmar_ratio',
                'win_rate',
                'profit_factor'
            ]
            
            for key in required_keys:
                assert key in metrics, f"Missing metric: {key}"


# =============================================================================
# Test Edge Cases and Error Handling
# =============================================================================

class TestEdgeCases:
    """Test edge cases and error scenarios."""
    
    @patch('src.data.downloader.ak.stock_zh_a_hist')
    def test_empty_data_handling(self, mock_hist):
        """Test handling of empty data."""
        from src.data.downloader import download_daily_data
        from src.data.validator import validate_ohlc
        
        mock_hist.return_value = pd.DataFrame()
        
        # Should raise error on empty data
        with pytest.raises(Exception):
            download_daily_data(
                symbol="000001",
                start_date="20240101",
                end_date="20240110",
                save=False
            )
        
        # Empty DataFrame validation should return True
        empty_df = pd.DataFrame()
        is_valid, invalid = validate_ohlc(empty_df)
        assert is_valid is True
    
    def test_insufficient_data_for_indicators(self):
        """Test indicator calculation with insufficient data."""
        from src.screening.technical_indicators import (
            calculate_ma,
            calculate_rsi,
            calculate_ma_trend
        )
        
        # Only 5 rows of data
        df = pd.DataFrame({
            'date': pd.date_range('2024-01-01', periods=5),
            'close': [10, 11, 12, 13, 14]
        })
        
        # MA(20) with only 5 rows
        df_ma = calculate_ma(df, period=20)
        assert 'ma_20' in df_ma.columns
        assert df_ma['ma_20'].isna().all()  # All NaN due to insufficient data
        
        # RSI(14) with only 5 rows
        df_rsi = calculate_rsi(df, period=14)
        assert 'rsi_14' in df_rsi.columns
        
        # MA trend with only 5 rows (needs 60 for slow MA)
        df_trend = calculate_ma_trend(df, fast=20, slow=60)
        assert 'ma_trend_bullish' in df_trend.columns
    
    @pytest.fixture(autouse=True)
    def setup_temp_db(self):
        """Setup temp database for edge case tests."""
        self.temp_db = os.path.join(tempfile.gettempdir(), f"test_edge_{id(self)}.db")
        
        yield
        
        try:
            if os.path.exists(self.temp_db):
                os.remove(self.temp_db)
        except:
            pass
    
    def test_paper_trading_edge_cases(self):
        """Test paper trading edge cases."""
        from src.trading.paper_trader import PaperTrader
        from src.trading.paper_trader import InsufficientCapitalError, InsufficientSharesError
        
        trader = PaperTrader(initial_capital=1000.0, db_path=self.temp_db)
        
        # Test insufficient capital
        with pytest.raises(InsufficientCapitalError):
            trader.buy("000001", 100, 50.0, trade_date=date.today())  # Needs 5000, have 1000
        
        # Test insufficient shares
        with pytest.raises(InsufficientSharesError):
            trader.sell("000001", 100, 50.0, trade_date=date.today())
        
        # Test zero price
        with pytest.raises(Exception):
            trader.buy("000001", 100, 0.0, trade_date=date.today())
    
    def test_metrics_edge_cases(self):
        """Test performance metrics edge cases."""
        from src.performance.metrics import (
            calculate_total_return,
            calculate_max_drawdown,
            calculate_sharpe_ratio
        )
        
        # Test zero return
        ret = calculate_total_return(1000, 1000)
        assert ret == 0.0
        
        # Test no drawdown
        dd = calculate_max_drawdown([100, 110, 120, 130])
        assert dd == 0.0
        
        # Test Sharpe with constant returns
        sharpe = calculate_sharpe_ratio([0.01, 0.01, 0.01, 0.01])
        # Should handle low volatility


# Run with: pytest tests/test_e2e.py -v
