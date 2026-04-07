"""
Tests for stop loss and take profit module.

This module tests:
- Fixed stop loss (5%)
- Trailing stop loss (10%)
- Fixed take profit (10%)
- Edge cases: zero prices, negative values
"""

import pytest
from dataclasses import dataclass
from typing import Optional

# Import the module to test (will fail initially - TDD RED phase)
from src.risk.stop_loss import StopLossManager, StopLossResult


class TestStopLossResult:
    """Tests for StopLossResult dataclass."""
    
    def test_stop_loss_result_creation(self):
        """Test creating a StopLossResult instance."""
        result = StopLossResult(
            should_trigger=True,
            trigger_type='fixed_stop',
            trigger_price=95.0
        )
        assert result.should_trigger is True
        assert result.trigger_type == 'fixed_stop'
        assert result.trigger_price == 95.0
    
    def test_stop_loss_result_no_trigger(self):
        """Test creating a StopLossResult with no trigger."""
        result = StopLossResult(
            should_trigger=False,
            trigger_type='',
            trigger_price=0.0
        )
        assert result.should_trigger is False
        assert result.trigger_type == ''
        assert result.trigger_price == 0.0


class TestStopLossManagerInitialization:
    """Tests for StopLossManager initialization."""
    
    def test_default_initialization(self):
        """Test initializing with default parameters."""
        manager = StopLossManager()
        assert manager.stop_loss_pct == 0.05
        assert manager.take_profit_pct == 0.10
        assert manager.trailing_stop_pct == 0.10
        assert manager.highest_price is None
    
    def test_custom_initialization(self):
        """Test initializing with custom parameters."""
        manager = StopLossManager(
            stop_loss_pct=0.03,
            take_profit_pct=0.15,
            trailing_stop_pct=0.08
        )
        assert manager.stop_loss_pct == 0.03
        assert manager.take_profit_pct == 0.15
        assert manager.trailing_stop_pct == 0.08


class TestFixedStopLoss:
    """Tests for fixed stop loss logic."""
    
    def test_fixed_stop_loss_triggers_correctly(self):
        """Test fixed stop loss triggers at correct price (5% below entry)."""
        manager = StopLossManager(stop_loss_pct=0.05)
        entry_price = 100.0
        
        # Price drops 5% - should trigger
        result = manager.check_stop_loss(entry_price, 95.0)
        assert result.should_trigger is True
        assert result.trigger_type == 'fixed_stop'
        assert result.trigger_price == 95.0
    
    def test_fixed_stop_loss_not_triggered_above_threshold(self):
        """Test fixed stop loss doesn't trigger when price is above threshold."""
        manager = StopLossManager(stop_loss_pct=0.05)
        entry_price = 100.0
        
        # Price drops only 4% - should not trigger
        result = manager.check_stop_loss(entry_price, 96.0)
        assert result.should_trigger is False
    
    def test_fixed_stop_loss_exactly_at_threshold(self):
        """Test fixed stop loss triggers exactly at threshold."""
        manager = StopLossManager(stop_loss_pct=0.05)
        entry_price = 100.0
        
        # Price exactly at 95 - should trigger (>= comparison)
        result = manager.check_stop_loss(entry_price, 95.0)
        assert result.should_trigger is True
    
    def test_fixed_stop_loss_price_increases(self):
        """Test fixed stop loss doesn't trigger when price increases."""
        manager = StopLossManager(stop_loss_pct=0.05)
        entry_price = 100.0
        
        # Price increases - should not trigger
        result = manager.check_stop_loss(entry_price, 110.0)
        assert result.should_trigger is False


class TestTrailingStopLoss:
    """Tests for trailing stop loss logic."""
    
    def test_trailing_stop_tracks_highest_price(self):
        """Test trailing stop tracks highest price seen."""
        manager = StopLossManager(trailing_stop_pct=0.10)
        
        # Update highest price
        manager.update_highest_price(100.0)
        assert manager.highest_price == 100.0
        
        # Update with higher price
        manager.update_highest_price(110.0)
        assert manager.highest_price == 110.0
        
        # Update with lower price - should not change
        manager.update_highest_price(105.0)
        assert manager.highest_price == 110.0
    
    def test_trailing_stop_loss_triggers_correctly(self):
        """Test trailing stop loss triggers 10% below highest price."""
        manager = StopLossManager(trailing_stop_pct=0.10)
        entry_price = 100.0
        
        # Simulate price rise to 120
        manager.update_highest_price(120.0)
        
        # Price drops to 108 (10% below 120) - should trigger
        result = manager.check_stop_loss(entry_price, 108.0)
        assert result.should_trigger is True
        assert result.trigger_type == 'trailing_stop'
        assert result.trigger_price == 108.0
    
    def test_trailing_stop_loss_not_triggered_above_threshold(self):
        """Test trailing stop doesn't trigger when above threshold."""
        manager = StopLossManager(trailing_stop_pct=0.10)
        entry_price = 100.0
        
        # Simulate price rise to 120
        manager.update_highest_price(120.0)
        
        # Price drops to 109 (9% below 120) - should not trigger
        result = manager.check_stop_loss(entry_price, 109.0)
        assert result.should_trigger is False
    
    def test_trailing_stop_loss_not_triggered_without_highest_price(self):
        """Test trailing stop doesn't trigger if highest_price not set."""
        manager = StopLossManager(trailing_stop_pct=0.10)
        entry_price = 100.0
        
        # Highest price not set - should fall back to fixed stop
        result = manager.check_stop_loss(entry_price, 95.0)
        assert result.should_trigger is True
        assert result.trigger_type == 'fixed_stop'


