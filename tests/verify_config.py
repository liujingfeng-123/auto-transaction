"""
Configuration System Verification Script
Tests all aspects of the configuration management system.
"""

import sys
from config.settings import Settings, get_settings, reload_settings

def test_default_values():
    """Test default configuration values."""
    print("\n=== Testing Default Values ===")
    s = Settings()
    
    # Strategy defaults
    assert s.strategy.dual_ma.fast_period == 10
    assert s.strategy.dual_ma.slow_period == 30
    assert s.strategy.bollinger.period == 20
    assert s.strategy.bollinger.std_dev == 2.0
    assert s.strategy.grid.grid_range == 0.05
    assert s.strategy.grid.grid_size == 10
    print("[PASS] Strategy defaults correct")
    
    # Risk defaults
    assert s.risk.stop_loss_pct == 0.05
    assert s.risk.take_profit_pct == 0.10
    assert s.risk.max_drawdown_pct == 0.15
    assert s.risk.max_positions == 3
    print("[PASS] Risk defaults correct")
    
    # Data defaults
    assert s.data.cache_dir == "data/"
    assert s.data.rate_limit_seconds == 3.0
    print("[PASS] Data defaults correct")
    
    # UI defaults
    assert s.ui.theme == "light"
    assert s.ui.default_page == "dashboard"
    print("[PASS] UI defaults correct")
    
    # Capital defaults
    assert s.capital.initial_capital == 5000.0
    print("[PASS] Capital defaults correct")
    
    print("[PASS] All default values verified successfully\n")


def test_serialization():
    """Test serialization and deserialization."""
    print("=== Testing Serialization ===")
    s = Settings()
    
    # Test to_dict
    d = s.to_dict()
    assert isinstance(d, dict)
    assert 'strategy' in d
    assert 'risk' in d
    assert 'data' in d
    assert 'ui' in d
    assert 'capital' in d
    print("[PASS] to_dict() works correctly")
    
    # Test from_dict
    s2 = Settings.from_dict(d)
    assert s2.strategy.dual_ma.fast_period == s.strategy.dual_ma.fast_period
    assert s2.capital.initial_capital == s.capital.initial_capital
    print("[PASS] from_dict() works correctly")
    
    print("[PASS] Serialization verified successfully\n")


def test_singleton():
    """Test singleton pattern."""
    print("=== Testing Singleton Pattern ===")
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2
    print("[PASS] Singleton pattern works correctly")
    
    # Test reload
    s3 = reload_settings()
    assert s3 is not s1  # After reload, should be new instance
    print("[PASS] Reload creates new instance")
    
    print("[PASS] Singleton pattern verified successfully\n")


def test_nested_access():
    """Test nested configuration access."""
    print("=== Testing Nested Configuration Access ===")
    s = Settings()
    
    # Access nested attributes
    assert hasattr(s, 'strategy')
    assert hasattr(s.strategy, 'dual_ma')
    assert hasattr(s.strategy.dual_ma, 'fast_period')
    print("[PASS] Nested access works correctly")
    
    print("[PASS] Nested configuration verified successfully\n")


def test_model_dump():
    """Test model_dump() method."""
    print("=== Testing Model Dump ===")
    s = Settings()
    d = s.model_dump()
    assert isinstance(d, dict)
    assert len(d) > 0
    print("[PASS] model_dump() works correctly\n")


if __name__ == "__main__":
    try:
        test_default_values()
        test_serialization()
        test_singleton()
        test_nested_access()
        test_model_dump()
        
        print("=" * 50)
        print("[SUCCESS] ALL TESTS PASSED")
        print("=" * 50)
        print("\nConfiguration system is working correctly!")
        print("All features verified:")
        print("  - Default values")
        print("  - Serialization")
        print("  - Singleton pattern")
        print("  - Nested configuration")
        print("  - Model serialization")
        sys.exit(0)
        
    except AssertionError as e:
        print(f"\n[FAILED] TEST FAILED")
        print(f"Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[FAILED] UNEXPECTED ERROR")
        print(f"Error: {e}")
        sys.exit(1)