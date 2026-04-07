"""
Tests for trading execution module - slippage and fees calculation.

This module tests the execution simulation functionality:
- Slippage calculation (0.1% price impact)
- Commission calculation (0.03%)
- Stamp duty calculation (0.1% on sell only)
- Total fees calculation
- Full execution simulation
"""

import pytest
from decimal import Decimal, ROUND_HALF_UP


# =============================================================================
# Test calculate_slippage function
# =============================================================================

class TestCalculateSlippage:
    """Test slippage calculation with 0.1% default rate."""
    
    def test_calculate_slippage_exists(self):
        """Test that calculate_slippage function exists."""
        from src.trading.execution import calculate_slippage
        assert callable(calculate_slippage)
    
    def test_calculate_slippage_buy(self):
        """Test slippage for buy: price increases by 0.1%."""
        from src.trading.execution import calculate_slippage
        
        price = 10.0
        actual_price = calculate_slippage(price, slippage_pct=0.001, is_buy=True)
        
        # Buy: price * (1 + 0.001) = 10.0 * 1.001 = 10.01
        expected = 10.0 * 1.001
        assert actual_price == pytest.approx(expected, rel=1e-9)
    
    def test_calculate_slippage_sell(self):
        """Test slippage for sell: price decreases by 0.1%."""
        from src.trading.execution import calculate_slippage
        
        price = 10.0
        actual_price = calculate_slippage(price, slippage_pct=0.001, is_buy=False)
        
        # Sell: price * (1 - 0.001) = 10.0 * 0.999 = 9.99
        expected = 10.0 * 0.999
        assert actual_price == pytest.approx(expected, rel=1e-9)
    
    def test_calculate_slippage_default_rate(self):
        """Test slippage uses default 0.1% when not specified."""
        from src.trading.execution import calculate_slippage
        
        price = 100.0
        actual_price_buy = calculate_slippage(price, is_buy=True)
        actual_price_sell = calculate_slippage(price, is_buy=False)
        
        # Default 0.1% slippage
        assert actual_price_buy == pytest.approx(100.0 * 1.001, rel=1e-9)
        assert actual_price_sell == pytest.approx(100.0 * 0.999, rel=1e-9)
    
    def test_calculate_slippage_zero(self):
        """Test slippage with zero price."""
        from src.trading.execution import calculate_slippage
        
        price = 0.0
        actual_price = calculate_slippage(price, slippage_pct=0.001, is_buy=True)
        
        assert actual_price == 0.0
    
    def test_calculate_slippage_custom_rate(self):
        """Test slippage with custom rate."""
        from src.trading.execution import calculate_slippage
        
        price = 50.0
        actual_price = calculate_slippage(price, slippage_pct=0.002, is_buy=True)
        
        # 0.2% slippage
        expected = 50.0 * 1.002
        assert actual_price == pytest.approx(expected, rel=1e-9)


# =============================================================================
# Test calculate_commission function
# =============================================================================

class TestCalculateCommission:
    """Test commission calculation with 0.03% default rate."""
    
    def test_calculate_commission_exists(self):
        """Test that calculate_commission function exists."""
        from src.trading.execution import calculate_commission
        assert callable(calculate_commission)
    
    def test_calculate_commission_default_rate(self):
        """Test commission with default 0.03% rate."""
        from src.trading.execution import calculate_commission
        
        value = 1000.0
        commission = calculate_commission(value)
        
        # 1000 * 0.0003 = 0.30
        expected = 1000.0 * 0.0003
        assert commission == pytest.approx(expected, rel=1e-9)
    
    def test_calculate_commission_custom_rate(self):
        """Test commission with custom rate."""
        from src.trading.execution import calculate_commission
        
        value = 10000.0
        commission = calculate_commission(value, rate=0.0002)
        
        # 10000 * 0.0002 = 2.0
        expected = 10000.0 * 0.0002
        assert commission == pytest.approx(expected, rel=1e-9)
    
    def test_calculate_commission_zero(self):
        """Test commission with zero value."""
        from src.trading.execution import calculate_commission
        
        value = 0.0
        commission = calculate_commission(value)
        
        assert commission == 0.0


# =============================================================================
# Test calculate_stamp_duty function
# =============================================================================

