"""
Test module for signal generation framework.
Tests Signal enum, SignalPriority, and signal merging/merging functionality.

QA Scenarios:
- Signal deduplication works correctly
- STOP_LOSS has highest priority
- TAKE_PROFIT has second highest priority
- SELL has higher priority than BUY
- Multiple signals of same type merge to single signal
"""

import pytest
from typing import List, Optional


class TestSignalEnum:
    """Test Signal enum creation and comparison."""

    def test_signal_enum_exists(self):
        """Test that Signal enum can be imported and has expected values."""
        from src.strategies.signal import Signal

        assert hasattr(Signal, 'BUY')
        assert hasattr(Signal, 'SELL')
        assert hasattr(Signal, 'HOLD')
        assert hasattr(Signal, 'STOP_LOSS')
        assert hasattr(Signal, 'TAKE_PROFIT')

    def test_signal_enum_values(self):
        """Test Signal enum values are correct."""
        from src.strategies.signal import Signal

        # Verify each signal type has expected value
        assert Signal.BUY.value == 1
        assert Signal.SELL.value == -1
        assert Signal.HOLD.value == 0
        assert Signal.STOP_LOSS.value == -2
        assert Signal.TAKE_PROFIT.value == 2

    def test_signal_enum_comparison(self):
        """Test Signal enums can be compared."""
        from src.strategies.signal import Signal

        # Same signals are equal
        assert Signal.BUY == Signal.BUY
        assert Signal.SELL == Signal.SELL

        # Different signals are not equal
        assert Signal.BUY != Signal.SELL
        assert Signal.HOLD != Signal.STOP_LOSS

    def test_signal_enum_hash(self):
        """Test Signal enums are hashable (can be used in sets)."""
        from src.strategies.signal import Signal

        signal_set = {Signal.BUY, Signal.SELL, Signal.HOLD}
        assert Signal.BUY in signal_set
        assert Signal.STOP_LOSS not in signal_set


class TestSignalPriority:
    """Test signal priority ordering."""

    def test_signal_priority_exists(self):
        """Test that SignalPriority constants exist."""
        from src.strategies.signal import SignalPriority

        assert hasattr(SignalPriority, 'STOP_LOSS')
        assert hasattr(SignalPriority, 'TAKE_PROFIT')
        assert hasattr(SignalPriority, 'SELL')
        assert hasattr(SignalPriority, 'BUY')
        assert hasattr(SignalPriority, 'HOLD')

    def test_signal_priority_values(self):
        """Test priority values follow expected ordering."""
        from src.strategies.signal import SignalPriority

        # Priority order: STOP_LOSS > TAKE_PROFIT > SELL > BUY > HOLD
        assert SignalPriority.STOP_LOSS > SignalPriority.TAKE_PROFIT
        assert SignalPriority.TAKE_PROFIT > SignalPriority.SELL
        assert SignalPriority.SELL > SignalPriority.BUY
        assert SignalPriority.BUY > SignalPriority.HOLD

    def test_get_signal_priority_function(self):
        """Test get_signal_priority function returns correct priority."""
        from src.strategies.signal import Signal, get_signal_priority, SignalPriority

        assert get_signal_priority(Signal.STOP_LOSS) == SignalPriority.STOP_LOSS
        assert get_signal_priority(Signal.TAKE_PROFIT) == SignalPriority.TAKE_PROFIT
        assert get_signal_priority(Signal.SELL) == SignalPriority.SELL
        assert get_signal_priority(Signal.BUY) == SignalPriority.BUY
        assert get_signal_priority(Signal.HOLD) == SignalPriority.HOLD


