import pytest
import pandas as pd
import matplotlib.pyplot as plt
from src.analysis.correlation import (
    heatmap_correlation_exchange_vs_indicators,
    heatmap_correlation_exchange_rates
)

df = pd.read_csv("data/processed/data_for_model.csv")

def test_heatmap_correlation_exchange_vs_indicators():
    fig = heatmap_correlation_exchange_vs_indicators(
        df,
        exchange_rates=["EURUSD", "GBPUSD"],
        indicators=["CPI", "GDP"],
        title="Test Heatmap Exchange vs Indicators"
    )
    assert isinstance(fig, plt.Figure)
    ax = fig.axes[0]
    assert ax.get_title() == "Test Heatmap Exchange vs Indicators"

def test_heatmap_correlation_exchange_vs_indicators_missing_col():
    with pytest.raises(ValueError):
        heatmap_correlation_exchange_vs_indicators(
            df,
            exchange_rates=["EURUSD", "INVALID_COLUMN"],
            indicators=["CPI", "GDP"]
        )


def test_heatmap_correlation_exchange_rates():
    fig = heatmap_correlation_exchange_rates(
        df,
        exchange_rates=["EURUSD", "GBPUSD"],
        title="Test Heatmap Exchange Rates"
    )
    assert isinstance(fig, plt.Figure)
    ax = fig.axes[0]
    assert ax.get_title() == "Test Heatmap Exchange Rates"

def test_heatmap_correlation_exchange_rates_missing_col():
    with pytest.raises(ValueError):
        heatmap_correlation_exchange_rates(
            df,
            exchange_rates=["EURUSD", "INVALID_COLUMN"]
        )
