"""
Backtest report generation module.

This module provides functions for generating visual reports:
- Equity curve charts
- Drawdown curve charts
- HTML reports with metrics, charts, and trade history
"""

from typing import List, Dict, Any, Optional, Sequence, Union
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.performance.metrics import calculate_all_metrics, calculate_max_drawdown

# Type alias for numeric sequences
NumericSequence = Union[Sequence[float], List[float], np.ndarray, pd.Series]

# Type alias for date sequences (can be strings, ints for index, or datetime)
DateSequence = Union[Sequence[str], Sequence[int], List[str], List[int], pd.DatetimeIndex, np.ndarray]


def generate_equity_curve(
    portfolio_values: NumericSequence,
    dates: DateSequence
) -> go.Figure:
    """
    Generate an interactive equity curve plot using Plotly.
    
    Args:
        portfolio_values: Sequence of portfolio values over time
        dates: Sequence of dates corresponding to portfolio values
    
    Returns:
        Plotly Figure object containing the equity curve
    
    Raises:
        ValueError: If portfolio_values and dates have different lengths
        ValueError: If portfolio_values has less than 2 elements
    """
    if len(portfolio_values) < 2:
        raise ValueError("portfolio_values must have at least 2 elements")
    
    if len(portfolio_values) != len(dates):
        raise ValueError("portfolio_values and dates must have the same length")
    
    # Convert to arrays
    values = np.array(portfolio_values, dtype=float)
    
    fig = go.Figure()
    
    fig.add_trace(go.Scatter(
        x=dates,
        y=values,
        mode='lines',
        name='Portfolio Value',
        line=dict(color='#2563EB', width=2),
        hovertemplate='Date: %{x}<br>Value: %{y:,.2f}<extra></extra>'
    ))
    
    # Add initial value reference line
    initial_value = values[0]
    fig.add_trace(go.Scatter(
        x=[dates[0], dates[-1]],
        y=[initial_value, initial_value],
        mode='lines',
        name='Initial Value',
        line=dict(color='#94A3B8', width=1, dash='dash'),
        hoverinfo='skip'
    ))
    
    fig.update_layout(
        title={
            'text': 'Equity Curve',
            'x': 0.5,
            'xanchor': 'center',
            'font': dict(size=18, color='#0F172A')
        },
        xaxis_title='Date',
        yaxis_title='Portfolio Value',
        template='plotly_white',
        hovermode='x unified',
        legend=dict(
            orientation='h',
            yanchor='bottom',
            y=1.02,
            xanchor='right',
            x=1
        ),
        margin=dict(l=60, r=40, t=60, b=60)
    )
    
    return fig


