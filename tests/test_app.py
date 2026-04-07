"""
Tests for Streamlit web interface components.

This module tests:
- UI module imports and structure
- Page component existence
- Sidebar navigation
- Session state initialization
"""

import pytest
from datetime import date
from unittest.mock import MagicMock, patch
import pandas as pd


class TestUIImports:
    """Test UI module imports and structure."""
    
    def test_ui_module_imports(self):
        """Test that all UI modules can be imported."""
        from src.ui import (
            show_sidebar,
            home,
            positions,
            signals,
            performance,
            config,
        )
        
        assert show_sidebar is not None
        assert home is not None
        assert positions is not None
        assert signals is not None
        assert performance is not None
        assert config is not None
    
    def test_pages_module_imports(self):
        """Test that all page modules can be imported."""
        from src.ui.pages import (
            show_home,
            show_positions,
            show_signals,
            show_performance,
            show_config,
        )
        
        assert show_home is not None
        assert show_positions is not None
        assert show_signals is not None
        assert show_performance is not None
        assert show_config is not None
    
    def test_sidebar_module_exists(self):
        """Test that sidebar module exists."""
        from src.ui.sidebar import show_sidebar
        
        assert callable(show_sidebar)


class TestPageComponents:
    """Test page component structure."""
    
    def test_home_page_has_show_function(self):
        """Test that home page has show function."""
        from src.ui.pages.home import show
        
        assert callable(show)
    
    def test_positions_page_has_show_function(self):
        """Test that positions page has show function."""
        from src.ui.pages.positions import show
        
        assert callable(show)
    
    def test_signals_page_has_show_function(self):
        """Test that signals page has show function."""
        from src.ui.pages.signals import show
        
        assert callable(show)
    
    def test_performance_page_has_show_function(self):
        """Test that performance page has show function."""
        from src.ui.pages.performance import show
        
        assert callable(show)
    
    def test_config_page_has_show_function(self):
        """Test that config page has show function."""
        from src.ui.pages.config import show
        
        assert callable(show)


class TestHomePageHelpers:
    """Test home page helper functions."""
    
    def test_get_trader_returns_paper_trader(self):
        """Test that get_trader returns PaperTrader instance."""
        from src.ui.pages.home import get_trader
        from src.trading.paper_trader import PaperTrader
        
        # Create mock session state
        with patch('streamlit.session_state', {}) as mock_state:
            trader = PaperTrader(initial_capital=5000.0, db_path="data/quant.db")
            mock_state['trader'] = trader
            
            result = get_trader()
            
            assert isinstance(result, PaperTrader)


class TestPositionsPageHelpers:
    """Test positions page helper functions."""
    
    def test_get_trader_returns_paper_trader(self):
        """Test that get_trader returns PaperTrader instance."""
        from src.ui.pages.positions import get_trader
        from src.trading.paper_trader import PaperTrader
        
        # Create mock session state
        with patch('streamlit.session_state', {}) as mock_state:
            trader = PaperTrader(initial_capital=5000.0, db_path="data/quant.db")
            mock_state['trader'] = trader
            
            result = get_trader()
            
            assert isinstance(result, PaperTrader)


class TestSignalsPageHelpers:
    """Test signals page helper functions."""
    
    def test_get_trader_returns_paper_trader(self):
        """Test that get_trader returns PaperTrader instance."""
        from src.ui.pages.signals import get_trader
        from src.trading.paper_trader import PaperTrader
        
        # Create mock session state
        with patch('streamlit.session_state', {}) as mock_state:
            trader = PaperTrader(initial_capital=5000.0, db_path="data/quant.db")
            mock_state['trader'] = trader
            
            result = get_trader()
            
            assert isinstance(result, PaperTrader)
    
    def test_generate_mock_stock_pool_returns_dataframe(self):
        """Test that generate_mock_stock_pool returns DataFrame."""
        from src.ui.pages.signals import generate_mock_stock_pool
        
        result = generate_mock_stock_pool()
        
        assert isinstance(result, pd.DataFrame)
        assert len(result) > 0
        assert 'symbol' in result.columns
        assert 'signal' in result.columns


