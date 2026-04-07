"""
Tests for circuit breaker and drawdown monitoring system.

Tests cover:
- Drawdown calculation accuracy
- Circuit breaker status transitions
- Threshold triggers (5% warning, 10% reduce, 15% halt)
- Edge cases: zero peak, negative values
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from risk.circuit_breaker import (
    CircuitBreakerStatus,
    DrawdownInfo,
    DrawdownMonitor,
    CircuitBreaker,
    calculate_drawdown,
    check_circuit_breaker,
)


# =============================================================================
# Test calculate_drawdown function
# =============================================================================

class TestCalculateDrawdown:
    """Test drawdown calculation logic."""

    def test_normal_drawdown(self):
        """Test normal drawdown calculation."""
        peak = 1000
        current = 900
        drawdown = calculate_drawdown(peak, current)
        assert drawdown == 0.1  # 10%

    def test_zero_drawdown(self):
        """Test when current equals peak (no drawdown)."""
        peak = 1000
        current = 1000
        drawdown = calculate_drawdown(peak, current)
        assert drawdown == 0.0

    def test_gain_no_drawdown(self):
        """Test when current exceeds peak (should return 0, no negative drawdown)."""
        peak = 1000
        current = 1200
        drawdown = calculate_drawdown(peak, current)
        assert drawdown == 0.0

    def test_zero_peak_edge_case(self):
        """Test when peak is zero (edge case)."""
        peak = 0
        current = 100
        drawdown = calculate_drawdown(peak, current)
        assert drawdown == 0.0

    def test_negative_values_edge_case(self):
        """Test with negative values (edge case)."""
        peak = -100
        current = -150
        drawdown = calculate_drawdown(peak, current)
        assert drawdown == 0.0


# =============================================================================
# Test check_circuit_breaker function
# =============================================================================

class TestCheckCircuitBreaker:
    """Test circuit breaker status determination."""

    def test_normal_status_no_drawdown(self):
        """Test NORMAL status with minimal drawdown."""
        status = check_circuit_breaker(0.03)  # 3%
        assert status == CircuitBreakerStatus.NORMAL

    def test_warning_status_5pct(self):
        """Test WARNING status at exactly 5%."""
        status = check_circuit_breaker(0.05)  # 5%
        assert status == CircuitBreakerStatus.WARNING

    def test_warning_status_between_5_and_10(self):
        """Test WARNING status between 5% and 10%."""
        status = check_circuit_breaker(0.07)  # 7%
        assert status == CircuitBreakerStatus.WARNING

    def test_reduce_status_10pct(self):
        """Test REDUCE status at exactly 10%."""
        status = check_circuit_breaker(0.10)  # 10%
        assert status == CircuitBreakerStatus.REDUCE

    def test_reduce_status_between_10_and_15(self):
        """Test REDUCE status between 10% and 15%."""
        status = check_circuit_breaker(0.12)  # 12%
        assert status == CircuitBreakerStatus.REDUCE

    def test_halt_status_15pct(self):
        """Test HALT status at exactly 15%."""
        status = check_circuit_breaker(0.15)  # 15%
        assert status == CircuitBreakerStatus.HALT

    def test_halt_status_above_15pct(self):
        """Test HALT status above 15%."""
        status = check_circuit_breaker(0.20)  # 20%
        assert status == CircuitBreakerStatus.HALT

    def test_just_below_warning_threshold(self):
        """Test just below warning threshold."""
        status = check_circuit_breaker(0.049)  # 4.9%
        assert status == CircuitBreakerStatus.NORMAL

    def test_just_below_reduce_threshold(self):
        """Test just below reduce threshold."""
        status = check_circuit_breaker(0.099)  # 9.9%
        assert status == CircuitBreakerStatus.WARNING

    def test_just_below_halt_threshold(self):
        """Test just below halt threshold."""
        status = check_circuit_breaker(0.149)  # 14.9%
        assert status == CircuitBreakerStatus.REDUCE


# =============================================================================
# Test DrawdownMonitor class
# =============================================================================

class TestDrawdownMonitor:
    """Test drawdown monitoring functionality."""

    def test_initial_state_no_peak(self):
        """Test initial state with no peak set."""
        monitor = DrawdownMonitor()
        info = monitor.update(1000)
        
        assert info.current_value == 1000
        assert info.peak_value == 1000
        assert info.drawdown_pct == 0.0
        assert info.status == CircuitBreakerStatus.NORMAL

    def test_peak_updates_correctly(self):
        """Test that peak updates when value increases."""
        monitor = DrawdownMonitor()
        
        # Initial value sets peak
        info1 = monitor.update(1000)
        assert info1.peak_value == 1000
        
        # Higher value updates peak
        info2 = monitor.update(1500)
        assert info2.peak_value == 1500
        
        # Lower value maintains peak
        info3 = monitor.update(1200)
        assert info3.peak_value == 1500
        assert info3.drawdown_pct == 0.2  # 20% drawdown from 1500

    def test_drawdown_calculation_accuracy(self):
        """Test precise drawdown percentage calculation."""
        monitor = DrawdownMonitor()
        
        # Set peak at 1000
        monitor.update(1000)
        
        # Check various drawdown levels
        info = monitor.update(950)  # 5% down
        assert info.drawdown_pct == pytest.approx(0.05)
        
        info = monitor.update(900)  # 10% down
        assert info.drawdown_pct == pytest.approx(0.10)
        
        info = monitor.update(850)  # 15% down
        assert info.drawdown_pct == pytest.approx(0.15)

    def test_status_transition_normal_to_warning(self):
        """Test status transition from NORMAL to WARNING."""
        monitor = DrawdownMonitor(warning_threshold=0.05)
        
        monitor.update(1000)  # Set peak
        info = monitor.update(960)  # 4% drawdown
        assert info.status == CircuitBreakerStatus.NORMAL
        
        info = monitor.update(950)  # 5% drawdown
        assert info.status == CircuitBreakerStatus.WARNING

    def test_status_transition_warning_to_reduce(self):
        """Test status transition from WARNING to REDUCE."""
        monitor = DrawdownMonitor(warning_threshold=0.05, reduce_threshold=0.10)
        
        monitor.update(1000)  # Set peak
        monitor.update(960)  # 4% - NORMAL
        
        info = monitor.update(900)  # 10% drawdown
        assert info.status == CircuitBreakerStatus.REDUCE

    def test_status_transition_reduce_to_halt(self):
        """Test status transition from REDUCE to HALT."""
        monitor = DrawdownMonitor(
            warning_threshold=0.05,
            reduce_threshold=0.10,
            halt_threshold=0.15
        )
        
        monitor.update(1000)  # Set peak
        
        info = monitor.update(850)  # 15% drawdown
        assert info.status == CircuitBreakerStatus.HALT

    def test_custom_thresholds(self):
        """Test with custom threshold values."""
        monitor = DrawdownMonitor(
            warning_threshold=0.03,  # 3%
            reduce_threshold=0.08,   # 8%
            halt_threshold=0.12      # 12%
        )
        
        monitor.update(1000)
        
        # Test custom warning threshold
        info = monitor.update(970)  # 3% drawdown
        assert info.status == CircuitBreakerStatus.WARNING
        
        # Test custom reduce threshold
        info = monitor.update(920)  # 8% drawdown
        assert info.status == CircuitBreakerStatus.REDUCE
        
        # Test custom halt threshold
        info = monitor.update(880)  # 12% drawdown
        assert info.status == CircuitBreakerStatus.HALT

    def test_value_recovery(self):
        """Test that status improves when value recovers."""
        monitor = DrawdownMonitor()
        
        # Set peak and trigger warning
        monitor.update(1000)
        info = monitor.update(900)  # 10% drawdown
        assert info.status == CircuitBreakerStatus.REDUCE
        
        # Partial recovery
        info = monitor.update(980)  # 2% drawdown from peak
        assert info.status == CircuitBreakerStatus.NORMAL
        
        # Full recovery and new peak
        info = monitor.update(1200)
        assert info.peak_value == 1200
        assert info.status == CircuitBreakerStatus.NORMAL


# =============================================================================
# Test CircuitBreaker class
# =============================================================================

class TestCircuitBreaker:
    """Test circuit breaker trading halt functionality."""

    def test_initial_status_normal(self):
        """Test initial circuit breaker status is NORMAL."""
        breaker = CircuitBreaker()
        assert breaker.status == CircuitBreakerStatus.NORMAL
        assert breaker.is_trading_halted is False

    def test_update_sets_status(self):
        """Test that update method sets correct status."""
        breaker = CircuitBreaker()
        
        # Simulate portfolio value updates
        breaker.update(10000)  # Initial value sets peak
        assert breaker.status == CircuitBreakerStatus.NORMAL
        
        # Drop to 5% drawdown
        breaker.update(9500)
        assert breaker.status == CircuitBreakerStatus.WARNING
        
        # Drop to 10% drawdown
        breaker.update(9000)
        assert breaker.status == CircuitBreakerStatus.REDUCE
        
        # Drop to 15% drawdown
        breaker.update(8500)
        assert breaker.status == CircuitBreakerStatus.HALT
        assert breaker.is_trading_halted is True

    def test_should_halt_returns_correct_boolean(self):
        """Test should_halt method returns correct boolean."""
        breaker = CircuitBreaker()
        
        breaker.update(10000)
        assert breaker.should_halt() is False
        
        breaker.update(8500)  # 15% drawdown
        assert breaker.should_halt() is True

    def test_get_status_returns_drawdown_info(self):
        """Test get_status returns complete DrawdownInfo."""
        breaker = CircuitBreaker()
        
        breaker.update(10000)
        breaker.update(9000)  # 10% drawdown
        
        info = breaker.get_status()
        
        assert isinstance(info, DrawdownInfo)
        assert info.current_value == 9000
        assert info.peak_value == 10000
        assert info.drawdown_pct == pytest.approx(0.10)
        assert info.status == CircuitBreakerStatus.REDUCE

    def test_reset_clears_peak_and_status(self):
        """Test reset method clears state."""
        breaker = CircuitBreaker()
        
        # Trigger halt
        breaker.update(10000)
        breaker.update(8500)
        assert breaker.status == CircuitBreakerStatus.HALT
        
        # Reset
        breaker.reset()
        assert breaker.status == CircuitBreakerStatus.NORMAL
        assert breaker._monitor.peak_value is None

    def test_custom_thresholds_via_config(self):
        """Test custom thresholds from settings."""
        from config.settings import get_settings
        
        settings = get_settings()
        halt_threshold = settings.risk.max_drawdown_pct  # Should be 0.15
        
        breaker = CircuitBreaker(
            warning_threshold=0.05,
            reduce_threshold=0.10,
            halt_threshold=halt_threshold
        )
        
        breaker.update(10000)
        
        # Just below halt
        breaker.update(8600)  # 14% drawdown
        assert breaker.status == CircuitBreakerStatus.REDUCE
        assert breaker.should_halt() is False
        
        # At halt threshold
        breaker.update(8500)  # 15% drawdown
        assert breaker.status == CircuitBreakerStatus.HALT
        assert breaker.should_halt() is True


# =============================================================================
# Test Edge Cases
# =============================================================================

class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_zero_current_value(self):
        """Test with zero current value."""
        monitor = DrawdownMonitor()
        monitor.update(1000)
        
        info = monitor.update(0)
        assert info.drawdown_pct == 1.0  # 100% drawdown
        assert info.status == CircuitBreakerStatus.HALT

    def test_very_large_drawdown(self):
        """Test with very large drawdown."""
        monitor = DrawdownMonitor()
        monitor.update(1000000)
        
        info = monitor.update(100)  # 99.99% drawdown
        assert info.drawdown_pct == pytest.approx(0.9999)
        assert info.status == CircuitBreakerStatus.HALT

    def test_multiple_updates_same_value(self):
        """Test multiple updates with same value."""
        monitor = DrawdownMonitor()
        monitor.update(1000)
        
        info1 = monitor.update(900)
        info2 = monitor.update(900)
        info3 = monitor.update(900)
        
        # All should have same drawdown
        assert info1.drawdown_pct == info2.drawdown_pct == info3.drawdown_pct == pytest.approx(0.10)

    def test_drawdown_monitor_with_default_thresholds(self):
        """Test that default thresholds match expected values."""
        monitor = DrawdownMonitor()
        
        # Defaults should be 5%, 10%, 15%
        assert monitor.warning_threshold == 0.05
        assert monitor.reduce_threshold == 0.10
        assert monitor.halt_threshold == 0.15

    def test_circuit_breaker_with_default_thresholds(self):
        """Test that CircuitBreaker defaults match expected values."""
        breaker = CircuitBreaker()
        
        # Should use same defaults as DrawdownMonitor
        assert breaker._monitor.warning_threshold == 0.05
        assert breaker._monitor.reduce_threshold == 0.10
        assert breaker._monitor.halt_threshold == 0.15
