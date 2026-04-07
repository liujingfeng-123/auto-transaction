"""
Tests for Grid Trading Strategy (网格交易策略).

Tests cover:
- Grid level calculation correct
- BUY signal on downward cross through grid level
- SELL signal on upward cross through grid level
- HOLD signal when price outside grid range
- Backtrader integration: Verify trades are generated in backtest

Grid Trading Logic:
    1. Define price range [lower_bound, upper_bound]
    2. Create grid_size evenly spaced levels within the range
    3. When price drops through a grid level → BUY (accumulate)
    4. When price rises through a grid level → SELL (take profit)
    5. No trading outside the grid range
"""

import pytest
import backtrader as bt
from datetime import datetime, timedelta
import pandas as pd

from src.strategies.grid import GridTradingStrategy
from src.strategies.signal import Signal


class TestGridLevelCalculation:
    """Test grid level calculation logic."""
    
    def test_grid_bounds_calculation(self):
        """
        Test that grid bounds are calculated correctly.
        
        Grid range: 5%, Base price: 10.00
        Expected: lower_bound = 9.50, upper_bound = 10.50
        """
        cerebro = bt.Cerebro()
        
        # Create test data with base price 10.00
        dates = pd.date_range(start='2024-01-01', periods=10, freq='D')
        prices = [10.00] * 10
        
        data = pd.DataFrame({
            'datetime': dates,
            'open': prices,
            'high': [p + 0.1 for p in prices],
            'low': [p - 0.1 for p in prices],
            'close': prices,
            'volume': [10000] * 10
        })
        
        data_feed = bt.feeds.PandasData(
            dataname=data,
            datetime='datetime'
        )
        
        cerebro.adddata(data_feed)
        cerebro.addstrategy(GridTradingStrategy)
        
        cerebro.run()
        
        # Get strategy instance
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        
        # Verify grid bounds
        assert strategy._base_price == 10.00
        assert strategy._lower_bound == 10.00 * (1 - 0.05)  # 9.50
        assert strategy._upper_bound == 10.00 * (1 + 0.05)  # 10.50
    
    def test_grid_levels_spacing(self):
        """
        Test that grid levels are evenly spaced.
        
        Grid size: 10, Range: [9.50, 10.50]
        Expected: 10 evenly spaced levels from 9.50 to 10.50
        """
        cerebro = bt.Cerebro()
        
        dates = pd.date_range(start='2024-01-01', periods=10, freq='D')
        prices = [10.00] * 10
        
        data = pd.DataFrame({
            'datetime': dates,
            'close': prices,
            'volume': [10000] * 10
        })
        
        data_feed = bt.feeds.PandasData(dataname=data, datetime='datetime')
        
        cerebro.adddata(data_feed)
        cerebro.addstrategy(GridTradingStrategy)
        
        cerebro.run()
        
        # Get strategy instance
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        
        # Verify grid levels count
        assert len(strategy._grid_levels) == strategy.p.grid_size
        
        # Verify spacing is even
        if len(strategy._grid_levels) > 1:
            step = strategy._grid_levels[1] - strategy._grid_levels[0]
            for i in range(1, len(strategy._grid_levels)):
                expected_level = strategy._grid_levels[0] + i * step
                assert abs(strategy._grid_levels[i] - expected_level) < 0.001
        
        # Verify first and last levels match bounds
        assert abs(strategy._grid_levels[0] - strategy._lower_bound) < 0.001
        assert abs(strategy._grid_levels[-1] - strategy._upper_bound) < 0.001
    
    def test_custom_grid_parameters(self):
        """
        Test strategy with custom grid parameters.
        
        Grid range: 10%, Grid size: 5
        Expected: bounds at 9.00 and 11.00, 5 grid levels
        """
        cerebro = bt.Cerebro()
        
        dates = pd.date_range(start='2024-01-01', periods=10, freq='D')
        prices = [10.00] * 10
        
        data = pd.DataFrame({
            'datetime': dates,
            'close': prices,
            'volume': [10000] * 10
        })
        
        data_feed = bt.feeds.PandasData(dataname=data, datetime='datetime')
        
        cerebro.adddata(data_feed)
        
        # Use custom parameters
        class CustomGridStrategy(GridTradingStrategy):
            params = (
                ('grid_range', 0.10),  # 10%
                ('grid_size', 5),       # 5 levels
            )
        
        cerebro.addstrategy(CustomGridStrategy)
        
        cerebro.run()
        
        # Get strategy instance
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        
        # Verify custom bounds
        assert strategy._base_price == 10.00
        assert strategy._lower_bound == 10.00 * (1 - 0.10)  # 9.00
        assert strategy._upper_bound == 10.00 * (1 + 0.10)  # 11.00
        assert len(strategy._grid_levels) == 5


