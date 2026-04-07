"""
Tests for backtest report generation module.
"""

import pytest
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from pathlib import Path
import tempfile
import os

from src.performance.report import (
    generate_equity_curve,
    generate_drawdown_curve,
    generate_html_report,
    generate_metrics_table_html,
    generate_trade_table_html,
    BacktestReport,
)


# =============================================================================
# Test: generate_equity_curve
# =============================================================================

class TestGenerateEquityCurve:
    def test_creates_plotly_figure(self):
        """Test that equity curve returns a Plotly Figure."""
        values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0]
        dates = ['2023-01-01', '2023-01-02', '2023-01-03', '2023-01-04', '2023-01-05']
        
        fig = generate_equity_curve(values, dates)
        
        assert isinstance(fig, go.Figure)
    
    def test_figure_has_correct_traces(self):
        """Test that figure contains correct number of traces."""
        values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0]
        dates = ['2023-01-01', '2023-01-02', '2023-01-03', '2023-01-04', '2023-01-05']
        
        fig = generate_equity_curve(values, dates)
        
        # Should have 2 traces: portfolio value and initial value reference
        assert len(fig.data) == 2
    
    def test_figure_has_title(self):
        """Test that figure has Equity Curve title."""
        values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0]
        dates = ['2023-01-01', '2023-01-02', '2023-01-03', '2023-01-04', '2023-01-05']
        
        fig = generate_equity_curve(values, dates)
        
        assert 'Equity Curve' in fig.layout.title.text
    
    def test_with_pandas_series(self):
        """Test with pandas Series input."""
        values = pd.Series([1000.0, 1050.0, 1100.0, 1080.0, 1150.0])
        dates = pd.date_range('2023-01-01', periods=5)
        
        fig = generate_equity_curve(values, dates)
        
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 2
    
    def test_with_numpy_array(self):
        """Test with numpy array input."""
        values = np.array([1000.0, 1050.0, 1100.0, 1080.0, 1150.0])
        dates = np.array(['2023-01-01', '2023-01-02', '2023-01-03', '2023-01-04', '2023-01-05'])
        
        fig = generate_equity_curve(values, dates)
        
        assert isinstance(fig, go.Figure)
    
    def test_invalid_empty_values(self):
        """Test that empty values raises error."""
        dates = ['2023-01-01']
        
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            generate_equity_curve([], dates)
    
    def test_invalid_single_element(self):
        """Test that single element raises error."""
        values = [1000.0]
        dates = ['2023-01-01']
        
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            generate_equity_curve(values, dates)
    
    def test_invalid_mismatched_lengths(self):
        """Test that mismatched lengths raises error."""
        values = [1000.0, 1050.0, 1100.0]
        dates = ['2023-01-01', '2023-01-02']
        
        with pytest.raises(ValueError, match="must have the same length"):
            generate_equity_curve(values, dates)


# =============================================================================
# Test: generate_drawdown_curve
# =============================================================================

