# UI Module Knowledge Base

**Generated:** 2026-04-07
**Domain:** Streamlit web interface for A-share quantitative trading system

## OVERVIEW

Streamlit-based web UI with Chinese labels, managing PaperTrader state through session_state, featuring a sidebar-driven page routing system for portfolio monitoring and trading simulation. Auto-refresh during trading hours.

## STRUCTURE

```
src/ui/
├── __init__.py           # Module marker
├── sidebar.py            # Navigation sidebar with quick stats
└── pages/
    ├── __init__.py       # Pages module marker
    ├── home.py           # Dashboard overview (资金概况, 绩效概览) - shows real-time prices
    ├── positions.py      # Position management & trading (持仓管理)
    ├── signals.py        # Strategy signals & stock pool (信号推荐)
    ├── performance.py    # Charts & performance metrics (绩效分析)
    └── config.py         # Configuration editor (配置编辑)
```

## WHERE TO LOOK

| Task | Location | Notes |
|------|----------|-------|
| Add new page | `pages/` + `app.py:150-160` | Create `show()` function, add route in main app |
| Modify navigation | `sidebar.py:31-36` | `st.radio()` options array with Chinese labels |
| Change trader instance | `pages/*.py:24-45` | All pages use `get_trader()` pattern |
| Session state keys | `app.py:70-90` | `trader`, `last_update`, `page_history`, `realtime_quotes`, `auto_refresh_enabled` |
| Chinese UI labels | All files | Search for `st.title`, `st.header`, `st.subheader`, `st.metric` |
| Page routing logic | `app.py:150-170` | `if/elif` routing based on `selected_page` string |
| **Auto-refresh setup** | `app.py:46-55` | `setup_auto_refresh()` - uses `streamlit-autorefresh` |
| **Trading status bar** | `app.py:100-120` | `show_trading_status()` - displays session info |
| **Real-time prices** | `pages/home.py:48-60` | `get_position_prices()` - uses cached quotes |

## CONVENTIONS

- **Page entry point**: Each page exports `show()` function as main entry
- **Session state pattern**: All pages use `get_trader()` to retrieve/create PaperTrader from `st.session_state.trader`
- **Chinese UI**: All labels, titles, buttons, and messages in Simplified Chinese (首页, 持仓, 信号, 绩效, 配置)
- **Wide layout**: `st.set_page_config(layout="wide")` in main app
- **Metrics display**: Use `st.metric()` for KPIs, `st.columns()` for layout, `st.dataframe()` for tables
- **Error handling**: Try-except with Chinese error messages via `st.error()` and `st.info()`
- **Page state**: Trader state persisted in SQLite (`data/quant.db`), loaded on first access via `trader.load_state()`
- **Navigation flow**: Sidebar → `show_sidebar()` returns page name → `main()` routes to page's `show()` function
- **Reset confirmation**: Two-step reset with `st.session_state.confirm_reset` flag for destructive actions

## Auto-Refresh (NEW)

```python
# Trading hours detection
TRADING_HOURS = [
    (time(9, 30), time(11, 30)),  # Morning session
    (time(13, 0), time(15, 0))    # Afternoon session
]

# Auto-refresh interval
AUTO_REFRESH_INTERVAL = 10  # seconds

# Toggle via checkbox
if st.checkbox("自动刷新", value=True):
    st.session_state.auto_refresh_enabled = True
```

### Session State Keys

| Key | Type | Purpose |
|-----|------|---------|
| `trader` | PaperTrader | Trading engine instance |
| `realtime_quotes` | Dict | Cached real-time quotes from AkShare |
| `quotes_update_time` | datetime | Last quote refresh timestamp |
| `auto_refresh_enabled` | bool | Auto-refresh toggle state |

## Dependencies

- `streamlit>=1.28.0` - UI framework
- `streamlit-autorefresh>=1.0.1` - Auto-refresh component
- `src.data.realtime_service` - Real-time quote fetching