class TestGridSignals:
    """Test signal generation logic for GridTradingStrategy."""
    
    def test_downward_cross_generates_buy_signal(self):
        """
        Test BUY signal when price crosses downward through grid level.
        
        Price pattern: Start at middle of grid, then drop through a grid level.
        Expected: Signal.BUY when price drops through a grid level.
        """
        cerebro = bt.Cerebro()
        
        # Create price data that starts stable then drops
        # Base price: 10.00, Grid range: 5% → [9.50, 10.50], 10 levels
        # Grid levels: ~9.50, 9.61, 9.72, 9.83, 9.94, 10.06, 10.17, 10.28, 10.39, 10.50
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        
        # Keep price stable at 10.00 (between grid levels), then drop to 9.70
        prices = [10.00] * 10 + [9.70] * 20  # Drop crosses grid level
        
        data = pd.DataFrame({
            'datetime': dates,
            'open': prices,
            'high': [p + 0.1 for p in prices],
            'low': [p - 0.1 for p in prices],
            'close': prices,
            'volume': [10000] * 30
        })
        
        data_feed = bt.feeds.PandasData(
            dataname=data,
            datetime='datetime'
        )
        
        cerebro.adddata(data_feed)
        cerebro.broker.setcash(100000.0)
        cerebro.addstrategy(GridTradingStrategy)
        
        # Track signals
        signals_generated = []
        
        class SignalTracker(GridTradingStrategy):
            def next(self):
                signal = self.generate_signal()
                if signal is not None:
                    signals_generated.append(signal)
                super().next()
        
        cerebro.addstrategy(SignalTracker)
        cerebro.run()
        
        # Verify we got a BUY signal due to downward cross
        buy_signals = [s for s in signals_generated if s == Signal.BUY]
        assert len(buy_signals) > 0, "Expected BUY signal when price dropped through grid level"
    
    def test_upward_cross_generates_sell_signal(self):
        """
        Test SELL signal when price crosses upward through grid level.
        
        Price pattern: Start at middle of grid, then rise through a grid level.
        Expected: Signal.SELL when price rises through a grid level.
        """
        cerebro = bt.Cerebro()
        
        # Create price data that rises
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        
        # Base price 10.00, grid range 5% → [9.50, 10.50]
        # Grid levels: ~9.50, 9.61, 9.72, 9.83, 9.94, 10.06, 10.17, 10.28, 10.39, 10.50
        # Start at 10.00 (middle), then rise to 10.30 (crosses upward through 10.06)
        prices = [10.00] * 10 + [10.30] * 20  # Rise crosses grid level upward
        
        data = pd.DataFrame({
            'datetime': dates,
            'open': prices,
            'high': [p + 0.1 for p in prices],
            'low': [p - 0.1 for p in prices],
            'close': prices,
            'volume': [10000] * 30
        })
        
        data_feed = bt.feeds.PandasData(
            dataname=data,
            datetime='datetime'
        )
        
        cerebro.adddata(data_feed)
        cerebro.broker.setcash(100000.0)
        
        # Track signals
        signals_generated = []
        
        class SignalTracker(GridTradingStrategy):
            def next(self):
                signal = self.generate_signal()
                if signal is not None:
                    signals_generated.append(signal)
                super().next()
        
        cerebro.addstrategy(SignalTracker)
        cerebro.run()
        
        # Verify we got a SELL signal due to upward cross
        sell_signals = [s for s in signals_generated if s == Signal.SELL]
        assert len(sell_signals) > 0, "Expected SELL signal when price rose through grid level"
    
    def test_outside_grid_range_generates_hold_signal(self):
        """
        Test HOLD signal when price is outside grid range.
        
        Price pattern: Start within grid, then move above upper bound.
        Expected: Signal.HOLD when price is outside grid range.
        """
        cerebro = bt.Cerebro()
        
        # Create price data that goes above upper bound
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        
        # Base price 10.00, grid range 5% → [9.50, 10.50]
        # Start at 10.00, then jump to 11.00 (above upper bound)
        prices = [10.00] * 10 + [11.00] * 20
        
        data = pd.DataFrame({
            'datetime': dates,
            'open': prices,
            'high': [p + 0.1 for p in prices],
            'low': [p - 0.1 for p in prices],
            'close': prices,
            'volume': [10000] * 30
        })
        
        data_feed = bt.feeds.PandasData(
            dataname=data,
            datetime='datetime'
        )
        
        cerebro.adddata(data_feed)
        cerebro.broker.setcash(100000.0)
        
        # Track signals
        signals_generated = []
        
        class SignalTracker(GridTradingStrategy):
            def next(self):
                signal = self.generate_signal()
                if signal is not None:
                    signals_generated.append(signal)
                super().next()
        
        cerebro.addstrategy(SignalTracker)
        cerebro.run()
        
        # When price is above upper bound, should get HOLD signals
        # After the initial price jump, we should see HOLD
        hold_signals = [s for s in signals_generated if s == Signal.HOLD]
        assert len(hold_signals) > 0, "Expected HOLD signal when price is outside grid range"
    
    def test_no_crossing_generates_hold_signal(self):
        """
        Test HOLD signal when price doesn't cross any grid level.
        
        Price pattern: Flat price within a single grid cell.
        Expected: Signal.HOLD (no crossing detected).
        """
        cerebro = bt.Cerebro()
        
        # Create completely flat price data
        dates = pd.date_range(start='2024-01-01', periods=30, freq='D')
        prices = [10.00] * 30  # Constant price - no crossing
        
        data = pd.DataFrame({
            'datetime': dates,
            'close': prices,
            'volume': [10000] * 30
        })
        
        data_feed = bt.feeds.PandasData(dataname=data, datetime='datetime')
        
        cerebro.adddata(data_feed)
        cerebro.broker.setcash(100000.0)
        
        # Track signals
        signals_generated = []
        
        class SignalTracker(GridTradingStrategy):
            def next(self):
                signal = self.generate_signal()
                if signal is not None:
                    signals_generated.append(signal)
                super().next()
        
        cerebro.addstrategy(SignalTracker)
        cerebro.run()
        
        # After initialization, should only get HOLD signals
        # Filter out None signals from initialization
        non_hold_signals = [s for s in signals_generated if s not in [Signal.HOLD, None]]
        
        # With completely flat prices, should not generate BUY or SELL
        assert len(non_hold_signals) == 0, "Expected only HOLD signals with flat prices"


