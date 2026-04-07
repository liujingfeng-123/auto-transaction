"""
Minimal verification test for BaseStrategy.
Tests that the strategy can be instantiated and used with Backtrader.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_imports():
    """Test that BaseStrategy can be imported."""
    from src.strategies.base import BaseStrategy
    assert BaseStrategy is not None
    print("[OK] BaseStrategy import successful")


def test_abstract_methods():
    """Test that abstract methods are correctly defined."""
    from src.strategies.base import BaseStrategy
    
    assert hasattr(BaseStrategy, '__abstractmethods__')
    assert 'generate_signal' in BaseStrategy.__abstractmethods__
    assert 'get_position_size' in BaseStrategy.__abstractmethods__
    print(f"[OK] Abstract methods defined: {BaseStrategy.__abstractmethods__}")


def test_inheritance():
    """Test that BaseStrategy inherits from backtrader.Strategy."""
    from src.strategies.base import BaseStrategy
    import backtrader as bt
    
    assert issubclass(BaseStrategy, bt.Strategy)
    print(f"[OK] Inherits from: {BaseStrategy.__bases__[0]}")


def test_concrete_strategy():
    """Test that a concrete strategy can be instantiated and run."""
    from src.strategies.base import BaseStrategy
    import backtrader as bt
    import pandas as pd
    
    class TestStrategy(BaseStrategy):
        def generate_signal(self):
            return 1 if len(self.data) > 10 else None
        
        def get_position_size(self, signal):
            return 100 if signal > 0 else 0
    
    # Create cerebro
    cerebro = bt.Cerebro()
    cerebro.addstrategy(TestStrategy)
    
    # Create sample data
    df = pd.DataFrame({
        'open': [10.0 + i * 0.1 for i in range(50)],
        'high': [10.5 + i * 0.1 for i in range(50)],
        'low': [9.5 + i * 0.1 for i in range(50)],
        'close': [10.2 + i * 0.1 for i in range(50)],
        'volume': [1000] * 50,
        'openinterest': [0] * 50,
    })
    df.index = pd.date_range(start='2024-01-01', periods=50, freq='D')
    
    # Add data and run
    data = bt.feeds.PandasData(dataname=df)
    cerebro.adddata(data)
    
    results = cerebro.run()
    print("[OK] Concrete strategy executed successfully")
    print("[OK] All tests passed!")


if __name__ == "__main__":
    print("=" * 60)
    print("BASE STRATEGY VERIFICATION")
    print("=" * 60)
    test_imports()
    test_abstract_methods()
    test_inheritance()
    test_concrete_strategy()
    print("=" * 60)