class TestGenerateDrawdownCurve:
    def test_creates_plotly_figure(self):
        """Test that drawdown curve returns a Plotly Figure."""
        values = [1000.0, 1100.0, 1050.0, 900.0, 1000.0]
        dates = ['2023-01-01', '2023-01-02', '2023-01-03', '2023-01-04', '2023-01-05']
        
        fig = generate_drawdown_curve(values, dates)
        
        assert isinstance(fig, go.Figure)
    
    def test_figure_has_correct_traces(self):
        """Test that figure contains drawdown and max marker traces."""
        values = [1000.0, 1100.0, 1050.0, 900.0, 1000.0]
        dates = ['2023-01-01', '2023-01-02', '2023-01-03', '2023-01-04', '2023-01-05']
        
        fig = generate_drawdown_curve(values, dates)
        
        # Should have 2 traces: drawdown and max drawdown marker
        assert len(fig.data) == 2
    
    def test_title_contains_max_drawdown(self):
        """Test that title includes max drawdown percentage."""
        values = [1000.0, 1100.0, 1050.0, 900.0, 1000.0]
        dates = ['2023-01-01', '2023-01-02', '2023-01-03', '2023-01-04', '2023-01-05']
        
        fig = generate_drawdown_curve(values, dates)
        
        # Max drawdown is at 900 (peak 1100 -> trough 900 = 18.18%)
        assert 'Drawdown' in fig.layout.title.text
        assert '%' in fig.layout.title.text
    
    def test_no_drawdown_scenario(self):
        """Test with continuously increasing values (no drawdown)."""
        values = [1000.0, 1100.0, 1200.0, 1300.0, 1400.0]
        dates = ['2023-01-01', '2023-01-02', '2023-01-03', '2023-01-04', '2023-01-05']
        
        fig = generate_drawdown_curve(values, dates)
        
        assert isinstance(fig, go.Figure)
        assert '0.00%' in fig.layout.title.text
    
    def test_with_pandas_series(self):
        """Test with pandas Series input."""
        values = pd.Series([1000.0, 1100.0, 1050.0, 900.0, 1000.0])
        dates = pd.date_range('2023-01-01', periods=5)
        
        fig = generate_drawdown_curve(values, dates)
        
        assert isinstance(fig, go.Figure)
    
    def test_invalid_empty_values(self):
        """Test that empty values raises error."""
        dates = ['2023-01-01']
        
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            generate_drawdown_curve([], dates)
    
    def test_invalid_mismatched_lengths(self):
        """Test that mismatched lengths raises error."""
        values = [1000.0, 1050.0, 1100.0]
        dates = ['2023-01-01', '2023-01-02']
        
        with pytest.raises(ValueError, match="must have the same length"):
            generate_drawdown_curve(values, dates)


# =============================================================================
# Test: generate_metrics_table_html
# =============================================================================

class TestGenerateMetricsTableHtml:
    def test_creates_html_table(self):
        """Test that metrics table returns HTML string."""
        metrics = {
            'total_return': 0.20,
            'annualized_return': 0.25,
            'max_drawdown': 0.15,
            'sharpe_ratio': 1.5,
            'sortino_ratio': 2.0,
            'calmar_ratio': 1.67,
            'win_rate': 0.6,
            'profit_factor': 2.5
        }
        
        html = generate_metrics_table_html(metrics)
        
        assert isinstance(html, str)
        assert '<table' in html
        assert '</table>' in html
    
    def test_contains_all_metrics(self):
        """Test that table contains all expected metrics."""
        metrics = {
            'total_return': 0.20,
            'annualized_return': 0.25,
            'max_drawdown': 0.15,
            'sharpe_ratio': 1.5,
            'sortino_ratio': 2.0,
            'calmar_ratio': 1.67,
            'win_rate': 0.6,
            'profit_factor': 2.5
        }
        
        html = generate_metrics_table_html(metrics)
        
        assert 'Total Return' in html
        assert 'Sharpe Ratio' in html
        assert 'Max Drawdown' in html
        assert 'Win Rate' in html
    
    def test_formats_values_correctly(self):
        """Test that values are formatted with percentages."""
        metrics = {
            'total_return': 0.20,
            'max_drawdown': 0.15,
            'win_rate': 0.6,
            'sharpe_ratio': 1.5
        }
        
        html = generate_metrics_table_html(metrics)
        
        # Check percentage formatting (20% = 20.00%)
        assert '20.00%' in html
        assert '15.00%' in html
        assert '60.00%' in html
        # Check number formatting
        assert '1.50' in html
    
    def test_handles_inf_profit_factor(self):
        """Test that infinite profit factor is handled."""
        metrics = {
            'total_return': 0.20,
            'profit_factor': float('inf')
        }
        
        html = generate_metrics_table_html(metrics)
        
        assert '∞' in html
    
    def test_handles_missing_metrics(self):
        """Test that missing metrics use default 0.0."""
        metrics = {
            'total_return': 0.20,
            # sharpe_ratio not provided
        }
        
        html = generate_metrics_table_html(metrics)
        
        assert 'Sharpe Ratio' in html
        assert '0.00' in html


# =============================================================================
# Test: generate_trade_table_html
# =============================================================================

