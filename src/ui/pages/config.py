"""
Configuration page component for Streamlit web interface.

Displays:
- Strategy parameters
- Risk management parameters
- Data settings
- UI settings
- Save/load configuration
"""

import streamlit as st
from datetime import date, datetime
from typing import Dict, List, Optional
import json
from pathlib import Path

from config.settings import Settings, get_settings, reload_settings
from config.settings import (
    StrategyConfig,
    DualMAStrategyConfig,
    BollingerStrategyConfig,
    GridStrategyConfig,
    RiskConfig,
    CapitalConfig,
    DataConfig,
    UIConfig,
)
from src.trading.paper_trader import PaperTrader
from src.utils.logger import get_logger

logger = get_logger(__name__)


def get_trader() -> PaperTrader:
    """
    Get or create PaperTrader instance from session state.
    
    Returns:
        PaperTrader instance
    """
    settings = get_settings()
    
    if "trader" not in st.session_state:
        trader = PaperTrader(
            initial_capital=settings.capital.initial_capital,
            db_path="data/quant.db"
        )
        try:
            trader.load_state()
        except Exception as e:
            logger.info(f"No existing state found, starting fresh: {e}")
        
        st.session_state.trader = trader
    
    return st.session_state.trader


def save_settings_to_file(settings: Settings, path: str = "config/custom_settings.json") -> bool:
    """
    Save settings to JSON file.
    
    Args:
        settings: Settings instance to save
        path: File path to save to
    
    Returns:
        True if successful, False otherwise
    """
    try:
        settings_dict = settings.to_dict()
        
        file_path = Path(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(settings_dict, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Settings saved to {path}")
        return True
    except Exception as e:
        logger.error(f"Failed to save settings: {e}")
        return False


def load_settings_from_file(path: str = "config/custom_settings.json") -> Optional[Settings]:
    """
    Load settings from JSON file.
    
    Args:
        path: File path to load from
    
    Returns:
        Settings instance if successful, None otherwise
    """
    try:
        file_path = Path(path)
        
        if not file_path.exists():
            logger.info(f"No custom settings file found at {path}")
            return None
        
        with open(file_path, 'r', encoding='utf-8') as f:
            settings_dict = json.load(f)
        
        settings = Settings.from_dict(settings_dict)
        logger.info(f"Settings loaded from {path}")
        return settings
    except Exception as e:
        logger.error(f"Failed to load settings: {e}")
        return None


def show():
    """
    Display the configuration page.
    
    Shows and allows editing of all system parameters.
    """
    st.title("系统配置")
    
    current_settings = get_settings()
    trader = get_trader()
    
    # Section 1: Strategy Parameters
    st.header("策略参数")
    
    st.subheader("双均线策略")
    
    col1, col2 = st.columns(2)
    
    with col1:
        fast_period = st.number_input(
            "快线周期",
            min_value=1,
            max_value=100,
            value=current_settings.strategy.dual_ma.fast_period,
            step=1,
            help="快线移动平均周期（建议5-20）"
        )
    
    with col2:
        slow_period = st.number_input(
            "慢线周期",
            min_value=1,
            max_value=200,
            value=current_settings.strategy.dual_ma.slow_period,
            step=1,
            help="慢线移动平均周期（建议20-60）"
        )
    
    # Validation
    if slow_period <= fast_period:
        st.error("慢线周期必须大于快线周期")
    
    st.markdown("---")
    
    st.subheader("布林带策略")
    
    col1, col2 = st.columns(2)
    
    with col1:
        bollinger_period = st.number_input(
            "布林带周期",
            min_value=1,
            max_value=100,
            value=current_settings.strategy.bollinger.period,
            step=1,
            help="布林带计算周期（建议20）"
        )
    
    with col2:
        std_dev = st.number_input(
            "标准差倍数",
            min_value=0.1,
            max_value=5.0,
            value=current_settings.strategy.bollinger.std_dev,
            step=0.1,
            format="%.1f",
            help="布林带宽度（标准差倍数，建议2.0）"
        )
    
    st.markdown("---")
    
    st.subheader("网格交易策略")
    
    col1, col2 = st.columns(2)
    
    with col1:
        grid_range = st.number_input(
            "网格范围 (%)",
            min_value=1.0,
            max_value=50.0,
            value=current_settings.strategy.grid.grid_range * 100,
            step=1.0,
            format="%.1f",
            help="网格交易价格范围（百分比）"
        )
    
    with col2:
        grid_size = st.number_input(
            "网格数量",
            min_value=2,
            max_value=100,
            value=current_settings.strategy.grid.grid_size,
            step=1,
            help="网格分层数量"
        )
    
    st.markdown("---")
    
    # Section 2: Risk Management Parameters
    st.header("风控参数")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        stop_loss_pct = st.number_input(
            "止损比例 (%)",
            min_value=1.0,
            max_value=50.0,
            value=current_settings.risk.stop_loss_pct * 100,
            step=1.0,
            format="%.1f",
            help="触发止损的亏损比例"
        )
    
    with col2:
        take_profit_pct = st.number_input(
            "止盈比例 (%)",
            min_value=1.0,
            max_value=100.0,
            value=current_settings.risk.take_profit_pct * 100,
            step=1.0,
            format="%.1f",
            help="触发止盈的盈利比例"
        )
    
    with col3:
        max_drawdown_pct = st.number_input(
            "最大回撤 (%)",
            min_value=5.0,
            max_value=50.0,
            value=current_settings.risk.max_drawdown_pct * 100,
            step=1.0,
            format="%.1f",
            help="触发熔断的最大回撤比例"
        )
    
    # Validation
    if take_profit_pct <= stop_loss_pct:
        st.error("止盈比例必须大于止损比例")
    
    st.markdown("---")
    
    col1, col2 = st.columns(2)
    
    with col1:
        max_positions = st.number_input(
            "最大持仓数",
            min_value=1,
            max_value=20,
            value=current_settings.risk.max_positions,
            step=1,
            help="同时持有的最大股票数量"
        )
    
    with col2:
        initial_capital = st.number_input(
            "初始资金",
            min_value=100.0,
            max_value=1000000.0,
            value=current_settings.capital.initial_capital,
            step=100.0,
            format="%.0f",
            help="模拟交易的初始资金"
        )
    
    st.markdown("---")
    
    # Section 3: Data Settings
    st.header("数据设置")
    
    col1, col2 = st.columns(2)
    
    with col1:
        cache_dir = st.text_input(
            "缓存目录",
            value=current_settings.data.cache_dir,
            help="数据缓存存储目录"
        )
    
    with col2:
        rate_limit = st.number_input(
            "API限流间隔 (秒)",
            min_value=0.1,
            max_value=60.0,
            value=current_settings.data.rate_limit_seconds,
            step=0.1,
            format="%.1f",
            help="AkShare API调用间隔（防止被限流）"
        )
    
    st.markdown("---")
    
    # Section 4: UI Settings
    st.header("界面设置")
    
    col1, col2 = st.columns(2)
    
    with col1:
        theme = st.selectbox(
            "主题",
            options=["light", "dark"],
            index=0 if current_settings.ui.theme == "light" else 1,
            help="界面主题颜色"
        )
    
    with col2:
        default_page = st.selectbox(
            "默认页面",
            options=["dashboard", "strategy", "backtest", "settings"],
            index=0,
            help="启动时的默认显示页面"
        )
    
    st.markdown("---")
    
    # Section 5: Application Settings
    st.header("应用设置")
    
    col1, col2 = st.columns(2)
    
    with col1:
        app_name = st.text_input(
            "应用名称",
            value=current_settings.app_name,
            help="应用显示名称"
        )
    
    with col2:
        debug_mode = st.checkbox(
            "调试模式",
            value=current_settings.debug,
            help="启用详细日志输出"
        )
    
    st.markdown("---")
    
    # Section 6: Save/Load Configuration
    st.header("配置管理")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("保存配置", type="primary", use_container_width=True):
            # Create new settings from inputs
            try:
                new_settings = Settings(
                    strategy=StrategyConfig(
                        dual_ma=DualMAStrategyConfig(
                            fast_period=fast_period,
                            slow_period=slow_period
                        ),
                        bollinger=BollingerStrategyConfig(
                            period=bollinger_period,
                            std_dev=std_dev
                        ),
                        grid=GridStrategyConfig(
                            grid_range=grid_range / 100,
                            grid_size=grid_size
                        )
                    ),
                    risk=RiskConfig(
                        stop_loss_pct=stop_loss_pct / 100,
                        take_profit_pct=take_profit_pct / 100,
                        max_drawdown_pct=max_drawdown_pct / 100,
                        max_positions=max_positions
                    ),
                    capital=CapitalConfig(
                        initial_capital=initial_capital
                    ),
                    data=DataConfig(
                        cache_dir=cache_dir,
                        rate_limit_seconds=rate_limit
                    ),
                    ui=UIConfig(
                        theme=theme,
                        default_page=default_page
                    ),
                    app_name=app_name,
                    debug=debug_mode
                )
                
                # Save to file
                if save_settings_to_file(new_settings):
                    st.success("配置已保存到 config/custom_settings.json")
                    
                    # Update trader if initial capital changed
                    if initial_capital != current_settings.capital.initial_capital:
                        st.warning("初始资金已更改，如需生效请重置系统")
                else:
                    st.error("保存配置失败")
            except Exception as e:
                st.error(f"配置验证失败: {e}")
    
    with col2:
        if st.button("加载配置", use_container_width=True):
            loaded_settings = load_settings_from_file()
            
            if loaded_settings:
                st.success("配置已从文件加载")
                st.rerun()
            else:
                st.info("未找到自定义配置文件")
    
    with col3:
        if st.button("恢复默认", use_container_width=True):
            if st.session_state.get("confirm_reset_config", False):
                # Delete custom settings file if exists
                custom_path = Path("config/custom_settings.json")
                if custom_path.exists():
                    custom_path.unlink()
                
                reload_settings()
                st.session_state.confirm_reset_config = False
                st.success("已恢复默认配置")
                st.rerun()
            else:
                st.session_state.confirm_reset_config = True
                st.warning("再次点击确认恢复默认")
    
    st.markdown("---")
    
    # Section 7: Current Configuration Display
    st.header("当前配置详情")
    
    with st.expander("查看完整配置"):
        st.json(current_settings.to_dict())
    
    st.markdown("---")
    
    # Section 8: Configuration Help
    st.header("配置说明")
    
    st.info("""
    **参数建议值**:
    
    **双均线策略**:
    - 快线周期: 5-20 天（较短周期反应更快）
    - 慢线周期: 20-60 天（较长周期更稳定）
    
    **布林带策略**:
    - 布林带周期: 20 天（标准设置）
    - 标准差倍数: 2.0（覆盖95%的价格波动）
    
    **网格交易策略**:
    - 网格范围: 5-10%（根据股票波动性调整）
    - 网格数量: 10-20（密度越高，交易频率越高）
    
    **风控参数**:
    - 止损比例: 3-7%（避免过早止损）
    - 止盈比例: 10-20%（锁定合理利润）
    - 最大回撤: 10-15%（触发熔断保护资金）
    """)
    
    st.warning("""
    **注意事项**:
    
    1. 修改配置后需点击"保存配置"才能生效
    2. 初始资金修改后需重置系统才能应用
    3. 风控参数过于激进可能导致频繁止损
    4. 网格策略在波动较大的股票上效果更好
    5. API限流间隔建议不低于3秒，避免被封禁
    """)