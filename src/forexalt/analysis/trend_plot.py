# path: src/forexalt/analysis/plots.py
# ------------------------------------------------------------
# Create interactive Plotly visualizations for exchange rates,
# volatility, cumulative performance, and macroeconomic data.
# ------------------------------------------------------------

import pandas as pd
import plotly.graph_objects as go

# ----- global style settings -----
BRAND_GREEN = "#007F5F"
BACKGROUND = "#FFFFFF"
TEXT_COLOR = BRAND_GREEN

COMMON_LAYOUT = dict(
    template="simple_white",
    plot_bgcolor=BACKGROUND,
    paper_bgcolor=BACKGROUND,
    font=dict(color=TEXT_COLOR, size=14),
    hovermode="x unified",
    xaxis=dict(
        title="Date",
        rangeselector=dict(
            buttons=[
                dict(count=1, label="1M", step="month", stepmode="backward"),
                dict(count=3, label="3M", step="month", stepmode="backward"),
                dict(count=6, label="6M", step="month", stepmode="backward"),
                dict(count=1, label="1Y", step="year", stepmode="backward"),
                dict(step="all", label="ALL"),
            ]
        ),
        rangeslider=dict(visible=True),
        type="date",
        color=TEXT_COLOR,
    ),
    yaxis=dict(color=TEXT_COLOR),
)


# ----- exchange rate over time -----
def plot_exchange_rate(df: pd.DataFrame, col: str, ma_window: int = 30) -> go.Figure:
    """
    Create an interactive chart for an USD/X exchange rate.

    Args:
        df: DataFrame containing at least 'date' and the target column.
        col: Column name of the exchange rate (e.g., "EURUSD").
        ma_window: Window size for the moving average. Optional. Default is 30.

    Returns: 
        Plotly figure object with the exchange rate and moving average, including max/min annotations.
    """
    if col not in df.columns:
        raise ValueError(f"Column '{col}' not found in DataFrame.")

    df = df.copy().dropna(subset=[col])

    # moving average
    ma = df[col].rolling(window=ma_window, min_periods=1).mean()

    # max and min points
    max_idx = df[col].idxmax()
    min_idx = df[col].idxmin()

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df[col],
            mode="lines",
            name=f"{col}",
            line=dict(width=2, color=BRAND_GREEN),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=ma,
            mode="lines",
            name=f"{col} (MA {ma_window} days)",
            line=dict(width=2, dash="dot", color="gray"),
        )
    )

    # Max & Min annotations
    fig.add_trace(
        go.Scatter(
            x=[df.loc[max_idx, "date"]],
            y=[df.loc[max_idx, col]],
            mode="markers+text",
            text=["⬆️ Max"],
            textposition="top center",
            marker=dict(size=10, color="red"),
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[df.loc[min_idx, "date"]],
            y=[df.loc[min_idx, col]],
            mode="markers+text",
            text=["⬇️ Min"],
            textposition="bottom center",
            marker=dict(size=10, color="blue"),
            showlegend=False,
        )
    )

    fig.update_layout(title=f"{col} – Rate Evolution", yaxis_title="Exchange Rate", **COMMON_LAYOUT)
    return fig


# ----- rolling volatility -----
def plot_volatility(df: pd.DataFrame, pair: str = "EURUSD", window: int = 30) -> go.Figure:
    """
    Plot the rolling volatility of an Exchange Rate

    Args:
        df: DataFrame containing at least 'date' and the target column.
        col: Column name of the exchange rate (e.g., "EURUSD").
        ma_window: Window size for the moving average. Optional. Default is 30.

    Returns:
        Plotly figure object showing rolling volatility with max/min annotations.
    """
    if pair not in df.columns:
        raise ValueError(f"Column '{pair}' not found in DataFrame.")

    df = df.copy().dropna(subset=[pair])

    # volatility calculation
    df["volatility"] = df[pair].pct_change().rolling(window).std() * 100

    max_idx = df["volatility"].idxmax()
    min_idx = df["volatility"].idxmin()

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["volatility"],
            mode="lines",
            name="Volatility (%)",
            line=dict(color=BRAND_GREEN, width=2),
        )
    )

    # Max & Min annotations
    fig.add_trace(
        go.Scatter(
            x=[df.loc[max_idx, "date"]],
            y=[df.loc[max_idx, "volatility"]],
            mode="markers+text",
            text=["⬆️ Max"],
            textposition="top center",
            marker=dict(size=10, color="red"),
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[df.loc[min_idx, "date"]],
            y=[df.loc[min_idx, "volatility"]],
            mode="markers+text",
            text=["⬇️ Min"],
            textposition="bottom center",
            marker=dict(size=10, color="blue"),
            showlegend=False,
        )
    )

    fig.update_layout(
        title=f"Rolling Volatility ({pair})", yaxis_title="Volatility (%)", **COMMON_LAYOUT
    )
    return fig


