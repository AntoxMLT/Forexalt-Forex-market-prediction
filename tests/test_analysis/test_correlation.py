import matplotlib.pyplot as plt
import pandas as pd
import pytest

from src.forexalt.analysis.correlation import (
    heatmap_correlation_exchange_rates,
    heatmap_correlation_exchange_vs_indicators,
)


@pytest.fixture
def df_sample():
    return pd.DataFrame(
        {
            "EURUSD": [1.1, 1.2, 1.3],
            "GBPUSD": [1.3, 1.25, 1.28],
            "CPI": [2.1, 2.2, 2.0],
            "GDP": [1.5, 1.6, 1.7],
        }
    )


class TestHeatmapExchangeVsIndicators:
    """
    Unit tests for heatmap_correlation_exchange_vs_indicators.

    Tests:
        - The function runs without raising exceptions.
        - The returned object is a Matplotlib Figure.
        - Axis labels and title match the provided arguments.
        - The heatmap has correct rows (exchange rates) and columns (indicators).
        - The expected number of annotation texts is rendered.
        - NaN values do not break the plot.
        - Missing columns raise a ValueError.
    """

    def test_valid(self, df_sample):
        fig = heatmap_correlation_exchange_vs_indicators(
            df_sample,
            exchange_rates=["EURUSD", "GBPUSD"],
            indicators=["CPI", "GDP"],
            title="Test Heatmap Exchange vs Indicators",
        )
        assert isinstance(fig, plt.Figure)

        ax = fig.axes[0]
        assert ax.get_title() == "Test Heatmap Exchange vs Indicators"
        assert ax.get_xlabel() == "Economic Indicators"
        assert ax.get_ylabel() == "Exchange Rates"

    def test_missing_column(self, df_sample):
        with pytest.raises(ValueError):
            heatmap_correlation_exchange_vs_indicators(
                df_sample,
                exchange_rates=["EURUSD", "INVALID"],
                indicators=["CPI", "GDP"],
            )

    def test_matrix_shape(self, df_sample):
        exchange = ["EURUSD", "GBPUSD"]
        indicators = ["CPI", "GDP"]

        fig = heatmap_correlation_exchange_vs_indicators(df_sample, exchange, indicators)
        ax = fig.axes[0]

        assert [t.get_text() for t in ax.get_yticklabels()] == exchange
        assert [t.get_text() for t in ax.get_xticklabels()] == indicators

    def test_annotation_count(self, df_sample):
        fig = heatmap_correlation_exchange_vs_indicators(
            df_sample,
            exchange_rates=["EURUSD", "GBPUSD"],
            indicators=["CPI", "GDP"],
        )
        ax = fig.axes[0]

        assert len(ax.texts) == 4  # 2 × 2 heatmap

    def test_nan_handling(self, df_sample):
        df_sample.loc[0, "CPI"] = None
        fig = heatmap_correlation_exchange_vs_indicators(
            df_sample,
            ["EURUSD", "GBPUSD"],
            ["CPI", "GDP"],
        )
        assert isinstance(fig, plt.Figure)

    def test_single_column(self, df_sample):
        fig = heatmap_correlation_exchange_vs_indicators(
            df_sample,
            exchange_rates=["EURUSD"],
            indicators=["CPI"],
        )
        assert isinstance(fig, plt.Figure)


class TestHeatmapExchangeRates:
    """
    Unit tests for heatmap_correlation_exchange_rates.

    Tests:
        - The function returns a Matplotlib Figure.
        - Title and axis labels match expected values.
        - Tick labels match the provided exchange rates.
        - The annotation count matches the expected grid size.
        - NaN values do not raise errors.
        - Missing columns raise a ValueError.
    """

    def test_valid(self, df_sample):
        fig = heatmap_correlation_exchange_rates(
            df_sample,
            exchange_rates=["EURUSD", "GBPUSD"],
            title="Test Heatmap Exchange Rates",
        )
        assert isinstance(fig, plt.Figure)

        ax = fig.axes[0]
        assert ax.get_title() == "Test Heatmap Exchange Rates"
        assert ax.get_xlabel() == "Exchange Rates"
        assert ax.get_ylabel() == "Exchange Rates"

    def test_missing_column(self, df_sample):
        with pytest.raises(ValueError):
            heatmap_correlation_exchange_rates(
                df_sample,
                exchange_rates=["EURUSD", "INVALID"],
            )

    def test_matrix_shape(self, df_sample):
        ex = ["EURUSD", "GBPUSD"]
        fig = heatmap_correlation_exchange_rates(df_sample, ex)
        ax = fig.axes[0]

        assert [t.get_text() for t in ax.get_yticklabels()] == ex
        assert [t.get_text() for t in ax.get_xticklabels()] == ex

    def test_annotation_count(self, df_sample):
        fig = heatmap_correlation_exchange_rates(
            df_sample,
            exchange_rates=["EURUSD", "GBPUSD"],
        )
        ax = fig.axes[0]

        assert len(ax.texts) == 4  # 2x2 grid

    def test_nan_handling(self, df_sample):
        df_sample.loc[1, "GBPUSD"] = None
        fig = heatmap_correlation_exchange_rates(
            df_sample,
            exchange_rates=["EURUSD", "GBPUSD"],
        )
        assert isinstance(fig, plt.Figure)

    def test_single_column(self, df_sample):
        fig = heatmap_correlation_exchange_rates(df_sample, ["EURUSD"])
        assert isinstance(fig, plt.Figure)