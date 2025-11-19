import pandas as pd
import plotly.graph_objects as go
import pytest

from forexalt.analysis.trend_plot import (
    plot_cumulative_performance,
    plot_exchange_rate,
    plot_macro_group,
    plot_stationary_spread,
    plot_volatility,
)

# ---------------------------------------------------------
# Fixtures: small reproducible DataFrames for all tests
# ---------------------------------------------------------


@pytest.fixture
def df_fx():
    """Small FX test dataset."""
    return pd.DataFrame(
        {
            "date": pd.date_range("2024-01-01", periods=5, freq="D"),
            "EURUSD": [1.10, 1.15, 1.12, 1.20, 1.18],
            "GBPUSD": [1.25, 1.28, 1.27, 1.30, 1.29],
            "US_TY10": [4.0, 4.1, 4.05, 4.2, 4.15],
            "EU_TY10": [2.0, 2.1, 2.05, 2.2, 2.1],
            "CPI": [2.1, 2.2, 2.15, 2.3, 2.25],
            "GDP": [1.5, 1.55, 1.52, 1.6, 1.58],
        }
    )


# ---------------------------------------------------------
# Exchange rate plot
# ---------------------------------------------------------


class TestPlotExchangeRate:
    """
    Unit tests for plot_exchange_rate.

    Tests:
        - The function runs without raising exceptions.
        - Returned object is a Plotly Figure.
        - The chart contains at least the rate and its moving average.
        - The title includes the expected reference.
        - Missing column names raise a ValueError.
    """

    def test_valid_exchange_rate(self, df_fx):
        fig = plot_exchange_rate(df_fx, col="EURUSD", ma_window=3)

        assert isinstance(fig, go.Figure)
        assert len(fig.data) >= 2  # price + MA
        assert "Rate" in fig.layout.title.text

    def test_invalid_column(self, df_fx):
        with pytest.raises(ValueError, match="INVALID"):
            plot_exchange_rate(df_fx, col="INVALID")


# ---------------------------------------------------------
# Volatility plot
# ---------------------------------------------------------


class TestPlotVolatility:
    """
    Unit tests for plot_volatility.

    Tests:
        - The function executes correctly with valid data.
        - Returned object is a Plotly Figure.
        - The plot contains at least one line (volatility).
        - The title contains the word 'Volatility'.
        - Invalid column names raise a ValueError.
    """

    def test_valid_volatility(self, df_fx):
        fig = plot_volatility(df_fx, pair="EURUSD", window=3)

        assert isinstance(fig, go.Figure)
        assert len(fig.data) >= 1
        assert "Volatility" in fig.layout.title.text

    def test_invalid_column(self, df_fx):
        with pytest.raises(ValueError, match="INVALID"):
            plot_volatility(df_fx, pair="INVALID")


# ---------------------------------------------------------
# Cumulative performance plot
# ---------------------------------------------------------


class TestPlotCumulativePerformance:
    """
    Unit tests for plot_cumulative_performance.

    Tests:
        - Successful execution with valid data.
        - Returned object is a Plotly Figure.
        - The output contains the cumulative performance line.
        - Title includes 'Cumulative'.
        - Invalid column names raise a ValueError.
    """

    def test_valid_cumulative(self, df_fx):
        fig = plot_cumulative_performance(df_fx, pair="EURUSD")

        assert isinstance(fig, go.Figure)
        assert len(fig.data) >= 1
        assert "Cumulative" in fig.layout.title.text

    def test_invalid_column(self, df_fx):
        with pytest.raises(ValueError, match="INVALID"):
            plot_cumulative_performance(df_fx, pair="INVALID")


# ---------------------------------------------------------
# Macro group plot
# ---------------------------------------------------------


class TestPlotMacroGroup:
    """
    Unit tests for plot_macro_group.

    Tests:
        - Valid input produces a Plotly Figure.
        - The number of traces equals the number of indicators.
        - Title matches the provided argument.
        - Missing column names raise a ValueError.
    """

    def test_valid_macro_group(self, df_fx):
        cols = ["CPI", "GDP"]
        fig = plot_macro_group(df_fx, cols, title="Macro Indicators")

        assert isinstance(fig, go.Figure)
        assert len(fig.data) == len(cols)
        assert fig.layout.title.text == "Macro Indicators"

    def test_invalid_column(self, df_fx):
        with pytest.raises(ValueError, match="INVALID"):
            plot_macro_group(df_fx, ["CPI", "INVALID"], title="Test")


# ---------------------------------------------------------
# Stationary spread plot
# ---------------------------------------------------------


class TestPlotStationarySpread:
    """
    Unit tests for plot_stationary_spread.

    Tests:
        - The function executes correctly with valid yield columns.
        - Returned object is a Plotly Figure.
        - The chart includes stationary spread and moving average.
        - The title contains 'Yield Spread'.
        - Missing or invalid columns raise a ValueError.
    """

    def test_valid_spread(self, df_fx):
        fig = plot_stationary_spread(df_fx, us_col="US_TY10", eu_col="EU_TY10", ma_window=3)

        assert isinstance(fig, go.Figure)
        assert len(fig.data) >= 2  # spread + MA
        assert "Yield Spread" in fig.layout.title.text

    def test_invalid_column(self, df_fx):
        with pytest.raises(ValueError):
            plot_stationary_spread(df_fx, us_col="INVALID", eu_col="EU_TY10")
