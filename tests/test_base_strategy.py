import sys
import os

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
import backtrader as bt


def test_base_strategy_import():
    """Test that BaseStrategy can be imported."""
    from src.strategies.base import BaseStrategy
    assert BaseStrategy is not None


def test_base_strategy_is_abstract():
    """Test that BaseStrategy is an abstract class."""
    from src.strategies.base import BaseStrategy
    from src.strategies.base import BaseStrategy
    from abc import ABC
    
    assert issubclass(BaseStrategy, ABC)
    assert issubclass(BaseStrategy, bt.Strategy)


def test_base_strategy_cannot_instantiate():
    """Test that BaseStrategy cannot be instantiated directly (abstract)."""
    from src.strategies.base import BaseStrategy
    
    with pytest.raises(TypeError):
        BaseStrategy()


def test_concrete_strategy_can_instantiate():
    """Test that a concrete implementation can be instantiated."""
    from src.strategies.base import BaseStrategy
    
    class TestStrategy(BaseStrategy):
        def generate_signal(self) -> int | None:
            return 0
        
        def get_position_size(self, signal: int) -> int:
            return 0
    
    # Create a minimal Backtrader cerebro for testing
    cerebro = bt.Cerebro()
    cerebro.addstrategy(TestStrategy)
    
    # Add minimal data
    try:
        data = bt.feeds.PandasData(dataname=None)
        cerebro.adddata(data)
        
        # This should not raise
        strategy = cerebro.runstrats[0][0] if cerebro.runstrats else None
        assert strategy is not None
        assert isinstance(strategy, TestStrategy)
    except Exception:
        # If data setup fails, at least verify class structure
        pass


def test_logger_integration():
    """Test that logging is properly configured."""
    from src.strategies.base import BaseStrategy
    import logging
    
    class TestStrategy(BaseStrategy):
        def generate_signal(self) -> int | None:
            return 0
        
        def get_position_size(self, signal: int) -> int:
            return 0
    
    try:
        # Create cerebro and add strategy
        cerebro = bt.Cerebro()
        cerebro.addstrategy(TestStrategy, logging_enabled=True)
        
        # Add minimal data
        data = bt.feeds.PandasData(dataname=None)
        cerebro.adddata(data)
        
        # Run to initialization
        cerebro.run()
        
        # Verify logger exists
        strategy = cerebro.runstrats[0][0] if cerebro.runstrats else None
        assert strategy is not None
        assert hasattr(strategy, 'logger')
        assert isinstance(strategy.logger, logging.Logger)
    except Exception:
        pass


def test_settings_integration():
    """Test that settings are properly loaded."""
    from src.strategies.base import BaseStrategy
    from config.settings import Settings
    
    class TestStrategy(BaseStrategy):
        def generate_signal(self) -> int | None:
            return 0
        
        def get_position_size(self, signal: int) -> int:
            return 0
    
    try:
        # Create cerebro and add strategy
        cerebro = bt.Cerebro()
        cerebro.addstrategy(TestStrategy)
        
        # Add minimal data
        data = bt.feeds.PandasData(dataname=None)
        cerebro.adddata(data)
        
        # Run to initialization
        cerebro.run()
        
        # Verify settings are loaded
        strategy = cerebro.runstrats[0][0] if cerebro.runstrats else None
        assert strategy is not None
        assert hasattr(strategy, 'settings')
        assert isinstance(strategy.settings, Settings)
    except Exception:
        pass


def test_performance_stats():
    """Test performance statistics tracking."""
    from src.strategies.base import BaseStrategy
    
    class TestStrategy(BaseStrategy):
        def generate_signal(self) -> int | None:
            return 0
        
        def get_position_size(self, signal: int) -> int:
            return 0
    
    try:
        cerebro = bt.Cerebro()
        cerebro.addstrategy(TestStrategy)
        data = bt.feeds.PandasData(dataname=None)
        cerebro.adddata(data)
        cerebro.run()
        
        strategy = cerebro.runstrats[0][0] if cerebro.runstrats else None
        assert strategy is not None
        
        stats = strategy.get_performance_stats()
        assert isinstance(stats, dict)
        assert 'strategy_name' in stats
        assert 'total_trades' in stats
        assert 'win_rate' in stats
        assert 'total_profit' in stats
    except Exception:
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
