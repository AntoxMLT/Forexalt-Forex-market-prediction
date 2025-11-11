# path: src/forexalt/analysis/heatmaps.py
# ============================================================
# Generate heatmaps to visualize correlation relationships
# between foreign exchange rates and economic indicators.
# ============================================================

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
    Compute and create a heatmap showing the correlation between exchange rates
    and selected economic indicators.

    Parameters
    ----------
    df : pd.DataFrame
        Dataset containing both exchange rate and economic indicator columns.
    exchange_rates : list[str]
        List of column names representing exchange rates (target variables).
    indicators : list[str]
        List of column names representing economic indicators.
    title : str, optional
        Custom title for the heatmap. Default is
        "Exchange Rate vs Economic Indicators Correlation".

    Returns
    -------
        - fig : Matplotlib Figure object containing the heatmap.

    Raises
    ------
    ValueError
        If any column listed in `exchange_rates` or `indicators`
        is missing from the DataFrame.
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

    Parameters
    ----------
    df : pd.DataFrame
        Dataset containing exchange rate columns.
    exchange_rates : list[str]
        List of column names representing exchange rates.
    title : str, optional
        Custom title for the heatmap. Default is "Correlation Between Exchange Rates".

    Returns
    -------
        - fig : Matplotlib Figure object containing the heatmap.

    Raises
    ------
    ValueError
        If any column listed in `exchange_rates` is missing from the DataFrame.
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