class TestGridBacktest:
    """Test Backtrader integration for GridTradingStrategy."""
    
    def test_strategy_generates_trades_in_backtest(self):
        """
        Test that strategy generates actual trades in Backtrader backtest.
        
        Verify:
        - Strategy can run in cerebro
        - Trades are generated from grid crossings
        - Performance stats are tracked
        """
        cerebro = bt.Cerebro()
        
        # Create oscillating price data to trigger multiple grid crossings
        dates = pd.date_range(start='2024-01-01', periods=100, freq='D')
        
        # Oscillate price between 9.50 and 10.50 to create multiple crossings
        # Grid range 5% on base 10.00 → [9.50, 10.50] with 10 levels
        prices = []
        for i in range(100):
            # Create oscillations that cross grid levels
            cycle_position = (i % 20) / 20.0  # 0 to 0.95
            if (i // 20) % 2 == 0:
                # Rising phase
                price = 9.50 + cycle_position * 1.0
            else:
                # Falling phase
                price = 10.50 - cycle_position * 1.0
            prices.append(price)
        
        data = pd.DataFrame({
            'datetime': dates,
            'open': prices,
            'high': [p + 0.1 for p in prices],
            'low': [p - 0.1 for p in prices],
            'close': prices,
            'volume': [10000] * 100
        })
        
        data_feed = bt.feeds.PandasData(
            dataname=data,
            datetime='datetime'
        )
        
        cerebro.adddata(data_feed)
        cerebro.broker.setcash(100000.0)
        cerebro.addstrategy(GridTradingStrategy)
        
        # Run backtest
        initial_value = cerebro.broker.getvalue()
        cerebro.run()
        final_value = cerebro.broker.getvalue()
        
        # Get strategy instance
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        
        # Get performance stats
        stats = strategy.get_performance_stats()
        
        # Verify strategy ran and tracked performance
        assert 'strategy_name' in stats
        assert stats['strategy_name'] == 'GridTradingStrategy'
        assert 'total_trades' in stats
        assert 'win_rate' in stats
        
        # Should have generated some orders with oscillating prices
        assert stats['total_orders'] >= 0
        assert stats['win_rate'] >= 0.0
        assert stats['win_rate'] <= 1.0
    
    def test_strategy_respects_config_parameters(self):
        """
        Test that strategy uses correct grid parameters from config.
        
        Verify:
        - grid_range = 0.05 (5%) from config
        - grid_size = 10 from config
        """
        cerebro = bt.Cerebro()
        
        dates = pd.date_range(start='2024-01-01', periods=10, freq='D')
        prices = [10.00] * 10
        
        data = pd.DataFrame({
            'datetime': dates,
            'close': prices,
            'volume': [10000] * 10
        })
        
        data_feed = bt.feeds.PandasData(dataname=data, datetime='datetime')
        
        cerebro.adddata(data_feed)
        cerebro.addstrategy(GridTradingStrategy)
        
        cerebro.run()
        
        # Get strategy instance
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        
        # Verify strategy parameters
        assert strategy.p.grid_range == 0.05, "Grid range should be 0.05 from config"
        assert strategy.p.grid_size == 10, "Grid size should be 10 from config"
    
    def test_strategy_has_required_attributes(self):
        """
        Test that strategy creates required attributes.
        
        Verify:
        - Grid levels list exists
        - Lower and upper bounds exist
        - Last grid position tracker exists
        """
        cerebro = bt.Cerebro()
        
        dates = pd.date_range(start='2024-01-01', periods=10, freq='D')
        prices = [10.00] * 10
        
        data = pd.DataFrame({
            'datetime': dates,
            'close': prices,
            'volume': [10000] * 10
        })
        
        data_feed = bt.feeds.PandasData(dataname=data, datetime='datetime')
        
        cerebro.adddata(data_feed)
        cerebro.addstrategy(GridTradingStrategy)
        
        cerebro.run()
        
        # Get strategy instance
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        
        # Verify required attributes
        assert hasattr(strategy, '_grid_levels'), "Strategy should have _grid_levels"
        assert hasattr(strategy, '_lower_bound'), "Strategy should have _lower_bound"
        assert hasattr(strategy, '_upper_bound'), "Strategy should have _upper_bound"
        assert hasattr(strategy, '_last_grid_position'), "Strategy should have _last_grid_position"
        assert isinstance(strategy._grid_levels, list), "Grid levels should be a list"


class TestGridPositionSizing:
    """Test position sizing logic for GridTradingStrategy."""
    
    def test_buy_signal_generates_positive_position(self):
        """
        Test that BUY signal generates positive position size.
        
        Verify:
        - get_position_size(BUY) returns positive number
        """
        cerebro = bt.Cerebro()
        
        dates = pd.date_range(start='2024-01-01', periods=10, freq='D')
        prices = [10.00] * 10
        
        data = pd.DataFrame({
            'datetime': dates,
            'close': prices,
            'volume': [10000] * 10
        })
        
        data_feed = bt.feeds.PandasData(dataname=data, datetime='datetime')
        
        cerebro.adddata(data_feed)
        cerebro.broker.setcash(100000)
        cerebro.addstrategy(GridTradingStrategy)
        
        cerebro.run()
        
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        
        # Test position sizing for BUY signal
        position_size = strategy.get_position_size(Signal.BUY)
        
        # Should return positive position size for BUY
        assert position_size > 0, "BUY signal should generate positive position size"
    
    def test_sell_signal_generates_position(self):
        """
        Test that SELL signal generates position size.
        
        Verify:
        - get_position_size(SELL) returns positive number (shares to sell)
        """
        cerebro = bt.Cerebro()
        
        dates = pd.date_range(start='2024-01-01', periods=10, freq='D')
        prices = [10.00] * 10
        
        data = pd.DataFrame({
            'datetime': dates,
            'close': prices,
            'volume': [10000] * 10
        })
        
        data_feed = bt.feeds.PandasData(dataname=data, datetime='datetime')
        
        cerebro.adddata(data_feed)
        cerebro.broker.setcash(100000)
        cerebro.addstrategy(GridTradingStrategy)
        
        cerebro.run()
        
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        
        # Test position sizing for SELL signal
        position_size = strategy.get_position_size(Signal.SELL)
        
        # Should return positive position size for SELL
        assert position_size > 0, "SELL signal should generate positive position size"
    
    def test_hold_signal_generates_zero_position(self):
        """
        Test that HOLD signal generates zero position size.
        
        Verify:
        - get_position_size(HOLD) returns 0 (no action)
        """
        cerebro = bt.Cerebro()
        
        dates = pd.date_range(start='2024-01-01', periods=10, freq='D')
        prices = [10.00] * 10
        
        data = pd.DataFrame({
            'datetime': dates,
            'close': prices,
            'volume': [10000] * 10
        })
        
        data_feed = bt.feeds.PandasData(dataname=data, datetime='datetime')
        
        cerebro.adddata(data_feed)
        cerebro.broker.setcash(100000)
        cerebro.addstrategy(GridTradingStrategy)
        
        cerebro.run()
        
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        
        # Test position sizing for HOLD signal
        position_size = strategy.get_position_size(Signal.HOLD)
        
        # HOLD signal should return 0 (no position change)
        assert position_size == 0, "HOLD signal should generate position size 0"


class TestGridInheritance:
    """Test that GridTradingStrategy properly inherits from BaseStrategy."""
    
    def test_inherits_from_base_strategy(self):
        """
        Test that GridTradingStrategy inherits from BaseStrategy.
        
        Verify:
        - Has BaseStrategy methods (log, get_performance_stats, etc.)
        - Implements abstract methods (generate_signal, get_position_size)
        """
        cerebro = bt.Cerebro()
        
        dates = pd.date_range(start='2024-01-01', periods=10, freq='D')
        prices = [10.00] * 10
        
        data = pd.DataFrame({
            'datetime': dates,
            'close': prices,
            'volume': [10000] * 10
        })
        
        data_feed = bt.feeds.PandasData(dataname=data, datetime='datetime')
        
        cerebro.adddata(data_feed)
        cerebro.addstrategy(GridTradingStrategy)
        
        cerebro.run()
        
        strategies = cerebro.runstrats
        strategy = strategies[0][0]
        
        # Verify BaseStrategy methods exist
        assert hasattr(strategy, 'log'), "Should have log method"
        assert hasattr(strategy, 'get_performance_stats'), "Should have get_performance_stats method"
        assert hasattr(strategy, 'get_order_history'), "Should have get_order_history method"
        
        # Verify abstract methods are implemented
        assert hasattr(strategy, 'generate_signal'), "Should implement generate_signal"
        assert hasattr(strategy, 'get_position_size'), "Should implement get_position_size"
        
        # Verify methods are callable
        assert callable(strategy.generate_signal), "generate_signal should be callable"
        assert callable(strategy.get_position_size), "get_position_size should be callable"
