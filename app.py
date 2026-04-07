"""
Main Streamlit application entry point for A-share quantitative trading system.

This is the main entry point for the web interface. It provides:
- Sidebar navigation
- Page routing
- Session state management
- Integration with trading, performance, and configuration modules
- Real-time data refresh support

Usage:
    streamlit run app.py

Pages:
    - 首页 (Home): Dashboard overview with portfolio summary
    - 持仓 (Positions): Position management and trading
    - 信号 (Signals): Strategy signals and stock pool recommendations
    - 绩效 (Performance): Charts and performance metrics
    - 配置 (Config): System configuration editor
"""

import streamlit as st
from datetime import date, datetime
from typing import Dict, Any

from config.settings import get_settings
from src.ui.sidebar import show_sidebar
from src.ui.pages import home, positions, signals, performance, config
from src.trading.paper_trader import PaperTrader
from src.utils.logger import get_logger
from src.data.realtime_service import (
    is_trading_hours,
    get_trading_status,
    get_realtime_quotes_batch
)

logger = get_logger(__name__)

# Auto-refresh interval (seconds)
AUTO_REFRESH_INTERVAL = 10


def setup_auto_refresh():
    """Setup auto-refresh for the page."""
    try:
        from streamlit_autorefresh import st_autorefresh
        # Only auto-refresh during trading hours
        if is_trading_hours():
            st_autorefresh(
                interval=AUTO_REFRESH_INTERVAL * 1000,  # Convert to milliseconds
                key="auto_refresh"
            )
    except ImportError:
        logger.warning("streamlit-autorefresh not installed, auto-refresh disabled")


def initialize_session_state():
    """
    Initialize session state variables.
    
    Sets up default values for session state that are used across pages.
    """
    settings = get_settings()
    
    # Initialize trader if not exists
    if "trader" not in st.session_state:
        trader = PaperTrader(
            initial_capital=settings.capital.initial_capital,
            db_path="data/quant.db"
        )
        try:
            trader.load_state()
            logger.info(f"Loaded trader state: {len(trader.positions)} positions, cash={trader.cash}")
        except Exception as e:
            logger.info(f"No existing state found, creating new trader: {e}")
        
        st.session_state.trader = trader
    
    # Initialize other session state variables
    if "last_update" not in st.session_state:
        st.session_state.last_update = date.today()
    
    if "page_history" not in st.session_state:
        st.session_state.page_history = []
    
    # Initialize realtime quotes cache
    if "realtime_quotes" not in st.session_state:
        st.session_state.realtime_quotes = {}
    
    # Initialize auto-refresh toggle
    if "auto_refresh_enabled" not in st.session_state:
        st.session_state.auto_refresh_enabled = True


def update_realtime_quotes():
    """Update realtime quotes for held positions."""
    trader = st.session_state.trader
    
    if not trader.positions:
        return
    
    # Get symbols from current positions
    symbols = list(trader.positions.keys())
    
    try:
        quotes = get_realtime_quotes_batch(symbols, use_cache=True)
        st.session_state.realtime_quotes = quotes
        st.session_state.quotes_update_time = datetime.now()
        logger.debug(f"Updated realtime quotes for {len(quotes)} symbols")
    except Exception as e:
        logger.error(f"Failed to update realtime quotes: {e}")


def show_trading_status():
    """Show trading status indicator in the top bar."""
    status = get_trading_status()
    
    col1, col2, col3 = st.columns([2, 2, 1])
    
    with col1:
        if status["is_trading"]:
            st.success(f"🟢 交易时段 - {status['current_session']}")
        else:
            st.info(f"⏸️ 非交易时段 - 下一时段: {status['next_session']}")
    
    with col2:
        quotes_time = st.session_state.get("quotes_update_time")
        if quotes_time:
            time_str = quotes_time.strftime("%H:%M:%S")
            st.caption(f"行情更新: {time_str}")
    
    with col3:
        auto_refresh = st.session_state.get("auto_refresh_enabled", True)
        if st.checkbox("自动刷新", value=auto_refresh, key="auto_refresh_checkbox"):
            st.session_state.auto_refresh_enabled = True
        else:
            st.session_state.auto_refresh_enabled = False


def main():
    """
    Main application entry point.
    
    Sets up page configuration, initializes session state, and handles navigation.
    """
    # Load settings
    settings = get_settings()
    
    # Set page configuration
    st.set_page_config(
        page_title=settings.app_name,
        page_icon="📈",
        layout="wide",
        initial_sidebar_state="expanded",
        menu_items={
            'About': f"""
            # {settings.app_name}
            
            A股量化交易模拟系统，用于学习量化策略。
            
            **功能**:
            - 数据获取与管理
            - 股票筛选与推荐
            - 策略信号生成
            - 模拟交易执行
            - 绩效分析
            
            **免责声明**: 仅供学习使用，不构成投资建议。
            """,
            'Get Help': 'https://github.com',
            'Report a bug': 'https://github.com',
        }
    )
    
    # Initialize session state
    initialize_session_state()
    
    # Setup auto-refresh if enabled
    if st.session_state.get("auto_refresh_enabled", True):
        setup_auto_refresh()
    
    # Update realtime quotes for positions
    if is_trading_hours():
        update_realtime_quotes()
    
    # Apply theme (Streamlit doesn't support dynamic theme switching well)
    # We use the theme setting for reference
    if settings.ui.theme == "dark":
        st.markdown("""
        <style>
        .stApp {
            background-color: #0E1117;
        }
        </style>
        """, unsafe_allow_html=True)
    
    # Show trading status bar
    show_trading_status()
    
    st.markdown("---")
    
    # Show sidebar and get selected page
    selected_page = show_sidebar()
    
    # Track page history
    if st.session_state.page_history:
        last_page = st.session_state.page_history[-1]
        if last_page != selected_page:
            st.session_state.page_history.append(selected_page)
    else:
        st.session_state.page_history.append(selected_page)
    
    # Route to selected page
    try:
        if selected_page == "首页":
            home.show()
        elif selected_page == "持仓":
            positions.show()
        elif selected_page == "信号":
            signals.show()
        elif selected_page == "绩效":
            performance.show()
        elif selected_page == "配置":
            config.show()
        else:
            st.error(f"未知页面: {selected_page}")
            st.info("请从侧边栏选择有效页面")
    
    except Exception as e:
        logger.error(f"Error rendering page {selected_page}: {e}")
        st.error(f"页面加载出错: {e}")
        st.info("请刷新页面或检查系统状态")


# Application entry point
if __name__ == "__main__":
    main()