def generate_drawdown_curve(
    portfolio_values: NumericSequence,
    dates: DateSequence
) -> go.Figure:
    """
    Generate an interactive drawdown curve plot using Plotly.
    
    Args:
        portfolio_values: Sequence of portfolio values over time
        dates: Sequence of dates corresponding to portfolio values
    
    Returns:
        Plotly Figure object containing the drawdown curve
    
    Raises:
        ValueError: If portfolio_values and dates have different lengths
        ValueError: If portfolio_values has less than 2 elements
    """
    if len(portfolio_values) < 2:
        raise ValueError("portfolio_values must have at least 2 elements")
    
    if len(portfolio_values) != len(dates):
        raise ValueError("portfolio_values and dates must have the same length")
    
    # Convert to arrays
    values = np.array(portfolio_values, dtype=float)
    
    # Calculate drawdown at each point
    peak = values[0]
    drawdowns = []
    
    for value in values:
        if value > peak:
            peak = value
        dd = (peak - value) / peak * 100  # Convert to percentage
        drawdowns.append(dd)
    
    drawdowns = np.array(drawdowns)
    
    fig = go.Figure()
    
    # Drawdown area chart (filled)
    fig.add_trace(go.Scatter(
        x=dates,
        y=drawdowns,
        mode='lines',
        name='Drawdown',
        line=dict(color='#DC2626', width=2),
        fill='tozeroy',
        fillcolor='rgba(220, 38, 38, 0.2)',
        hovertemplate='Date: %{x}<br>Drawdown: %{y:.2f}%<extra></extra>'
    ))
    
    # Max drawdown marker
    max_dd_idx = int(np.argmax(drawdowns))
    max_dd = drawdowns[max_dd_idx]
    fig.add_trace(go.Scatter(
        x=[dates[max_dd_idx]],
        y=[max_dd],
        mode='markers',
        name='Max Drawdown',
        marker=dict(color='#DC2626', size=12, symbol='circle'),
        hovertemplate=f'Max Drawdown: {max_dd:.2f}%<extra></extra>'
    ))
    
    fig.update_layout(
        title={
            'text': f'Drawdown Curve (Max: {max_dd:.2f}%)',
            'x': 0.5,
            'xanchor': 'center',
            'font': dict(size=18, color='#0F172A')
        },
        xaxis_title='Date',
        yaxis_title='Drawdown (%)',
        template='plotly_white',
        hovermode='x unified',
        legend=dict(
            orientation='h',
            yanchor='bottom',
            y=1.02,
            xanchor='right',
            x=1
        ),
        margin=dict(l=60, r=40, t=60, b=60),
        yaxis=dict(ticksuffix='%')
    )
    
    return fig


def generate_metrics_table_html(metrics: Dict[str, float]) -> str:
    """
    Generate HTML table for performance metrics.
    
    Args:
        metrics: Dictionary of performance metrics
    
    Returns:
        HTML string for the metrics table
    """
    # Define metric display names and formatting
    metric_config = {
        'total_return': ('Total Return', '{:.2%}'),
        'annualized_return': ('Annualized Return', '{:.2%}'),
        'max_drawdown': ('Max Drawdown', '{:.2%}'),
        'sharpe_ratio': ('Sharpe Ratio', '{:.2f}'),
        'sortino_ratio': ('Sortino Ratio', '{:.2f}'),
        'calmar_ratio': ('Calmar Ratio', '{:.2f}'),
        'win_rate': ('Win Rate', '{:.2%}'),
        'profit_factor': ('Profit Factor', '{:.2f}')
    }
    
    rows = []
    for key, (display_name, fmt) in metric_config.items():
        value = metrics.get(key, 0.0)
        if key == 'profit_factor' and value == float('inf'):
            formatted_value = '∞'
        else:
            formatted_value = fmt.format(value)
        
        # Color coding for positive/negative values
        if key in ['total_return', 'annualized_return', 'win_rate']:
            color = '#16A34A' if value > 0 else '#DC2626' if value < 0 else '#6B7280'
        elif key == 'max_drawdown':
            color = '#DC2626' if value > 0.1 else '#F59E0B' if value > 0.05 else '#16A34A'
        elif key in ['sharpe_ratio', 'sortino_ratio', 'calmar_ratio']:
            color = '#16A34A' if value > 1 else '#F59E0B' if value > 0 else '#DC2626'
        else:
            color = '#0F172A'
        
        rows.append(
            f'<tr style="background-color: #F8FAFC;">'
            f'<td style="padding: 12px 16px; font-weight: 500; color: #475569; border-bottom: 1px solid #E2E8F0;">{display_name}</td>'
            f'<td style="padding: 12px 16px; font-weight: 600; color: {color}; border-bottom: 1px solid #E2E8F0; text-align: right;">{formatted_value}</td>'
            f'</tr>'
        )
    
    html = f'''
    <table style="width: 100%; border-collapse: collapse; background-color: #FFFFFF; border-radius: 8px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);">
        <thead>
            <tr style="background-color: #1E40AF; color: #FFFFFF;">
                <th style="padding: 16px; text-align: left; font-size: 14px; font-weight: 600;">Metric</th>
                <th style="padding: 16px; text-align: right; font-size: 14px; font-weight: 600;">Value</th>
            </tr>
        </thead>
        <tbody>
            {"".join(rows)}
        </tbody>
    </table>
    '''
    
    return html


