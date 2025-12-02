from unittest.mock import patch

import pandas as pd
import pytest

from forexalt.analysis.stat_summary import analyze_variable, calculate_drawdown


@pytest.fixture
def df_sample():
    """Simple fixture DataFrame for testing analyze_variable and drawdown."""
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=5, freq="D"),
            "EURUSD": [1.10, 1.15, 1.12, 1.20, 1.18],
            "GBPUSD": [1.30, 1.32, 1.31, 1.35, 1.33],
        }
    )


class TestCalculateDrawdown:
    """
    Unit tests for the calculate_drawdown function.

    Tests:
        - Drawdown series shape and type.
        - Maximum drawdown negativity.
        - Zero drawdown on a constant series.
    """

    def test_calculate_drawdown(self, df_sample):
        series = df_sample["EURUSD"]
        drawdown, max_dd = calculate_drawdown(series)

        expected_dd_at_drop = ((1.12 / 1.15) - 1) * 100

        assert isinstance(drawdown, pd.Series)
        assert len(drawdown) == len(series)
        assert drawdown.index.equals(series.index)
        assert isinstance(max_dd, float)
        assert max_dd == pytest.approx(expected_dd_at_drop)
        assert drawdown.iloc[0] == 0
        assert drawdown.iloc[2] == pytest.approx(expected_dd_at_drop)

    def test_calculate_drawdown_constant_series(self):
        series = pd.Series([1, 1, 1, 1])
        drawdown, max_dd = calculate_drawdown(series)

        assert all(drawdown == 0)
        assert max_dd == 0
        assert len(drawdown) == 4


class TestAnalyzeVariable:
    """
    Unit tests for analyze_variable.

    Tests:
        - Output is a dict with expected keys.
        - Numeric values have correct types.
        - visible_days parameter modifies output.
        - Missing column raises ValueError.
    """

    def test_analyze_variable_basic(self, df_sample):
        stats = analyze_variable(df_sample, col="EURUSD", window=3)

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

        expected_ma = round((1.12 + 1.20 + 1.18) / 3, 2)
        expected_change_pct = round(((1.18 - 1.10) / 1.10) * 100, 2)

        assert stats["Analyzed Variable"] == "EURUSD"
        assert stats["Highest Value"] == 1.20
        assert stats["Lowest Value"] == 1.10
        assert stats["Current Moving Average"] == expected_ma
        assert stats["Total Change (%)"] == expected_change_pct
        assert isinstance(stats["Maximum Drawdown (%)"], float)
        assert stats["Window (days)"] == 3

    @patch("pandas.Timestamp.today")
    def test_analyze_variable_visible_days(self, mock_today, df_sample):
        mock_today.return_value = pd.Timestamp("2024-01-06")
        stats = analyze_variable(df_sample, col="EURUSD", window=3, visible_days=2)
        assert stats["Visible Period (days)"] == 2
        assert stats["Analyzed Variable"] == "EURUSD"

    def test_analyze_variable_missing_column(self, df_sample):
        with pytest.raises(ValueError):
            analyze_variable(df_sample, col="INVALID_COLUMN")
