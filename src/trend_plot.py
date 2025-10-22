import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

def plot_exchange_rate(df: pd.DataFrame, col: str, ma_window: int = 30):
    """
    Create an interactive chart for an USD/X exchange rate.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame containing the exchange rate time series.
    col : str
        Column name of the exchange rate (e.g., 'DEXUSEU').
    ma_window : int, optional
        Moving average window size, by default 30.

    Returns
    -------
    go.Figure
        A Plotly interactive line chart with a date range selector and moving average.
    """
    if col not in df.columns:
        raise ValueError(f"Column '{col}' not found in DataFrame.")

    df_plot = df[[col]].copy()

    fig = go.Figure()

    # Actual series
    fig.add_trace(go.Scatter(
        x=df_plot.index,
        y=df_plot[col],
        mode='lines',
        name=f"{col} Actual",
        line=dict(width=2, color='#00BFFF')
    ))

    # Moving average
    ma = df_plot[col].rolling(window=ma_window, min_periods=1).mean()
    fig.add_trace(go.Scatter(
        x=df_plot.index,
        y=ma,
        mode='lines',
        name=f"{col} (MA {ma_window}d)",
        line=dict(width=3, dash='dot', color='#FF1493')
    ))
#Aesthetics and duration options
    fig.update_layout(
        title=f"{col} Exchange Rate Over Time",
        template="plotly_dark",
        xaxis=dict(
            title="Date",
            rangeselector=dict(
                buttons=list([
                    dict(count=1, label="1M", step="month", stepmode="backward"),
                    dict(count=6, label="6M", step="month", stepmode="backward"),
                    dict(count=1, label="1Y", step="year", stepmode="backward"),
                    dict(count=5, label="5Y", step="year", stepmode="backward"),
                    dict(step="all", label="All")
                ])
            ),
            rangeslider=dict(visible=True),
            type="date"
        ),
        yaxis_title="Exchange Rate",
        hovermode="x unified",
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            bordercolor="gray",
            borderwidth=1
        ),
        font=dict(size=14)
    )

    return fig

def plot_macro_group(df: pd.DataFrame, cols: list, title: str):
    """
    Create an interactive chart for a group of macroeconomic indicators.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame containing the macroeconomic indicators.
    cols : list
        List of column names to include in the plot.
    title : str
        Title of the chart.

    Returns
    -------
    go.Figure
        A Plotly interactive line chart with multiple indicators and range selector.
    """
    for col in cols:
        if col not in df.columns:
            raise ValueError(f"Column '{col}' not found in DataFrame.")

    fig = go.Figure()

    for col in cols:
        fig.add_trace(go.Scatter(
            x=df.index,
            y=df[col],
            mode='lines',
            name=col,
            line=dict(width=2)
        ))

    fig.update_layout(
        title=title,
        template="plotly_dark",
        xaxis=dict(
            title="Date",
            rangeselector=dict(
                buttons=list([
                    dict(count=1, label="1M", step="month", stepmode="backward"),
                    dict(count=6, label="6M", step="month", stepmode="backward"),
                    dict(count=1, label="1Y", step="year", stepmode="backward"),
                    dict(count=5, label="5Y", step="year", stepmode="backward"),
                    dict(step="all", label="All")
                ])
            ),
            rangeslider=dict(visible=True),
            type="date"
        ),
        hovermode="x unified",
        legend=dict(
            bgcolor="rgba(0,0,0,0)",
            bordercolor="gray",
            borderwidth=1
        ),
        font=dict(size=14)
    )
    return fig