def generate_trade_table_html(trades: List[Dict[str, Any]]) -> str:
    """
    Generate HTML table for trade history.
    
    Args:
        trades: List of trade dictionaries with trade information
    
    Returns:
        HTML string for the trade table
    """
    if not trades:
        return '<p style="color: #6B7280; padding: 16px;">No trades recorded.</p>'
    
    # Build table rows
    rows = []
    for i, trade in enumerate(trades):
        pnl = trade.get('pnl', 0.0)
        pnl_color = '#16A34A' if pnl > 0 else '#DC2626' if pnl < 0 else '#6B7280'
        pnl_formatted = f'{pnl:,.2f}'
        
        # Get other trade fields with defaults
        symbol = trade.get('symbol', 'N/A')
        entry_date = trade.get('entry_date', 'N/A')
        exit_date = trade.get('exit_date', 'N/A')
        entry_price = trade.get('entry_price', 0.0)
        exit_price = trade.get('exit_price', 0.0)
        quantity = trade.get('quantity', 0)
        side = trade.get('side', 'N/A')
        
        rows.append(
            f'<tr style="background-color: {("#FFFFFF" if i % 2 == 0 else "#F8FAFC")};">'
            f'<td style="padding: 10px 12px; color: #0F172A; border-bottom: 1px solid #E2E8F0;">{symbol}</td>'
            f'<td style="padding: 10px 12px; color: #475569; border-bottom: 1px solid #E2E8F0;">{side}</td>'
            f'<td style="padding: 10px 12px; color: #475569; border-bottom: 1px solid #E2E8F0;">{entry_date}</td>'
            f'<td style="padding: 10px 12px; color: #475569; border-bottom: 1px solid #E2E8F0;">{exit_date}</td>'
            f'<td style="padding: 10px 12px; color: #0F172A; border-bottom: 1px solid #E2E8F0; text-align: right;">{entry_price:,.2f}</td>'
            f'<td style="padding: 10px 12px; color: #0F172A; border-bottom: 1px solid #E2E8F0; text-align: right;">{exit_price:,.2f}</td>'
            f'<td style="padding: 10px 12px; color: #0F172A; border-bottom: 1px solid #E2E8F0; text-align: right;">{quantity}</td>'
            f'<td style="padding: 10px 12px; color: {pnl_color}; border-bottom: 1px solid #E2E8F0; text-align: right; font-weight: 600;">{pnl_formatted}</td>'
            f'</tr>'
        )
    
    html = f'''
    <table style="width: 100%; border-collapse: collapse; background-color: #FFFFFF; border-radius: 8px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);">
        <thead>
            <tr style="background-color: #1E40AF; color: #FFFFFF;">
                <th style="padding: 12px; text-align: left; font-size: 13px; font-weight: 600;">Symbol</th>
                <th style="padding: 12px; text-align: left; font-size: 13px; font-weight: 600;">Side</th>
                <th style="padding: 12px; text-align: left; font-size: 13px; font-weight: 600;">Entry Date</th>
                <th style="padding: 12px; text-align: left; font-size: 13px; font-weight: 600;">Exit Date</th>
                <th style="padding: 12px; text-align: right; font-size: 13px; font-weight: 600;">Entry Price</th>
                <th style="padding: 12px; text-align: right; font-size: 13px; font-weight: 600;">Exit Price</th>
                <th style="padding: 12px; text-align: right; font-size: 13px; font-weight: 600;">Quantity</th>
                <th style="padding: 12px; text-align: right; font-size: 13px; font-weight: 600;">PnL</th>
            </tr>
        </thead>
        <tbody>
            {"".join(rows)}
        </tbody>
    </table>
    '''
    
    return html