class TestCalculateStampDuty:
    """Test stamp duty calculation with 0.1% rate on sell only."""
    
    def test_calculate_stamp_duty_exists(self):
        """Test that calculate_stamp_duty function exists."""
        from src.trading.execution import calculate_stamp_duty
        assert callable(calculate_stamp_duty)
    
    def test_calculate_stamp_duty_on_sell(self):
        """Test stamp duty is charged on sell."""
        from src.trading.execution import calculate_stamp_duty
        
        value = 1000.0
        stamp_duty = calculate_stamp_duty(value, is_sell=True)
        
        # 1000 * 0.001 = 1.0
        expected = 1000.0 * 0.001
        assert stamp_duty == pytest.approx(expected, rel=1e-9)
    
    def test_calculate_stamp_duty_on_buy(self):
        """Test stamp duty is NOT charged on buy (China A-share rule)."""
        from src.trading.execution import calculate_stamp_duty
        
        value = 1000.0
        stamp_duty = calculate_stamp_duty(value, is_sell=False)
        
        assert stamp_duty == 0.0
    
    def test_calculate_stamp_duty_default_is_buy(self):
        """Test stamp duty defaults to 0 when is_sell not specified."""
        from src.trading.execution import calculate_stamp_duty
        
        value = 1000.0
        stamp_duty = calculate_stamp_duty(value)
        
        # Default is buy (is_sell=False), so no stamp duty
        assert stamp_duty == 0.0
    
    def test_calculate_stamp_duty_zero(self):
        """Test stamp duty with zero value."""
        from src.trading.execution import calculate_stamp_duty
        
        value = 0.0
        stamp_duty = calculate_stamp_duty(value, is_sell=True)
        
        assert stamp_duty == 0.0
    
    def test_calculate_stamp_duty_custom_rate(self):
        """Test stamp duty with custom rate."""
        from src.trading.execution import calculate_stamp_duty
        
        value = 5000.0
        stamp_duty = calculate_stamp_duty(value, is_sell=True, rate=0.002)
        
        # 5000 * 0.002 = 10.0
        expected = 5000.0 * 0.002
        assert stamp_duty == pytest.approx(expected, rel=1e-9)


# =============================================================================
# Test calculate_total_fees function
# =============================================================================

class TestCalculateTotalFees:
    """Test total fees calculation (commission + stamp duty)."""
    
    def test_calculate_total_fees_exists(self):
        """Test that calculate_total_fees function exists."""
        from src.trading.execution import calculate_total_fees
        assert callable(calculate_total_fees)
    
    def test_calculate_total_fees_buy(self):
        """Test total fees for buy: commission only."""
        from src.trading.execution import calculate_total_fees
        
        value = 1000.0
        fees = calculate_total_fees(value, is_sell=False)
        
        # Commission: 1000 * 0.0003 = 0.30
        # Stamp duty: 0 (buy)
        # Total: 0.30
        expected = 1000.0 * 0.0003
        assert fees == pytest.approx(expected, rel=1e-9)
    
    def test_calculate_total_fees_sell(self):
        """Test total fees for sell: commission + stamp duty."""
        from src.trading.execution import calculate_total_fees
        
        value = 1000.0
        fees = calculate_total_fees(value, is_sell=True)
        
        # Commission: 1000 * 0.0003 = 0.30
        # Stamp duty: 1000 * 0.001 = 1.0
        # Total: 1.30
        expected = (1000.0 * 0.0003) + (1000.0 * 0.001)
        assert fees == pytest.approx(expected, rel=1e-9)
    
    def test_calculate_total_fees_default_is_buy(self):
        """Test total fees defaults to buy when is_sell not specified."""
        from src.trading.execution import calculate_total_fees
        
        value = 2000.0
        fees = calculate_total_fees(value)
        
        # Default is buy
        expected = 2000.0 * 0.0003
        assert fees == pytest.approx(expected, rel=1e-9)
    
    def test_calculate_total_fees_zero(self):
        """Test total fees with zero value."""
        from src.trading.execution import calculate_total_fees
        
        value = 0.0
        fees = calculate_total_fees(value, is_sell=True)
        
        assert fees == 0.0


# =============================================================================
# Test simulate_execution function
# =============================================================================

