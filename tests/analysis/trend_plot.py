import pandas as pd
import plotly.graph_objects as go
import pytest

from src.analysis.trend_plot import (
    plot_cumulative_performance,
    plot_exchange_rate,
    plot_macro_group,
    plot_stationary_spread,
    plot_volatility,
)

df = pd.read_csv("data/processed/data_for_model.csv")


def test_plot_exchange_rate():
    fig = plot_exchange_rate(df, col="EURUSD", ma_window=5)
    assert isinstance(fig, go.Figure)
    assert len(fig.data) >= 2
    assert "EURUSD" in fig.layout.title.text


def test_plot_exchange_rate_invalid_col():
    with pytest.raises(ValueError):
        plot_exchange_rate(df, col="INVALID_COLUMN")


def test_plot_volatility():
    fig = plot_volatility(df, pair="EURUSD", window=10)
    assert isinstance(fig, go.Figure)
    assert "Volatility" in fig.layout.title.text


def test_plot_cumulative_performance():
    fig = plot_cumulative_performance(df, pair="EURUSD")
    assert isinstance(fig, go.Figure)
    assert "Cumulative" in fig.layout.title.text


def test_plot_macro_group():
    cols = ["CPI", "GDP"]
    fig = plot_macro_group(df, cols, title="Macro Indicators")
    assert isinstance(fig, go.Figure)
    assert len(fig.data) == len(cols)
    assert fig.layout.title.text == "Macro Indicators"


def test_plot_macro_group_invalid_col():
    with pytest.raises(ValueError):
        plot_macro_group(df, ["CPI", "INVALID"], title="Erreur attendue")


def test_plot_stationary_spread():
    fig = plot_stationary_spread(df, us_col="US_TY10", eu_col="EU_TY10", ma_window=50)
    assert isinstance(fig, go.Figure)
    assert "Stationary spread" in fig.layout.title.text


def test_plot_stationary_spread_invalid_col():
    with pytest.raises(ValueError):
        plot_stationary_spread(df, us_col="INVALID", eu_col="EU_TY10")