def generate_html_report(
    metrics: Dict[str, float],
    portfolio_values: NumericSequence,
    trades: List[Dict[str, Any]],
    output_path: Optional[str] = None,
    title: str = "Backtest Report",
    dates: Optional[DateSequence] = None
) -> str:
    """
    Generate a complete HTML report with metrics, charts, and trade history.
    
    Args:
        metrics: Dictionary of performance metrics
        portfolio_values: Sequence of portfolio values over time
        trades: List of trade dictionaries
        output_path: Optional path to save the HTML report
        title: Title for the report
        dates: Optional sequence of dates (if not provided, uses index numbers)
    
    Returns:
        HTML string of the complete report
    
    Raises:
        ValueError: If portfolio_values has less than 2 elements
    """
    if len(portfolio_values) < 2:
        raise ValueError("portfolio_values must have at least 2 elements")
    
    # Generate dates if not provided
    if dates is None:
        dates_to_use: DateSequence = list(range(len(portfolio_values)))
    else:
        dates_to_use = dates
    
    # Generate charts
    equity_fig = generate_equity_curve(portfolio_values, dates_to_use)
    drawdown_fig = generate_drawdown_curve(portfolio_values, dates_to_use)
    
    # Convert charts to HTML divs
    equity_html = equity_fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id='equity-chart'
    )
    drawdown_html = drawdown_fig.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id='drawdown-chart'
    )
    
    # Generate tables
    metrics_table = generate_metrics_table_html(metrics)
    trade_table = generate_trade_table_html(trades)
    
    # Complete HTML report
    html = f'''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background-color: #F1F5F9;
            color: #0F172A;
            line-height: 1.6;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 24px;
        }}
        h1 {{
            font-size: 28px;
            font-weight: 700;
            color: #1E40AF;
            margin-bottom: 32px;
            text-align: center;
        }}
        h2 {{
            font-size: 20px;
            font-weight: 600;
            color: #1E40AF;
            margin-bottom: 16px;
            margin-top: 32px;
        }}
        .section {{
            background-color: #FFFFFF;
            padding: 24px;
            margin-bottom: 24px;
            border-radius: 12px;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
        }}
        .chart-container {{
            width: 100%;
            height: 400px;
        }}
        .footer {{
            text-align: center;
            padding: 24px;
            color: #6B7280;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>{title}</h1>
        
        <div class="section">
            <h2>Performance Metrics</h2>
            {metrics_table}
        </div>
        
        <div class="section">
            <h2>Equity Curve</h2>
            <div id="equity-chart" class="chart-container"></div>
        </div>
        
        <div class="section">
            <h2>Drawdown Analysis</h2>
            <div id="drawdown-chart" class="chart-container"></div>
        </div>
        
        <div class="section">
            <h2>Trade History</h2>
            {trade_table}
        </div>
        
        <div class="footer">
            Generated by A股量化交易系统 | {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}
        </div>
    </div>
    
    {equity_html}
    {drawdown_html}
    
    <script>
        // Resize charts to fit container
        Plotly.Plots.resize("equity-chart");
        Plotly.Plots.resize("drawdown-chart");
        
        // Resize on window resize
        window.addEventListener("resize", function() {{
            Plotly.Plots.resize("equity-chart");
            Plotly.Plots.resize("drawdown-chart");
        }});
    </script>
</body>
</html>
'''
    
    # Save to file if path provided
    if output_path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding='utf-8')
    
    return html