class TestGenerateTradeTableHtml:
    def test_creates_html_table(self):
        """Test that trade table returns HTML string."""
        trades = [
            {'pnl': 100.0, 'symbol': 'AAPL', 'side': 'BUY'},
            {'pnl': -50.0, 'symbol': 'GOOG', 'side': 'SELL'}
        ]
        
        html = generate_trade_table_html(trades)
        
        assert isinstance(html, str)
        assert '<table' in html
        assert '</table>' in html
    
    def test_contains_trade_info(self):
        """Test that table contains trade information."""
        trades = [
            {'pnl': 100.0, 'symbol': 'AAPL', 'side': 'BUY', 'quantity': 10},
            {'pnl': -50.0, 'symbol': 'GOOG', 'side': 'SELL', 'quantity': 5}
        ]
        
        html = generate_trade_table_html(trades)
        
        assert 'AAPL' in html
        assert 'GOOG' in html
        assert 'BUY' in html
        assert 'SELL' in html
        assert '100.00' in html  # PnL
        assert '-50.00' in html
    
    def test_empty_trades_returns_message(self):
        """Test that empty trades list returns message."""
        html = generate_trade_table_html([])
        
        assert 'No trades recorded' in html
    
    def test_handles_missing_fields(self):
        """Test that missing trade fields use defaults."""
        trades = [
            {'pnl': 100.0},  # Missing symbol, side, etc.
        ]
        
        html = generate_trade_table_html(trades)
        
        assert 'N/A' in html


# =============================================================================
# Test: generate_html_report
# =============================================================================

