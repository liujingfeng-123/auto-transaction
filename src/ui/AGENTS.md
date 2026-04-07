# UI Module Knowledge Base

**Generated:** 2026-04-07
**Domain:** Streamlit web interface for A-share quantitative trading system

## OVERVIEW

Streamlit-based web UI with Chinese labels, managing PaperTrader state through session_state, featuring a sidebar-driven page routing system for portfolio monitoring and trading simulation.

## STRUCTURE

```
src/ui/
├── __init__.py           # Module marker
├── sidebar.py            # Navigation sidebar with quick stats
└── pages/
    ├── __init__.py       # Pages module marker
    ├── home.py           # Dashboard overview (资金概况, 绩效概览)
    ├── positions.py      # Position management & trading (持仓管理)
    ├── signals.py        # Strategy signals & stock pool (信号推荐)
    ├── performance.py    # Charts & performance metrics (绩效分析)
    └── config.py         # Configuration editor (配置编辑)
```

## WHERE TO LOOK

| Task | Location | Notes |
|------|----------|-------|
| Add new page | `pages/` + `app.py:124-134` | Create `show()` function, add route in main app |
| Modify navigation | `sidebar.py:31-36` | `st.radio()` options array with Chinese labels |
| Change trader instance | `pages/*.py:24-45` | All pages use `get_trader()` pattern |
| Session state keys | `app.py:33-60` | `trader`, `last_update`, `page_history`, `confirm_reset` |
| Chinese UI labels | All files | Search for `st.title`, `st.header`, `st.subheader`, `st.metric` |
| Page routing logic | `app.py:124-142` | `if/elif` routing based on `selected_page` string |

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