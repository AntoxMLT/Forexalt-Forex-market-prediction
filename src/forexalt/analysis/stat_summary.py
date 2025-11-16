import pandas as pd


def calculate_drawdown(series: pd.Series) -> tuple[pd.Series, float]:
    """
    Compute the drawdown series (%) and the maximum drawdown value.

    Args:
        series: Time series of price or index values.

    Returns:
        A tuple containing:
            - Drawdown series in percentage (%)
            - Maximum drawdown value in percentage (%)
    """
    cummax = series.cummax()
    drawdown = (series - cummax) / cummax * 100
    max_drawdown = drawdown.min()
    return drawdown, float(max_drawdown)


def analyze_variable(
    df: pd.DataFrame,
    col: str,
    window: int = 30,
    visible_days: int | None = None,
) -> dict[str, float | int | str]:
    """
    Analyze a financial variable / rate  and return summary statistics.

    Args:
        df: DataFrame containing at least 'date' and the variable column.
        col: Column name of the indicator to analyze.
        window: Window used for MA and volatility calculations.
        visible_days: Restrict analysis to X most recent days.

    Returns:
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
        df = df[df["date"] >= cutoff_date]

    if df.empty:
        raise ValueError("No data available after applying visible_days filter.")
    
    df = df.dropna(subset=[col])

    df["moving_average"] = df[col].rolling(window=window, min_periods=1).mean()
    df["volatility"] = df[col].pct_change().rolling(window).std() * 100
    df["drawdown"], max_drawdown = calculate_drawdown(df[col])
    df["ret"] = df[col].pct_change()

    total_change = (df[col].iloc[-1] - df[col].iloc[0]) / df[col].iloc[0] * 100

    stats: dict[str, float | int | str] = {
        "Analyzed Variable": col,
        "Highest Value": round(float(df[col].max()), 2),
        "Date of Highest Value": str(df.loc[df[col].idxmax(), "date"].date()),
        "Lowest Value": round(float(df[col].min()), 2),
        "Date of Lowest Value": str(df.loc[df[col].idxmin(), "date"].date()),
        "Current Moving Average": round(float(df["moving_average"].iloc[-1]), 2),
        "Recent Volatility (%)": round(float(df["volatility"].iloc[-1]), 2),
        "Maximum Drawdown (%)": round(float(max_drawdown), 2),
        "Total Change (%)": round(float(total_change), 2),
        "Window (days)": int(window),
        "Visible Period (days)": int(visible_days) if visible_days else "All",
    }

    return stats