class TestGenerateHtmlReport:
    def test_creates_complete_html(self):
        """Test that full report returns HTML string."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        metrics = {
            'total_return': 0.20,
            'annualized_return': 0.25,
            'max_drawdown': 0.10,
            'sharpe_ratio': 1.5,
            'sortino_ratio': 2.0,
            'calmar_ratio': 2.5,
            'win_rate': 0.6,
            'profit_factor': 2.5
        }
        
        html = generate_html_report(metrics, portfolio_values, trades)
        
        assert isinstance(html, str)
        assert '<!DOCTYPE html>' in html
        assert '</html>' in html
    
    def test_contains_plotly_script(self):
        """Test that report includes Plotly CDN script."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        metrics = {'total_return': 0.10}
        
        html = generate_html_report(metrics, portfolio_values, trades)
        
        assert 'cdn.plot.ly' in html or 'plotly' in html.lower()
    
    def test_contains_charts(self):
        """Test that report contains chart divs."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        metrics = {'total_return': 0.10}
        
        html = generate_html_report(metrics, portfolio_values, trades)
        
        assert 'equity-chart' in html
        assert 'drawdown-chart' in html
    
    def test_saves_to_file(self):
        """Test that report can be saved to file."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        metrics = {'total_return': 0.10}
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'test_report.html')
            
            html = generate_html_report(
                metrics, portfolio_values, trades,
                output_path=output_path
            )
            
            assert Path(output_path).exists()
            assert Path(output_path).read_text(encoding='utf-8') == html
    
    def test_creates_parent_directories(self):
        """Test that parent directories are created."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        metrics = {'total_return': 0.10}
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'subdir', 'nested', 'report.html')
            
            generate_html_report(
                metrics, portfolio_values, trades,
                output_path=output_path
            )
            
            assert Path(output_path).exists()
    
    def test_with_custom_title(self):
        """Test that custom title is used."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        metrics = {'total_return': 0.10}
        
        html = generate_html_report(
            metrics, portfolio_values, trades,
            title="Custom Backtest Report"
        )
        
        assert 'Custom Backtest Report' in html
    
    def test_with_custom_dates(self):
        """Test that custom dates are used."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        metrics = {'total_return': 0.10}
        dates = ['2023-01-01', '2023-01-02', '2023-01-03']
        
        html = generate_html_report(
            metrics, portfolio_values, trades,
            dates=dates
        )
        
        assert '2023-01-01' in html
    
    def test_generates_default_dates(self):
        """Test that dates are generated if not provided."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        metrics = {'total_return': 0.10}
        
        html = generate_html_report(metrics, portfolio_values, trades)
        
        # Should work without explicit dates
        assert '<!DOCTYPE html>' in html
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio values raises error."""
        trades = [{'pnl': 50.0}]
        metrics = {'total_return': 0.10}
        
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            generate_html_report(metrics, [], trades)


# =============================================================================
# Test: BacktestReport class
# =============================================================================

class TestBacktestReport:
    def test_initialization(self):
        """Test BacktestReport initialization."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        report = BacktestReport(portfolio_values, trades)
        
        assert len(report.portfolio_values) == 6
        assert len(report.trades) == 5
        assert isinstance(report.metrics, dict)
    
    def test_metrics_calculated(self):
        """Test that metrics are automatically calculated."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [{'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0}]
        
        report = BacktestReport(portfolio_values, trades)
        
        assert 'total_return' in report.metrics
        assert 'sharpe_ratio' in report.metrics
        assert 'max_drawdown' in report.metrics
    
    def test_equity_curve_property(self):
        """Test equity_curve property returns Figure."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [{'pnl': 50.0}]
        
        report = BacktestReport(portfolio_values, trades)
        
        assert isinstance(report.equity_curve, go.Figure)
    
    def test_drawdown_curve_property(self):
        """Test drawdown_curve property returns Figure."""
        portfolio_values = [1000.0, 1100.0, 1050.0, 900.0, 1000.0]
        trades = [{'pnl': 50.0}]
        
        report = BacktestReport(portfolio_values, trades)
        
        assert isinstance(report.drawdown_curve, go.Figure)
    
    def test_lazy_figure_generation(self):
        """Test that figures are generated lazily."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        
        report = BacktestReport(portfolio_values, trades)
        
        # Initially figures are None
        assert report._equity_fig is None
        assert report._drawdown_fig is None
        
        # After accessing, figures are created
        _ = report.equity_curve
        assert report._equity_fig is not None
        
        _ = report.drawdown_curve
        assert report._drawdown_fig is not None
    
    def test_generate_method(self):
        """Test generate method creates file."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        
        report = BacktestReport(portfolio_values, trades)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'report.html')
            
            html = report.generate(output_path)
            
            assert Path(output_path).exists()
            assert '<!DOCTYPE html>' in html
    
    def test_get_summary(self):
        """Test get_summary returns correct summary."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [
            {'pnl': 50.0}, {'pnl': -30.0}, {'pnl': 20.0}
        ]
        
        report = BacktestReport(portfolio_values, trades)
        summary = report.get_summary()
        
        assert summary['initial_capital'] == 1000.0
        assert summary['final_capital'] == 1100.0
        assert summary['total_trades'] == 3
        assert summary['winning_trades'] == 2
        assert summary['losing_trades'] == 1
        assert 'metrics' in summary
    
    def test_repr(self):
        """Test string representation."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        
        report = BacktestReport(portfolio_values, trades)
        
        repr_str = repr(report)
        
        assert 'BacktestReport' in repr_str
        assert 'return=' in repr_str
        assert 'trades=1' in repr_str
    
    def test_with_custom_dates(self):
        """Test initialization with custom dates."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        dates = pd.date_range('2023-01-01', periods=3)
        
        report = BacktestReport(portfolio_values, trades, dates=dates)
        
        assert len(report.dates) == 3
    
    def test_with_initial_capital(self):
        """Test initialization with custom initial capital."""
        portfolio_values = [1000.0, 1050.0, 1100.0]
        trades = [{'pnl': 50.0}]
        
        report = BacktestReport(
            portfolio_values, trades,
            initial_capital=5000.0
        )
        
        assert report.initial_capital == 5000.0
    
    def test_invalid_empty_portfolio(self):
        """Test that empty portfolio raises error."""
        trades = [{'pnl': 50.0}]
        
        with pytest.raises(ValueError, match="portfolio_values must have at least 2 elements"):
            BacktestReport([], trades)
    
    def test_invalid_empty_trades(self):
        """Test that empty trades raises error."""
        portfolio_values = [1000.0, 1050.0]
        
        with pytest.raises(ValueError, match="trades list cannot be empty"):
            BacktestReport(portfolio_values, [])


# =============================================================================
# Test: Integration with metrics
# =============================================================================

class TestMetricsIntegration:
    def test_report_uses_calculate_all_metrics(self):
        """Test that BacktestReport uses calculate_all_metrics."""
        portfolio_values = [1000.0, 1050.0, 1100.0, 1080.0, 1150.0, 1200.0]
        trades = [
            {'pnl': 50.0}, {'pnl': 30.0}, {'pnl': -20.0},
            {'pnl': 70.0}, {'pnl': -10.0}
        ]
        
        report = BacktestReport(portfolio_values, trades)
        
        # Verify all expected metrics are present
        expected_keys = [
            'total_return', 'annualized_return', 'max_drawdown',
            'sharpe_ratio', 'sortino_ratio', 'calmar_ratio',
            'win_rate', 'profit_factor'
        ]
        
        for key in expected_keys:
            assert key in report.metrics
    
    def test_metrics_values_consistent(self):
        """Test that metrics values are consistent."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        trades = [{'pnl': 100.0}, {'pnl': 100.0}]
        
        report = BacktestReport(portfolio_values, trades)
        
        # Total return should be 20%
        assert report.metrics['total_return'] == pytest.approx(0.20, rel=0.01)
        # Win rate should be 100%
        assert report.metrics['win_rate'] == 1.0
        # Profit factor should be inf (no losses)
        assert report.metrics['profit_factor'] == float('inf')
    
    def test_html_contains_metrics_values(self):
        """Test that HTML report contains correct metric values."""
        portfolio_values = [1000.0, 1100.0, 1200.0]
        trades = [{'pnl': 100.0}, {'pnl': 100.0}]
        
        report = BacktestReport(portfolio_values, trades)
        html = report.generate('/tmp/test.html', title="Test")
        
        # 20% return should appear in HTML
        assert '20.00%' in html
        # 100% win rate should appear
        assert '100.00%' in html