class TestPerformancePageHelpers:
    """Test performance page helper functions."""
    
    def test_get_trader_returns_paper_trader(self):
        """Test that get_trader returns PaperTrader instance."""
        from src.ui.pages.performance import get_trader
        from src.trading.paper_trader import PaperTrader
        
        # Create mock session state
        with patch('streamlit.session_state', {}) as mock_state:
            trader = PaperTrader(initial_capital=5000.0, db_path="data/quant.db")
            mock_state['trader'] = trader
            
            result = get_trader()
            
            assert isinstance(result, PaperTrader)
    
    def test_generate_mock_performance_data_returns_dict(self):
        """Test that generate_mock_performance_data returns dict with required keys."""
        from src.ui.pages.performance import generate_mock_performance_data
        
        result = generate_mock_performance_data(5000.0)
        
        assert isinstance(result, dict)
        assert 'portfolio_values' in result
        assert 'dates' in result
        assert 'trades' in result
        assert len(result['portfolio_values']) > 0
        assert len(result['dates']) > 0


class TestConfigPageHelpers:
    """Test config page helper functions."""
    
    def test_get_trader_returns_paper_trader(self):
        """Test that get_trader returns PaperTrader instance."""
        from src.ui.pages.config import get_trader
        from src.trading.paper_trader import PaperTrader
        
        # Create mock session state
        with patch('streamlit.session_state', {}) as mock_state:
            trader = PaperTrader(initial_capital=5000.0, db_path="data/quant.db")
            mock_state['trader'] = trader
            
            result = get_trader()
            
            assert isinstance(result, PaperTrader)
    
    def test_save_settings_to_file(self):
        """Test that save_settings_to_file works."""
        from src.ui.pages.config import save_settings_to_file
        from config.settings import Settings
        from pathlib import Path
        import tempfile
        
        # Create temporary directory
        with tempfile.TemporaryDirectory() as tmpdir:
            path = f"{tmpdir}/test_settings.json"
            
            settings = Settings()
            result = save_settings_to_file(settings, path)
            
            assert result == True
            assert Path(path).exists()
    
    def test_load_settings_from_file(self):
        """Test that load_settings_from_file works."""
        from src.ui.pages.config import load_settings_from_file, save_settings_to_file
        from config.settings import Settings
        from pathlib import Path
        import tempfile
        
        # Create temporary directory
        with tempfile.TemporaryDirectory() as tmpdir:
            path = f"{tmpdir}/test_settings.json"
            
            # Save first
            settings = Settings()
            save_settings_to_file(settings, path)
            
            # Then load
            loaded = load_settings_from_file(path)
            
            assert loaded is not None
            assert isinstance(loaded, Settings)


class TestAppModule:
    """Test main app module."""
    
    def test_app_module_imports(self):
        """Test that app module can be imported."""
        # Import app module (Streamlit context required for full import)
        # Just check the module structure exists
        from pathlib import Path
        
        app_path = Path("app.py")
        assert app_path.exists()
        
        # Read and check basic structure
        content = app_path.read_text(encoding='utf-8')
        assert 'def main()' in content
        assert 'def initialize_session_state()' in content
        assert 'streamlit run app.py' in content
    
    def test_app_has_required_imports(self):
        """Test that app module has required imports."""
        from pathlib import Path
        
        app_path = Path("app.py")
        content = app_path.read_text(encoding='utf-8')
        
        assert 'from config.settings import get_settings' in content
        assert 'from src.ui.sidebar import show_sidebar' in content
        assert 'from src.ui.pages import' in content


class TestUIIntegration:
    """Test UI integration with trading system."""
    
    def test_trader_integration_in_pages(self):
        """Test that all pages properly integrate with PaperTrader."""
        from src.ui.pages.home import get_trader as home_get_trader
        from src.ui.pages.positions import get_trader as pos_get_trader
        from src.ui.pages.signals import get_trader as sig_get_trader
        from src.ui.pages.performance import get_trader as perf_get_trader
        from src.ui.pages.config import get_trader as cfg_get_trader
        
        # All should return PaperTrader
        from src.trading.paper_trader import PaperTrader
        
        with patch('streamlit.session_state', {}) as mock_state:
            trader = PaperTrader(initial_capital=5000.0)
            mock_state['trader'] = trader
            
            # All get_trader functions should return the same trader
            assert home_get_trader() == trader
            assert pos_get_trader() == trader
            assert sig_get_trader() == trader
            assert perf_get_trader() == trader
            assert cfg_get_trader() == trader
    
    def test_settings_integration_in_pages(self):
        """Test that pages properly integrate with Settings."""
        from config.settings import get_settings
        
        settings = get_settings()
        
        # Settings should have all required configuration sections
        assert hasattr(settings, 'strategy')
        assert hasattr(settings, 'risk')
        assert hasattr(settings, 'capital')
        assert hasattr(settings, 'data')
        assert hasattr(settings, 'ui')