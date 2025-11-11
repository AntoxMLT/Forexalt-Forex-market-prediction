import pandas as pd
import pytest

from src.analysis.stat_summary import analyze_variable, calculate_drawdown

df = pd.read_csv("data/processed/data_for_model.csv")


def test_calculate_drawdown():
    series = df["EURUSD"]
    drawdown, max_dd = calculate_drawdown(series)

    assert isinstance(drawdown, pd.Series)
    assert isinstance(max_dd, float)
    assert max_dd <= 0
    assert drawdown.iloc[0] == 0


def test_calculate_drawdown_constant_series():
    series = pd.Series([1, 1, 1, 1])
    drawdown, max_dd = calculate_drawdown(series)
    assert all(drawdown == 0)
    assert max_dd == 0


def test_analyze_variable_basic():
    stats = analyze_variable(df, col="EURUSD", window=3)
    assert isinstance(stats, dict)
    expected_keys = [
        "Analyzed Variable",
        "Highest Value",
        "Date of Highest Value",
        "Lowest Value",
        "Date of Lowest Value",
        "Current Moving Average",
        "Recent Volatility (%)",
        "Maximum Drawdown (%)",
        "Total Change (%)",
        "Window (days)",
        "Visible Period (days)",
    ]
    for key in expected_keys:
        assert key in stats

    assert stats["Analyzed Variable"] == "EURUSD"
    assert isinstance(stats["Highest Value"], float)
    assert isinstance(stats["Current Moving Average"], float)
    assert isinstance(stats["Maximum Drawdown (%)"], float)


def test_analyze_variable_visible_days():
    stats = analyze_variable(df, col="EURUSD", window=3, visible_days=10)
    assert isinstance(stats, dict)
    assert stats["Visible Period (days)"] == 10


def test_analyze_variable_missing_column():
    with pytest.raises(ValueError):
        analyze_variable(df, col="INVALID_COLUMN")
