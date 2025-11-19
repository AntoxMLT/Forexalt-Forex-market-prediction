# path: src/forexalt/analysis/heatmaps.py
# ---------------------------------------------------------
# Generate heatmaps to visualize correlation relationships
# between foreign exchange rates and economic indicators.
# ---------------------------------------------------------

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from matplotlib.figure import Figure


def heatmap_correlation_exchange_vs_indicators(
    df: pd.DataFrame,
    exchange_rates: list[str],
    indicators: list[str],
    title: str = "Exchange Rate vs Economic Indicators Correlation",
) -> Figure:
    """
    Create a heatmap showing correlation between exchange rates and indicators.

    Args:
        df: Dataset containing both exchange rate and indicator columns.
        exchange_rates: List of exchange rate column names.
        indicators: List of economic indicator column names.
        title: Title for the heatmap.

    Returns:
        A Matplotlib Figure containing the heatmap.

    Raises:
        ValueError: If any requested columns are missing.
    """
    # Validate column existence
    missing_cols = [col for col in (exchange_rates + indicators) if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Columns not found in the DataFrame: {missing_cols}")

    # Compute correlation matrix
    corr = df[exchange_rates + indicators].corr(method="pearson")
    corr = corr.loc[exchange_rates, indicators]

    # Create heatmap figure
    fig, ax = plt.subplots(figsize=(10, len(exchange_rates) * 0.6 + 3))
    cmap = sns.diverging_palette(10, 120, as_cmap=True)
    sns.heatmap(
        corr,
        annot=True,
        fmt=".2f",
        cmap=cmap,
        center=0,
        cbar=True,
        linewidths=0.5,
        vmin=-1,
        vmax=1,
        ax=ax,
    )

    # Labels and layout
    ax.set_title(title, fontsize=14, fontweight="bold", pad=15)
    ax.set_xlabel("Economic Indicators")
    ax.set_ylabel("Exchange Rates")
    fig.tight_layout()

    return fig


def heatmap_correlation_exchange_rates(
    df: pd.DataFrame,
    exchange_rates: list[str],
    title: str = "Correlation Between Exchange Rates",
) -> Figure:
    """
    Compute and create a heatmap showing the correlation between multiple
    exchange rate variables.

    Args:
        df: Dataset containing exchange rate columns.
        exchange_rates: List of exchange rate column names.
        title: Title for the heatmap.

    Returns:
        A Matplotlib Figure containing the heatmap.

    Raises:
        ValueError: If any requested exchange rate column is missing.
    """
    # Validate column existence
    missing_cols = [col for col in exchange_rates if col not in df.columns]
    if missing_cols:
        raise ValueError(f"Columns not found in the DataFrame: {missing_cols}")

    # Compute correlation matrix
    corr = df[exchange_rates].corr(method="pearson")

    # Create heatmap figure
    fig, ax = plt.subplots(figsize=(8, 6))
    cmap = sns.diverging_palette(10, 120, as_cmap=True)
    sns.heatmap(
        corr,
        annot=True,
        fmt=".2f",
        cmap=cmap,
        center=0,
        cbar=True,
        linewidths=0.5,
        vmin=-1,
        vmax=1,
        ax=ax,
    )

    # Labels and layout
    ax.set_title(title, fontsize=14, fontweight="bold", pad=15)
    ax.set_xlabel("Exchange Rates")
    ax.set_ylabel("Exchange Rates")
    fig.tight_layout()

    return fig