# ----- cumulative performance -----
def plot_cumulative_performance(df: pd.DataFrame, pair: str = "EURUSD") -> go.Figure:
    """
    Plot the cumulative performance of a financial series over time.

    Args:
        df: DataFrame containing 'date' and the target column.
        pair: Column name representing the series to analyze. Optional. Default is "EURUSD".

    Returns:
        Plotly figure object showing cumulative performance with max/min annotations.
    """
    if pair not in df.columns:
        raise ValueError(f"Column '{pair}' not found in DataFrame.")

    df = df.copy().dropna(subset=[pair])

    # evolution 1 by 1
    df["ret"] = df[pair].pct_change()

    # performance calculation ( == cumulative return  )
    df["cumulative"] = (1 + df["ret"]).cumprod() - 1

    max_idx = df["cumulative"].idxmax()
    min_idx = df["cumulative"].idxmin()

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["cumulative"] * 100,
            mode="lines",
            name=f"Cumulative Performance {pair}",
            line=dict(width=2, color=BRAND_GREEN),
        )
    )
    fig.add_hline(y=0, line_dash="dot", line_color="gray")

    # Max & Min annotations
    fig.add_trace(
        go.Scatter(
            x=[df.loc[max_idx, "date"]],
            y=[df.loc[max_idx, "cumulative"] * 100],
            mode="markers+text",
            text=["⬆️ Max"],
            textposition="top center",
            marker=dict(size=10, color="red"),
            showlegend=False,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[df.loc[min_idx, "date"]],
            y=[df.loc[min_idx, "cumulative"] * 100],
            mode="markers+text",
            text=["⬇️ Min"],
            textposition="bottom center",
            marker=dict(size=10, color="blue"),
            showlegend=False,
        )
    )

    fig.update_layout(
        title=f"Cumulative Performance ({pair})",
        yaxis_title="Cumulative Return (%)",
        **COMMON_LAYOUT,
    )
    return fig


# ----- macroeconomic indicators group -----
def plot_macro_group(df: pd.DataFrame, cols: list[str], title: str) -> go.Figure:
    """
    Create an interactive chart for a group of macroeconomic indicators

    Args:
        df : DataFrame containing the macroeconomic indicators
        cols : List of indicators names to include in the plot
        title : Title of the chart,  group of economic variables (ex : inflation)

    Returns: 
        Plotly interactive line chart with multiple indicators, range selector, and styled layout.
    """
    # Ensure all columns exist
    for c in cols:
        if c not in df.columns:
            raise ValueError(f"Column '{c}' not found in DataFrame.")

    df_plot = df.copy()

    fig = go.Figure()
    for c in cols:
        fig.add_trace(
            go.Scatter(
                x=df_plot["date"],
                y=df_plot[c],
                mode="lines",
                name=c,
                line=dict(width=2, color=BRAND_GREEN),
            )
        )

    fig.update_layout(
        title=title,
        **COMMON_LAYOUT,
        legend=dict(bgcolor="rgba(0,0,0,0)", bordercolor="gray", borderwidth=1),
    )
    return fig


def plot_stationary_spread(
    df: pd.DataFrame,
    us_col: str = "US_TY10",
    eu_col: str = "EU_TY10",
    ma_window: int = 200,
) -> go.Figure:
    """
    Create an interactive Plotly chart showing the stationary spread of 10-year yields (US - EU).

    This function calculates the spread between US and EU 10Y yields, applies first differencing
    to make it stationary, and overlays a long-term moving average for visual trend analysis.

    Args:
        df: DataFrame containing 'date' plus US and EU 10Y yield columns.
        us_col: Column name for US 10Y yields. Optional. Default is "US_TY10".
        eu_col: Column name for EU 10Y yields. Optional. Default is "EU_TY10".
        ma_window: Rolling window size (in days) for the moving average. Optional. Default is 200.

    Returns:
        Plotly Figure object showing the stationary yield spread and its moving average.
    """
    if us_col not in df.columns or eu_col not in df.columns:
        raise ValueError(f"Columns '{us_col}' and/or '{eu_col}' not found in DataFrame.")

    df = df.copy().dropna(subset=[us_col, eu_col])

    # Calculate the 10Y yield spread (US - EU)
    df["diff_yield_10y"] = df[us_col] - df[eu_col]

    # First difference to make the series stationary
    df["diff_yield_10y_stationary"] = df["diff_yield_10y"].diff()

    # Moving average
    df["ma"] = df["diff_yield_10y_stationary"].rolling(window=ma_window, min_periods=1).mean()

    # Create Plotly figure
    fig = go.Figure()

    # Stationary spread
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["diff_yield_10y_stationary"],
            mode="lines",
            name="Stationary diff_yield_10Y",
            line=dict(width=1.5, color=BRAND_GREEN),
        )
    )

    # Moving average line
    fig.add_trace(
        go.Scatter(
            x=df["date"],
            y=df["ma"],
            mode="lines",
            name=f"Moving Average {ma_window} days",
            line=dict(width=2, dash="dash", color="red"),
        )
    )

    # Horizontal zero line
    fig.add_hline(
        y=0,
        line=dict(color="gray", width=1, dash="dot"),
        annotation_text="0 level",
        annotation_position="top left",
    )

    # Layout
    fig.update_layout(title="Stationary 10-Year Yield Spread (US - EU)", **COMMON_LAYOUT)
    return fig