class TestSignalMerging:
    """Test signal merging and conflict resolution."""

    def test_merge_signals_single(self):
        """Test merging single signal returns that signal."""
        from src.strategies.signal import Signal, merge_signals

        result = merge_signals([Signal.BUY])
        assert result == Signal.BUY

    def test_merge_signals_multiple_same_type(self):
        """Test merging multiple signals of same type returns single signal."""
        from src.strategies.signal import Signal, merge_signals

        # Multiple BUY signals should return single BUY
        result = merge_signals([Signal.BUY, Signal.BUY, Signal.BUY])
        assert result == Signal.BUY

        # Multiple SELL signals should return single SELL
        result = merge_signals([Signal.SELL, Signal.SELL])
        assert result == Signal.SELL

    def test_merge_signals_stop_loss_priority(self):
        """Test STOP_LOSS has highest priority."""
        from src.strategies.signal import Signal, merge_signals

        # STOP_LOSS should override all other signals
        result = merge_signals([Signal.BUY, Signal.STOP_LOSS, Signal.HOLD])
        assert result == Signal.STOP_LOSS

        result = merge_signals([Signal.SELL, Signal.TAKE_PROFIT, Signal.STOP_LOSS])
        assert result == Signal.STOP_LOSS

        result = merge_signals([Signal.STOP_LOSS, Signal.BUY, Signal.SELL])
        assert result == Signal.STOP_LOSS

    def test_merge_signals_take_profit_priority(self):
        """Test TAKE_PROFIT has second highest priority."""
        from src.strategies.signal import Signal, merge_signals

        # TAKE_PROFIT should override BUY, SELL, HOLD but not STOP_LOSS
        result = merge_signals([Signal.BUY, Signal.TAKE_PROFIT, Signal.HOLD])
        assert result == Signal.TAKE_PROFIT

        result = merge_signals([Signal.SELL, Signal.TAKE_PROFIT])
        assert result == Signal.TAKE_PROFIT

        result = merge_signals([Signal.TAKE_PROFIT, Signal.BUY])
        assert result == Signal.TAKE_PROFIT

    def test_merge_signals_sell_priority(self):
        """Test SELL has higher priority than BUY and HOLD."""
        from src.strategies.signal import Signal, merge_signals

        # SELL should override BUY and HOLD
        result = merge_signals([Signal.BUY, Signal.SELL])
        assert result == Signal.SELL

        result = merge_signals([Signal.HOLD, Signal.SELL, Signal.BUY])
        assert result == Signal.SELL

    def test_merge_signals_hold_lowest(self):
        """Test HOLD is lowest priority."""
        from src.strategies.signal import Signal, merge_signals

        # HOLD should be overridden by any other signal
        result = merge_signals([Signal.HOLD, Signal.BUY])
        assert result == Signal.BUY

        result = merge_signals([Signal.HOLD, Signal.SELL])
        assert result == Signal.SELL

    def test_merge_signals_empty_list(self):
        """Test merging empty signal list returns HOLD."""
        from src.strategies.signal import Signal, merge_signals

        result = merge_signals([])
        assert result == Signal.HOLD

    def test_merge_signals_all_hold(self):
        """Test merging all HOLD signals returns HOLD."""
        from src.strategies.signal import Signal, merge_signals

        result = merge_signals([Signal.HOLD, Signal.HOLD, Signal.HOLD])
        assert result == Signal.HOLD

    def test_merge_signals_all_types(self):
        """Test merging all signal types returns STOP_LOSS."""
        from src.strategies.signal import Signal, merge_signals

        result = merge_signals([
            Signal.HOLD,
            Signal.BUY,
            Signal.SELL,
            Signal.TAKE_PROFIT,
            Signal.STOP_LOSS
        ])
        assert result == Signal.STOP_LOSS


class TestSignalDeduplication:
    """Test signal deduplication functionality."""

    def test_deduplicate_signals(self):
        """Test deduplication removes duplicate signals."""
        from src.strategies.signal import Signal, deduplicate_signals

        # Deduplicate should return unique signals
        result = deduplicate_signals([Signal.BUY, Signal.BUY, Signal.SELL, Signal.BUY])
        assert Signal.BUY in result
        assert Signal.SELL in result
        assert len(result) == 2

    def test_deduplicate_signals_all_unique(self):
        """Test deduplication with all unique signals."""
        from src.strategies.signal import Signal, deduplicate_signals

        result = deduplicate_signals([Signal.BUY, Signal.SELL, Signal.HOLD])
        assert len(result) == 3
        assert Signal.BUY in result
        assert Signal.SELL in result
        assert Signal.HOLD in result

    def test_deduplicate_signals_empty(self):
        """Test deduplication with empty list."""
        from src.strategies.signal import deduplicate_signals

        result = deduplicate_signals([])
        assert result == []


class TestSignalValidation:
    """Test signal validation and conversion."""

    def test_is_valid_signal(self):
        """Test signal validation function."""
        from src.strategies.signal import Signal, is_valid_signal

        assert is_valid_signal(Signal.BUY) is True
        assert is_valid_signal(Signal.SELL) is True
        assert is_valid_signal(Signal.HOLD) is True
        assert is_valid_signal(Signal.STOP_LOSS) is True
        assert is_valid_signal(Signal.TAKE_PROFIT) is True
        assert is_valid_signal("invalid") is False
        assert is_valid_signal(123) is False
        assert is_valid_signal(None) is False

    def test_signal_to_string(self):
        """Test signal to string conversion."""
        from src.strategies.signal import Signal, signal_to_string

        assert signal_to_string(Signal.BUY) == "BUY"
        assert signal_to_string(Signal.SELL) == "SELL"
        assert signal_to_string(Signal.HOLD) == "HOLD"
        assert signal_to_string(Signal.STOP_LOSS) == "STOP_LOSS"
        assert signal_to_string(Signal.TAKE_PROFIT) == "TAKE_PROFIT"

    def test_int_to_signal(self):
        """Test integer to Signal conversion."""
        from src.strategies.signal import Signal, int_to_signal

        assert int_to_signal(1) == Signal.BUY
        assert int_to_signal(-1) == Signal.SELL
        assert int_to_signal(0) == Signal.HOLD
        assert int_to_signal(-2) == Signal.STOP_LOSS
        assert int_to_signal(2) == Signal.TAKE_PROFIT

    def test_int_to_signal_invalid(self):
        """Test integer to Signal conversion with invalid values."""
        from src.strategies.signal import int_to_signal, SignalValidationError

        with pytest.raises(SignalValidationError):
            int_to_signal(999)

        with pytest.raises(SignalValidationError):
            int_to_signal(-999)