class TestSimulateExecution:
    """Test full execution simulation with slippage and fees."""
    
    def test_simulate_execution_exists(self):
        """Test that simulate_execution function exists."""
        from src.trading.execution import simulate_execution
        assert callable(simulate_execution)
    
    def test_simulate_execution_buy(self):
        """Test full execution simulation for buy."""
        from src.trading.execution import simulate_execution
        
        price = 10.0
        shares = 100
        result = simulate_execution(price, shares, is_buy=True)
        
        # Slippage: 10.0 * 1.001 = 10.01
        # Value: 100 * 10.01 = 1001.0
        # Commission: 1001.0 * 0.0003 = 0.3003
        # Stamp duty: 0 (buy)
        # Total cost: 1001.0 + 0.3003 = 1001.3003
        
        assert 'actual_price' in result
        assert 'total_value' in result
        assert 'commission' in result
        assert 'stamp_duty' in result
        assert 'total_fees' in result
        assert 'total_cost' in result
        assert 'net_proceeds' in result
        
        assert result['actual_price'] == pytest.approx(10.01, rel=1e-9)
        assert result['total_value'] == pytest.approx(1001.0, rel=1e-9)
        assert result['commission'] == pytest.approx(0.3003, rel=1e-9)
        assert result['stamp_duty'] == 0.0
        assert result['total_fees'] == pytest.approx(0.3003, rel=1e-9)
        assert result['total_cost'] == pytest.approx(1001.3003, rel=1e-9)
        # For buy, net_proceeds is negative (money spent)
        assert result['net_proceeds'] == pytest.approx(-1001.3003, rel=1e-9)
    
    def test_simulate_execution_sell(self):
        """Test full execution simulation for sell."""
        from src.trading.execution import simulate_execution
        
        price = 12.0
        shares = 100
        result = simulate_execution(price, shares, is_buy=False)
        
        # Slippage: 12.0 * 0.999 = 11.988
        # Value: 100 * 11.988 = 1198.8
        # Commission: 1198.8 * 0.0003 = 0.35964
        # Stamp duty: 1198.8 * 0.001 = 1.1988
        # Total fees: 0.35964 + 1.1988 = 1.55844
        # Net proceeds: 1198.8 - 1.55844 = 1197.24156
        
        assert result['actual_price'] == pytest.approx(11.988, rel=1e-9)
        assert result['total_value'] == pytest.approx(1198.8, rel=1e-9)
        assert result['commission'] == pytest.approx(0.35964, rel=1e-9)
        assert result['stamp_duty'] == pytest.approx(1.1988, rel=1e-9)
        assert result['total_fees'] == pytest.approx(1.55844, rel=1e-9)
        assert result['total_cost'] == pytest.approx(1.55844, rel=1e-9)
        # For sell, net_proceeds is positive (money received)
        assert result['net_proceeds'] == pytest.approx(1197.24156, rel=1e-9)
    
    def test_simulate_execution_default_slippage(self):
        """Test execution uses default 0.1% slippage."""
        from src.trading.execution import simulate_execution
        
        price = 50.0
        shares = 200
        result = simulate_execution(price, shares, is_buy=True)
        
        # Default 0.1% slippage
        expected_price = 50.0 * 1.001
        assert result['actual_price'] == pytest.approx(expected_price, rel=1e-9)
    
    def test_simulate_execution_custom_slippage(self):
        """Test execution with custom slippage rate."""
        from src.trading.execution import simulate_execution
        
        price = 100.0
        shares = 50
        result = simulate_execution(price, shares, is_buy=False, slippage_pct=0.002)
        
        # 0.2% slippage for sell
        expected_price = 100.0 * 0.998
        assert result['actual_price'] == pytest.approx(expected_price, rel=1e-9)
    
    def test_simulate_execution_zero_shares(self):
        """Test execution with zero shares."""
        from src.trading.execution import simulate_execution
        
        price = 10.0
        shares = 0
        result = simulate_execution(price, shares, is_buy=True)
        
        assert result['actual_price'] == pytest.approx(10.01, rel=1e-9)
        assert result['total_value'] == 0.0
        assert result['commission'] == 0.0
        assert result['stamp_duty'] == 0.0
        assert result['total_fees'] == 0.0
        assert result['total_cost'] == 0.0
        assert result['net_proceeds'] == 0.0
    
    def test_simulate_execution_zero_price(self):
        """Test execution with zero price."""
        from src.trading.execution import simulate_execution
        
        price = 0.0
        shares = 100
        result = simulate_execution(price, shares, is_buy=True)
        
        assert result['actual_price'] == 0.0
        assert result['total_value'] == 0.0
        assert result['commission'] == 0.0
        assert result['stamp_duty'] == 0.0
        assert result['total_fees'] == 0.0
        assert result['total_cost'] == 0.0
        assert result['net_proceeds'] == 0.0