class TestFixedTakeProfit:
    """Tests for fixed take profit logic."""
    
    def test_fixed_take_profit_triggers_correctly(self):
        """Test fixed take profit triggers at correct price (10% above entry)."""
        manager = StopLossManager(take_profit_pct=0.10)
        entry_price = 100.0
        
        # Price rises 10% - should trigger
        result = manager.check_take_profit(entry_price, 110.0)
        assert result.should_trigger is True
        assert result.trigger_type == 'fixed_take_profit'
        assert result.trigger_price == 110.0
    
    def test_fixed_take_profit_not_triggered_below_threshold(self):
        """Test take profit doesn't trigger when price is below threshold."""
        manager = StopLossManager(take_profit_pct=0.10)
        entry_price = 100.0
        
        # Price rises only 9% - should not trigger
        result = manager.check_take_profit(entry_price, 109.0)
        assert result.should_trigger is False
    
    def test_fixed_take_profit_exactly_at_threshold(self):
        """Test take profit triggers exactly at threshold."""
        manager = StopLossManager(take_profit_pct=0.10)
        entry_price = 100.0
        
        # Price exactly at 110 - should trigger
        result = manager.check_take_profit(entry_price, 110.0)
        assert result.should_trigger is True
    
    def test_fixed_take_profit_price_decreases(self):
        """Test take profit doesn't trigger when price decreases."""
        manager = StopLossManager(take_profit_pct=0.10)
        entry_price = 100.0
        
        # Price decreases - should not trigger
        result = manager.check_take_profit(entry_price, 90.0)
        assert result.should_trigger is False


class TestEdgeCases:
    """Tests for edge cases and error handling."""
    
    def test_zero_entry_price_raises_error(self):
        """Test that zero entry price raises an error."""
        manager = StopLossManager()
        
        with pytest.raises(ValueError, match="Entry price must be positive"):
            manager.check_stop_loss(0.0, 100.0)
    
    def test_negative_entry_price_raises_error(self):
        """Test that negative entry price raises an error."""
        manager = StopLossManager()
        
        with pytest.raises(ValueError, match="Entry price must be positive"):
            manager.check_stop_loss(-100.0, 100.0)
    
    def test_zero_current_price_raises_error(self):
        """Test that zero current price raises an error."""
        manager = StopLossManager()
        
        with pytest.raises(ValueError, match="Current price must be positive"):
            manager.check_stop_loss(100.0, 0.0)
    
    def test_negative_current_price_raises_error(self):
        """Test that negative current price raises an error."""
        manager = StopLossManager()
        
        with pytest.raises(ValueError, match="Current price must be positive"):
            manager.check_stop_loss(100.0, -100.0)
    
    def test_zero_take_profit_entry_price_raises_error(self):
        """Test zero entry price raises error for take profit."""
        manager = StopLossManager()
        
        with pytest.raises(ValueError, match="Entry price must be positive"):
            manager.check_take_profit(0.0, 100.0)
    
    def test_negative_take_profit_entry_price_raises_error(self):
        """Test negative entry price raises error for take profit."""
        manager = StopLossManager()
        
        with pytest.raises(ValueError, match="Entry price must be positive"):
            manager.check_take_profit(-100.0, 100.0)


class TestCombinedScenarios:
    """Tests for combined stop loss and take profit scenarios."""
    
    def test_stop_loss_takes_precedence_over_take_profit(self):
        """Test that stop loss is checked before take profit."""
        manager = StopLossManager(stop_loss_pct=0.05, take_profit_pct=0.10)
        entry_price = 100.0
        
        # Price drops 20% - stop loss should trigger first
        result = manager.check_stop_loss(entry_price, 80.0)
        assert result.should_trigger is True
        assert result.trigger_type == 'fixed_stop'
    
    def test_trailing_stop_updates_during_profit(self):
        """Test trailing stop updates as price rises."""
        manager = StopLossManager(trailing_stop_pct=0.10)
        entry_price = 100.0
        
        # Price rises to 150
        manager.update_highest_price(150.0)
        
        # Now trailing stop is at 135 (10% below 150)
        # Price drops to 140 - should not trigger
        result = manager.check_stop_loss(entry_price, 140.0)
        assert result.should_trigger is False
        
        # Price drops to 135 - should trigger
        result = manager.check_stop_loss(entry_price, 135.0)
        assert result.should_trigger is True
        assert result.trigger_type == 'trailing_stop'
    
    def test_multiple_updates_to_highest_price(self):
        """Test updating highest price multiple times."""
        manager = StopLossManager(trailing_stop_pct=0.10)
        
        prices = [100.0, 105.0, 102.0, 110.0, 108.0, 115.0]
        expected_highest = [100.0, 105.0, 105.0, 110.0, 110.0, 115.0]
        
        for price, expected in zip(prices, expected_highest):
            manager.update_highest_price(price)
            assert manager.highest_price == expected


class TestStopLossManagerReset:
    """Tests for resetting the stop loss manager state."""
    
    def test_reset_clears_highest_price(self):
        """Test that reset clears the highest price."""
        manager = StopLossManager()
        
        # Set highest price
        manager.update_highest_price(150.0)
        assert manager.highest_price == 150.0
        
        # Reset
        manager.reset()
        assert manager.highest_price is None
