"""
Tests for position sizing module (仓位管理模块测试).

Tests cover:
- Equal weight position calculation (等权重仓位计算)
- Volatility-adjusted position sizing (波动率调整仓位)
- A-share round lot constraints (100股整数倍约束)
- Edge cases and error handling (边界情况和错误处理)
"""

import pytest
import math

from src.risk.position_sizing import (
    calculate_equal_weight_position,
    calculate_volatility_adjusted_position,
    apply_round_lot_constraint,
    calculate_max_position,
    validate_position_size,
    calculate_position_value,
    ROUND_LOT_SIZE,
    MIN_SHARES,
)
from src.utils.exceptions import TradingError


class TestApplyRoundLotConstraint:
    """Test 100-share round lot constraint (100股整数倍约束)."""

    def test_rounds_down_to_nearest_100(self):
        """
        Test that shares are rounded down to nearest 100.

        测试股数向下取整到100的整数倍。
        """
        assert apply_round_lot_constraint(450) == 400
        assert apply_round_lot_constraint(999) == 900
        assert apply_round_lot_constraint(1050) == 1000
        assert apply_round_lot_constraint(2500) == 2500

    def test_returns_0_for_less_than_100(self):
        """
        Test that values < 100 return 0 (cannot trade less than 1 lot).

        测试少于100股返回0（A股最小交易单位为1手=100股）。
        """
        assert apply_round_lot_constraint(0) == 0
        assert apply_round_lot_constraint(50) == 0
        assert apply_round_lot_constraint(99) == 0

    def test_exact_100_multiples_unchanged(self):
        """
        Test that exact multiples of 100 are unchanged.

        测试100的整数倍保持不变。
        """
        assert apply_round_lot_constraint(100) == 100
        assert apply_round_lot_constraint(500) == 500
        assert apply_round_lot_constraint(1000) == 1000
        assert apply_round_lot_constraint(10000) == 10000


class TestCalculateEqualWeightPosition:
    """Test equal weight position calculation (等权重仓位计算)."""

    def test_basic_calculation(self):
        """
        Test basic equal weight calculation.

        测试基本的等权重仓位计算。
        """
        # capital=100000, price=50, num_positions=5
        # allocation = 100000/5 = 20000 per position
        # shares = 20000/50 = 400
        result = calculate_equal_weight_position(100000, 50.0, 5)
        assert result == 400

    def test_with_round_lot_constraint(self):
        """
        Test equal weight with 100-share constraint applied.

        测试应用100股约束的等权重仓位计算。
        """
        # capital=100000, price=48, num_positions=5
        # allocation = 100000/5 = 20000 per position
        # shares = 20000/48 = 416.67 -> rounded to 400
        result = calculate_equal_weight_position(100000, 48.0, 5)
        assert result == 400  # Rounded down to nearest 100

    def test_without_constraint(self):
        """
        Test equal weight without 100-share constraint.

        测试不应用100股约束的等权重仓位计算。
        """
        result = calculate_equal_weight_position(100000, 48.0, 5, apply_constraint=False)
        assert result == 416  # Truncated to int, not rounded

    def test_returns_0_when_capital_insufficient(self):
        """
        Test returns 0 when capital <= 0.

        测试资金不足时返回0。
        """
        assert calculate_equal_weight_position(0, 50.0, 5) == 0
        assert calculate_equal_weight_position(-1000, 50.0, 5) == 0

    def test_returns_0_when_num_positions_invalid(self):
        """
        Test returns 0 when num_positions <= 0.

        测试持仓数量无效时返回0。
        """
        assert calculate_equal_weight_position(100000, 50.0, 0) == 0
        assert calculate_equal_weight_position(100000, 50.0, -5) == 0

    def test_raises_error_when_price_invalid(self):
        """
        Test raises TradingError when price <= 0.

        测试股价无效时抛出TradingError。
        """
        with pytest.raises(TradingError) as exc_info:
            calculate_equal_weight_position(100000, 0, 5)
        assert "Price must be greater than zero" in str(exc_info.value)

        with pytest.raises(TradingError) as exc_info:
            calculate_equal_weight_position(100000, -10, 5)
        assert "Price must be greater than zero" in str(exc_info.value)

    def test_large_numbers(self):
        """
        Test with large capital and prices.

        测试大资金和大股价的情况。
        """
        result = calculate_equal_weight_position(10000000, 1000.0, 10)
        # allocation = 1000000, shares = 1000
        assert result == 1000

    def test_small_allocation(self):
        """
        Test when allocation results in < 100 shares.

        测试单只股票分配资金较少导致不足100股的情况。
        """
        # capital=10000, price=500, num_positions=5
        # allocation = 2000, shares = 4 -> rounded to 0
        result = calculate_equal_weight_position(10000, 500.0, 5)
        assert result == 0


