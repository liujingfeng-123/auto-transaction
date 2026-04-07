"""
Sidebar navigation component for Streamlit web interface.

Provides navigation menu with options:
- 首页 (Home): Dashboard overview
- 持仓 (Positions): Position management
- 信号 (Signals): Signal display and stock pool
- 绩效 (Performance): Charts and metrics
- 配置 (Config): Configuration editor
"""

import streamlit as st
from config.settings import get_settings


def show_sidebar() -> str:
    """
    Display sidebar navigation and return selected page.
    
    Returns:
        Selected page name string
    """
    settings = get_settings()
    
    with st.sidebar:
        # App title and logo
        st.title("A股量化交易系统")
        st.markdown("---")
        
        # Navigation menu
        page = st.radio(
            "导航",
            options=["首页", "持仓", "信号", "绩效", "配置"],
            label_visibility="collapsed",
            index=0  # Default to home page
        )
        
        st.markdown("---")
        
        # Quick stats summary
        if "trader" in st.session_state:
            trader = st.session_state.trader
            st.metric(
                label="可用资金",
                value=f"¥{trader.cash:.2f}",
                delta=None
            )
            
            position_count = len(trader.positions)
            st.metric(
                label="持仓数量",
                value=f"{position_count}只",
                delta=None
            )
        
        st.markdown("---")
        
        # Theme and settings info
        st.caption(f"主题: {settings.ui.theme}")
        st.caption(f"初始资金: ¥{settings.capital.initial_capital:.0f}")
        
        # Footer
        st.markdown("---")
        st.caption("仅供学习使用，不构成投资建议")
    
    return page