# =============================================================================
# Test: Edge cases
# =============================================================================

class TestEdgeCases:
    def test_large_portfolio_values(self):
        """Test with large portfolio values."""
        values = [1_000_000.0] + [1_000_000.0 + i * 10_000.0 for i in range(100)]
        trades = [{'pnl': 10_000.0} for _ in range(10)]
        
        fig = generate_equity_curve(values, list(range(len(values))))
        
        assert isinstance(fig, go.Figure)
    
    def test_negative_returns(self):
        """Test with all negative returns."""
        values = [1000.0, 900.0, 800.0, 700.0]
        trades = [{'pnl': -100.0} for _ in range(3)]
        
        report = BacktestReport(values, trades)
        
        # Should have negative return
        assert report.metrics['total_return'] < 0
        # Win rate should be 0
        assert report.metrics['win_rate'] == 0.0
    
    def test_flat_portfolio(self):
        """Test with flat portfolio (no change)."""
        values = [1000.0, 1000.0, 1000.0, 1000.0]
        trades = [{'pnl': 0.0}, {'pnl': 0.0}]
        
        report = BacktestReport(values, trades)
        
        # Return should be 0
        assert report.metrics['total_return'] == pytest.approx(0.0)
    
    def test_very_long_trades_list(self):
        """Test with many trades."""
        values = [1000.0 + i * 10.0 for i in range(200)]
        trades = [{'pnl': 10.0, 'symbol': f'STOCK{i}'} for i in range(100)]
        
        html = generate_html_report(
            {'total_return': 1.99},
            values, trades
        )
        
        assert len(html) > 10000  # Should be a large HTML
    
    def test_unicode_in_trades(self):
        """Test with unicode characters in trade info."""
        trades = [
            {'pnl': 100.0, 'symbol': '测试股票'},
            {'pnl': -50.0, 'symbol': '中国银行'}
        ]
        
        html = generate_trade_table_html(trades)
        
        assert '测试股票' in html
        assert '中国银行' in html