class TestCalculateVolatilityAdjustedPosition:
    """Test volatility-adjusted position sizing (波动率调整仓位)."""

    def test_high_volatility_reduces_position(self):
        """
        Test that higher volatility reduces position size.

        测试高波动率减少仓位。
        """
        capital = 100000
        price = 50.0
        target_vol = 0.02  # 2% daily

        # Low volatility (1%) -> larger position
        low_vol_position = calculate_volatility_adjusted_position(
            capital, price, volatility=0.01, target_volatility=target_vol
        )

        # High volatility (4%) -> smaller position
        high_vol_position = calculate_volatility_adjusted_position(
            capital, price, volatility=0.04, target_volatility=target_vol
        )

        # High vol should have smaller position
        assert high_vol_position < low_vol_position

    def test_volatility_calculation(self):
        """
        Test volatility-adjusted position calculation formula.

        测试波动率调整仓位的计算公式。
        """
        # capital=100000, price=50, volatility=0.04, target_vol=0.02
        # base_shares = 100000/50 = 2000
        # volatility_factor = 0.02/0.04 = 0.5
        # adjusted_shares = 2000 * 0.5 = 1000
        result = calculate_volatility_adjusted_position(
            100000, 50.0, volatility=0.04, target_volatility=0.02
        )
        assert result == 1000

    def test_equal_volatility_no_adjustment(self):
        """
        Test when volatility equals target (no adjustment).

        测试实际波动率等于目标波动率时（无调整）。
        """
        # volatility = target_volatility
        # factor = 1.0, no change
        result = calculate_volatility_adjusted_position(
            100000, 50.0, volatility=0.02, target_volatility=0.02
        )
        assert result == 2000  # 100000/50 = 2000

    def test_low_volatility_increases_position(self):
        """
        Test that lower volatility increases position size.

        测试低波动率增加仓位。
        """
        # Low volatility means larger position
        result = calculate_volatility_adjusted_position(
            100000, 50.0, volatility=0.01, target_volatility=0.02
        )
        # factor = 0.02/0.01 = 2.0
        # shares = 2000 * 2 = 4000
        assert result == 4000

    def test_returns_0_when_capital_insufficient(self):
        """
        Test returns 0 when capital <= 0.

        测试资金不足时返回0。
        """
        assert calculate_volatility_adjusted_position(0, 50.0, 0.02) == 0
        assert calculate_volatility_adjusted_position(-1000, 50.0, 0.02) == 0

    def test_returns_0_when_target_volatility_invalid(self):
        """
        Test returns 0 when target_volatility <= 0.

        测试目标波动率无效时返回0。
        """
        assert calculate_volatility_adjusted_position(100000, 50.0, 0.02, target_volatility=0) == 0
        assert calculate_volatility_adjusted_position(100000, 50.0, 0.02, target_volatility=-0.01) == 0

    def test_raises_error_when_price_invalid(self):
        """
        Test raises TradingError when price <= 0.

        测试股价无效时抛出TradingError。
        """
        with pytest.raises(TradingError) as exc_info:
            calculate_volatility_adjusted_position(100000, 0, 0.02)
        assert "Price must be greater than zero" in str(exc_info.value)

    def test_raises_error_when_volatility_invalid(self):
        """
        Test raises TradingError when volatility <= 0.

        测试波动率无效时抛出TradingError。
        """
        with pytest.raises(TradingError) as exc_info:
            calculate_volatility_adjusted_position(100000, 50.0, 0)
        assert "Volatility must be greater than zero" in str(exc_info.value)

        with pytest.raises(TradingError) as exc_info:
            calculate_volatility_adjusted_position(100000, 50.0, -0.01)
        assert "Volatility must be greater than zero" in str(exc_info.value)

    def test_with_round_lot_constraint(self):
        """
        Test volatility-adjusted position with 100-share constraint.

        测试应用100股约束的波动率调整仓位。
        """
        # This should result in non-round-lot number
        result = calculate_volatility_adjusted_position(
            100000, 47.0, volatility=0.03, target_volatility=0.02
        )
        # base_shares = 2127.66, factor = 0.667, adjusted = 1418.44 -> rounded to 1400
        assert result % 100 == 0  # Should be multiple of 100


class TestCalculateMaxPosition:
    """Test maximum position calculation with risk config (最大仓位计算)."""

    def test_basic_max_position(self):
        """
        Test basic max position calculation.

        测试基本的最大仓位计算。
        """
        # With max_positions=5, capital=100000, price=50
        # Same as equal weight with 5 positions
        result = calculate_max_position(100000, 50.0, max_positions=5)
        assert result == 400  # 100000/5/50 = 400

    def test_uses_config_when_max_positions_none(self):
        """
        Test that function uses RiskConfig when max_positions is None.

        测试当max_positions为None时使用RiskConfig配置。
        """
        # Default config has max_positions=3
        result = calculate_max_position(100000, 50.0, max_positions=None)
        # Should allocate based on 3 positions
        expected = calculate_equal_weight_position(100000, 50.0, 3)
        assert result == expected

    def test_returns_0_when_max_positions_invalid(self):
        """
        Test returns 0 when max_positions <= 0.

        测试最大持仓数量无效时返回0。
        """
        assert calculate_max_position(100000, 50.0, max_positions=0) == 0
        assert calculate_max_position(100000, 50.0, max_positions=-5) == 0

    def test_raises_error_when_price_invalid(self):
        """
        Test raises TradingError when price <= 0.

        测试股价无效时抛出TradingError。
        """
        with pytest.raises(TradingError) as exc_info:
            calculate_max_position(100000, 0, max_positions=5)
        assert "Price must be greater than zero" in str(exc_info.value)


