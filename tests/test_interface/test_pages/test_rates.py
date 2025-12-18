import pytest
import pandas as pd
import datetime
from unittest.mock import MagicMock

from forexalt.interface.pages import rates as rates_module
from forexalt.interface.pages.rates import render_rates

class StreamlitStub:
    """
    A simple class to mimic Streamlit's behavior 
    """
    def __init__(self):
        self.session_state = {}
        self.query_params = {} 
        
        self.warning = MagicMock()
        self.info = MagicMock()
        self.markdown = MagicMock()
        self.plotly_chart = MagicMock()

    def experimental_get_query_params(self):
        return {}

    def date_input(self, label, value, **kwargs):
        return value

    def columns(self, count):
        cols = []
        for _ in range(count):
            mock_col = MagicMock()
            mock_col.__enter__.return_value = mock_col
            mock_col.__exit__.return_value = None
            cols.append(mock_col)
        return cols

@pytest.fixture
def sample_data():
    dates = pd.date_range(start="2023-01-01", periods=5, freq="D")
    return pd.DataFrame({
        "date": dates,
        "EURUSD": [1.05, 1.06, 1.07, 1.06, 1.05],
        "US_u": [3.5] * 5,
        "US_TY10": [4.0] * 5,
        "EU_TY10": [2.5] * 5
    })

@pytest.fixture(autouse=True)

def mock_environment(monkeypatch):
    """
    Replaces the 'streamlit' module within the target file with our 
    safe StreamlitStub. This completely isolates the test logic.
    """
    stub = StreamlitStub()
    
    monkeypatch.setattr(rates_module, "st", stub)
    
    monkeypatch.setattr(rates_module, "plot_exchange_rate", MagicMock())
    monkeypatch.setattr(rates_module, "plot_macro_group", MagicMock())
    monkeypatch.setattr(rates_module, "plot_stationary_spread", MagicMock())
    monkeypatch.setattr(rates_module, "register_figure", MagicMock())
    
    return stub
class TestRates:
    """
    Test suite for the 'rates' function
    """
def test_render_rates_empty(sample_data, mock_environment):
    """
    Verifies that providing an empty DataFrame triggers a warning.
    """
    render_rates(pd.DataFrame())
    assert mock_environment.warning.called

def test_render_rates_full_run(sample_data, mock_environment):
    """
    Verifies the happy path: all charts are generated and displayed.
    """
    render_rates(sample_data)
    
    # Check logic calls
    assert rates_module.plot_exchange_rate.called
    assert rates_module.plot_macro_group.called
    
    # Check UI calls on our stub
    assert mock_environment.plotly_chart.call_count == 3
    
    # Check registration
    calls = [args.kwargs['fig_id'] for args in rates_module.register_figure.call_args_list]
    assert "rates_eurusd" in calls

def test_render_rates_partial(sample_data, mock_environment):
    """
    Verifies that missing macro data is handled gracefully (no crash).
    """
    df_partial = sample_data.copy()
    df_partial["US_u"] = None 
    
    render_rates(df_partial)
    
    
    assert rates_module.plot_exchange_rate.called
    assert mock_environment.info.call_count >= 1

def test_render_rates_date_update(sample_data, mock_environment):
    """
    Verifies that date selection updates the session state.
    """
    # Define a target date as a datetime.date object 
    target_date = datetime.date(2023, 1, 5)
    
    mock_environment.date_input = lambda label, value, **k: target_date
    
    render_rates(sample_data)
    
    assert "rates_period" in mock_environment.session_state
    
    saved_start = mock_environment.session_state["rates_period"][0]
    assert saved_start == pd.Timestamp(target_date)