class TestSignalGenerator:
    """Test SignalGenerator class for signal management."""

    def test_signal_generator_init(self):
        """Test SignalGenerator initialization."""
        from src.strategies.signal import SignalGenerator, Signal

        generator = SignalGenerator()
        assert generator is not None
        assert len(generator.get_signals()) == 0

    def test_signal_generator_add_signal(self):
        """Test adding signals to generator."""
        from src.strategies.signal import SignalGenerator, Signal

        generator = SignalGenerator()
        generator.add_signal(Signal.BUY, "dual_ma")
        generator.add_signal(Signal.SELL, "bollinger")

        signals = generator.get_signals()
        assert len(signals) == 2

    def test_signal_generator_add_duplicate_signals(self):
        """Test deduplication in SignalGenerator."""
        from src.strategies.signal import SignalGenerator, Signal

        generator = SignalGenerator()
        generator.add_signal(Signal.BUY, "strategy_a")
        generator.add_signal(Signal.BUY, "strategy_b")
        generator.add_signal(Signal.SELL, "strategy_c")

        signals = generator.get_signals()
        assert len(signals) == 2  # BUY and SELL

    def test_signal_generator_get_resolved_signal(self):
        """Test getting resolved signal from generator."""
        from src.strategies.signal import SignalGenerator, Signal

        generator = SignalGenerator()
        generator.add_signal(Signal.BUY, "strategy_a")
        generator.add_signal(Signal.SELL, "strategy_b")
        generator.add_signal(Signal.HOLD, "strategy_c")

        # SELL has higher priority than BUY and HOLD
        result = generator.get_resolved_signal()
        assert result == Signal.SELL

    def test_signal_generator_clear(self):
        """Test clearing signals from generator."""
        from src.strategies.signal import SignalGenerator, Signal

        generator = SignalGenerator()
        generator.add_signal(Signal.BUY, "strategy_a")
        generator.clear()

        assert len(generator.get_signals()) == 0

    def test_signal_generator_stop_loss_priority(self):
        """Test STOP_LOSS priority in SignalGenerator."""
        from src.strategies.signal import SignalGenerator, Signal

        generator = SignalGenerator()
        generator.add_signal(Signal.BUY, "strategy_a")
        generator.add_signal(Signal.SELL, "strategy_b")
        generator.add_signal(Signal.STOP_LOSS, "risk_manager")

        # STOP_LOSS should take precedence
        result = generator.get_resolved_signal()
        assert result == Signal.STOP_LOSS


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_merge_signals_none_in_list(self):
        """Test merge_signals handles None values."""
        from src.strategies.signal import Signal, merge_signals

        # None should be treated as HOLD (no action)
        result = merge_signals([Signal.BUY, None, Signal.SELL])
        assert result == Signal.SELL  # SELL > BUY

    def test_merge_signals_single_stop_loss(self):
        """Test single STOP_LOSS signal."""
        from src.strategies.signal import Signal, merge_signals

        result = merge_signals([Signal.STOP_LOSS])
        assert result == Signal.STOP_LOSS

    def test_merge_signals_single_take_profit(self):
        """Test single TAKE_PROFIT signal."""
        from src.strategies.signal import Signal, merge_signals

        result = merge_signals([Signal.TAKE_PROFIT])
        assert result == Signal.TAKE_PROFIT

    def test_signal_generator_multiple_stop_loss(self):
        """Test multiple STOP_LOSS signals from different sources."""
        from src.strategies.signal import SignalGenerator, Signal

        generator = SignalGenerator()
        generator.add_signal(Signal.STOP_LOSS, "strategy_a")
        generator.add_signal(Signal.STOP_LOSS, "strategy_b")
        generator.add_signal(Signal.BUY, "strategy_c")

        # Should resolve to single STOP_LOSS
        result = generator.get_resolved_signal()
        assert result == Signal.STOP_LOSS

    def test_signal_priority_order_verification(self):
        """Verify complete priority order."""
        from src.strategies.signal import SignalPriority

        priorities = [
            SignalPriority.STOP_LOSS,
            SignalPriority.TAKE_PROFIT,
            SignalPriority.SELL,
            SignalPriority.BUY,
            SignalPriority.HOLD
        ]

        # Verify descending order
        for i in range(len(priorities) - 1):
            assert priorities[i] > priorities[i + 1]