class TestValidatePositionSize:
    """Test position size validation (仓位大小验证)."""

    def test_valid_position_returns_true(self):
        """
        Test that valid position passes validation.

        测试有效仓位通过验证。
        """
        # 100 shares at 50.0 = 5000 cost <= 10000 capital
        assert validate_position_size(100, 50.0, 10000.0) is True

    def test_insufficient_capital_returns_false(self):
        """
        Test that insufficient capital fails validation.

        测试资金不足时验证失败。
        """
        # 1000 shares at 50.0 = 50000 cost > 10000 capital
        assert validate_position_size(1000, 50.0, 10000.0) is False

    def test_not_multiple_of_100_returns_false(self):
        """
        Test that non-100-multiple shares fail validation.

        测试非100整数倍股数验证失败。
        """
        assert validate_position_size(150, 50.0, 10000.0) is False
        assert validate_position_size(99, 50.0, 10000.0) is False
        assert validate_position_size(1, 50.0, 10000.0) is False

    def test_less_than_min_shares_returns_false(self):
        """
        Test that less than 100 shares fails validation.

        测试少于100股验证失败。
        """
        assert validate_position_size(0, 50.0, 10000.0) is False
        assert validate_position_size(50, 50.0, 10000.0) is False

    def test_exact_boundary_valid(self):
        """
        Test that exact 100 shares with exact capital is valid.

        测试100股刚好匹配资金的情况。
        """
        # 100 shares at 50.0 = 5000 cost = 5000 capital
        assert validate_position_size(100, 50.0, 5000.0) is True


class TestCalculatePositionValue:
    """Test position value calculation (仓位价值计算)."""

    def test_basic_value_calculation(self):
        """
        Test basic position value calculation.

        测试基本的仓位价值计算。
        """
        assert calculate_position_value(100, 50.0) == 5000.0
        assert calculate_position_value(500, 100.0) == 50000.0
        assert calculate_position_value(1000, 10.0) == 10000.0

    def test_zero_shares(self):
        """
        Test position value with zero shares.

        测试0股仓位的价值。
        """
        assert calculate_position_value(0, 50.0) == 0.0

    def test_raises_error_when_price_negative(self):
        """
        Test raises TradingError when price is negative.

        测试负股价时抛出TradingError。
        """
        with pytest.raises(TradingError) as exc_info:
            calculate_position_value(100, -50.0)
        assert "Price cannot be negative" in str(exc_info.value)


class TestIntegrationScenarios:
    """Integration tests for realistic scenarios (集成测试场景)."""

    def test_full_position_sizing_workflow(self):
        """
        Test complete position sizing workflow.

        测试完整的仓位管理工作流。
        """
        capital = 500000  # 50万资金
        price = 25.0      # 股价25元
        volatility = 0.03 # 3%日波动率

        # Step 1: Calculate equal weight position
        equal_shares = calculate_equal_weight_position(capital, price, num_positions=5)
        assert equal_shares > 0

        # Step 2: Calculate volatility-adjusted position
        vol_shares = calculate_volatility_adjusted_position(
            capital, price, volatility, target_volatility=0.02
        )
        assert vol_shares > 0

        # Step 3: Validate the position
        is_valid = validate_position_size(vol_shares, price, capital)
        assert is_valid is True

        # Step 4: Calculate position value
        value = calculate_position_value(vol_shares, price)
        assert value <= capital

    def test_insufficient_capital_scenario(self):
        """
        Test scenario with insufficient capital for even 1 lot.

        测试资金不足以购买1手的场景。
        """
        capital = 4000    # Only 4000元
        price = 50.0      # 股价50元

        # Even with 1 position, cannot afford 100 shares (need 5000)
        shares = calculate_equal_weight_position(capital, price, num_positions=1)
        assert shares == 0  # Cannot afford even 1 lot

    def test_multiple_positions_with_constraint(self):
        """
        Test allocating multiple positions with 100-share constraint.

        测试多个持仓且应用100股约束的场景。
        """
        capital = 100000
        prices = [50.0, 100.0, 25.0, 75.0, 30.0]
        num_positions = len(prices)

        positions = []
        for price in prices:
            shares = calculate_equal_weight_position(capital, price, num_positions)
            positions.append((price, shares))

        # Verify all positions are multiples of 100
        for price, shares in positions:
            assert shares % 100 == 0, f"Position at {price} should be multiple of 100"

        # Verify total cost is within capital
        total_cost = sum(shares * price for price, shares in positions)
        assert total_cost <= capital