class BacktestReport:
    """
    Class for generating backtest reports with charts and metrics.
    
    This class encapsulates all report generation functionality and provides
    a convenient interface for creating comprehensive backtest reports.
    
    Example:
        >>> report = BacktestReport(portfolio_values, trades, dates)
        >>> report.generate('backtest_report.html')
        >>> report.show_equity_curve()
    """
    
    def __init__(
        self,
        portfolio_values: NumericSequence,
        trades: List[Dict[str, Any]],
        dates: Optional[DateSequence] = None,
        initial_capital: Optional[float] = None
    ):
        """
        Initialize the BacktestReport.
        
        Args:
            portfolio_values: Sequence of portfolio values over time
            trades: List of trade dictionaries with 'pnl' key
            dates: Optional sequence of dates (defaults to index numbers)
            initial_capital: Optional initial capital (defaults to first portfolio value)
        
        Raises:
            ValueError: If portfolio_values has less than 2 elements
            ValueError: If trades is empty
        """
        if len(portfolio_values) < 2:
            raise ValueError("portfolio_values must have at least 2 elements")
        
        if len(trades) == 0:
            raise ValueError("trades list cannot be empty")
        
        self.portfolio_values = np.array(portfolio_values, dtype=float)
        self.trades = trades
        
        # Generate dates if not provided
        if dates is None:
            self.dates: DateSequence = list(range(len(portfolio_values)))
        else:
            self.dates = dates
        
        # Set initial capital
        self.initial_capital = initial_capital if initial_capital else self.portfolio_values[0]
        
        # Calculate metrics
        self.metrics = calculate_all_metrics(self.portfolio_values, self.trades)
        
        # Store figures (lazy generation)
        self._equity_fig: Optional[go.Figure] = None
        self._drawdown_fig: Optional[go.Figure] = None
    
    @property
    def equity_curve(self) -> go.Figure:
        """Get the equity curve figure (lazy generation)."""
        if self._equity_fig is None:
            self._equity_fig = generate_equity_curve(self.portfolio_values, self.dates)
        return self._equity_fig
    
    @property
    def drawdown_curve(self) -> go.Figure:
        """Get the drawdown curve figure (lazy generation)."""
        if self._drawdown_fig is None:
            self._drawdown_fig = generate_drawdown_curve(self.portfolio_values, self.dates)
        return self._drawdown_fig
    
    def generate(
        self,
        output_path: str,
        title: str = "Backtest Report"
    ) -> str:
        """
        Generate and save the complete HTML report.
        
        Args:
            output_path: Path to save the HTML report
            title: Title for the report
        
        Returns:
            HTML string of the complete report
        """
        return generate_html_report(
            metrics=self.metrics,
            portfolio_values=self.portfolio_values,
            trades=self.trades,
            output_path=output_path,
            title=title,
            dates=self.dates
        )
    
    def show_equity_curve(self) -> None:
        """
        Display the equity curve chart (for interactive environments).
        
        Requires a supported environment like Jupyter notebook or IDE.
        """
        self.equity_curve.show()
    
    def show_drawdown_curve(self) -> None:
        """
        Display the drawdown curve chart (for interactive environments).
        
        Requires a supported environment like Jupyter notebook or IDE.
        """
        self.drawdown_curve.show()
    
    def get_summary(self) -> Dict[str, Any]:
        """
        Get a summary dictionary of the backtest results.
        
        Returns:
            Dictionary containing metrics and summary statistics
        """
        return {
            'initial_capital': self.initial_capital,
            'final_capital': self.portfolio_values[-1],
            'total_trades': len(self.trades),
            'winning_trades': sum(1 for t in self.trades if t.get('pnl', 0) > 0),
            'losing_trades': sum(1 for t in self.trades if t.get('pnl', 0) < 0),
            'metrics': self.metrics
        }
    
    def __repr__(self) -> str:
        """String representation of the BacktestReport."""
        total_return = self.metrics.get('total_return', 0)
        max_dd = self.metrics.get('max_drawdown', 0)
        sharpe = self.metrics.get('sharpe_ratio', 0)
        
        return (
            f"BacktestReport("
            f"return={total_return:.2%}, "
            f"max_drawdown={max_dd:.2%}, "
            f"sharpe={sharpe:.2f}, "
            f"trades={len(self.trades)}"
            f")"
        )