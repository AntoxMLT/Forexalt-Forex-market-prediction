# ============================================================
# Compute and analyze key performance metrics for financial
# variables such as exchange rates or market indicators.
# ============================================================

import pandas as pd

def calculate_drawdown(series: pd.Series) -> tuple[pd.Series, float]:
    """
    Compute the drawdown series (%) and the maximum drawdown value.

    Parameters
    ----------
    series : pd.Series
        Time series of price or index values.

    Returns
    -------
    tuple[pd.Series, float]
        - Drawdown series in percentage (%)
        - Maximum drawdown value in percentage (%)
    """
    cummax = series.cummax()
    drawdown = (series - cummax) / cummax * 100
    max_drawdown = drawdown.min()
    return drawdown, max_drawdown


def analyze_variable(df: pd.DataFrame, col: str, window: int = 30, visible_days: int = None) -> dict[str, float | str]:
    """
    Analyze a financial variable / rate  and return summary statistics.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame containing at least a 'date' column and the target column.
    col : str
        Name of the variable/column to analyze.
    window : int, optional
        Number of days used for moving average and volatility calculations (default is 30).
    visible_days : int, optional
        Number of recent days to keep for analysis. If None, use all available data.

    Returns
    -------
    dict
        A dictionary containing key financial metrics:
        {
            "Analyzed Variable": str,
            "Highest Value": float,
            "Date of Highest Value": str,
            "Lowest Value": float,
            "Date of Lowest Value": str,
            "Current Moving Average": float,
            "Recent Volatility (%)": float,
            "Maximum Drawdown (%)": float,
            "Total Change (%)": float,
            "Window (days)": int,
            "Visible Period (days)": int | str
        }

    Raises
    ------
    ValueError
        If the specified column is missing from the DataFrame.
    """
    if col not in df.columns:
        raise ValueError(f"Column '{col}' not found in DataFrame.")

    if visible_days is not None:
        cutoff_date = pd.Timestamp.today() - pd.Timedelta(days=visible_days)
        df = df[df['date'] >= cutoff_date]

    df = df.dropna(subset=[col])

    df['MovingAverage'] = df[col].rolling(window=window, min_periods=1).mean()
    df['Volatility'] = df[col].pct_change().rolling(window).std() * 100
    df['Drawdown'], max_drawdown = calculate_drawdown(df[col])
    df['Return'] = df[col].pct_change()

    total_change = (df[col].iloc[-1] - df[col].iloc[0]) / df[col].iloc[0] * 100

    stats = {
        "Analyzed Variable": col,
        "Highest Value": round(float(df[col].max()), 2),
        "Date of Highest Value": str(df.loc[df[col].idxmax(), 'date'].date()),
        "Lowest Value": round(float(df[col].min()), 2),
        "Date of Lowest Value": str(df.loc[df[col].idxmin(), 'date'].date()),
        "Current Moving Average": round(float(df['MovingAverage'].iloc[-1]), 2),
        "Recent Volatility (%)": round(float(df['Volatility'].iloc[-1]), 2),
        "Maximum Drawdown (%)": round(float(max_drawdown), 2),
        "Total Change (%)": round(float(total_change), 2),
        "Window (days)": int(window),
        "Visible Period (days)": int(visible_days) if visible_days else "All"
    }

    return stats