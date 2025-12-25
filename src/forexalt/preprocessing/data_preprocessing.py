import logging
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

# logger definition
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

if not logger.hasHandlers():
    handler = logging.StreamHandler()
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)


logger = logging.getLogger(__name__)


# function to construct data for modeling
def data_processing(
    data_dir: Path,
    processed_dir: Path,
    y_var_name: str,
    data_fred: dict[str, str],
    data_eu: dict[str, str],
    regressor: list[str],
    verbose: bool = True,
) -> pd.DataFrame:
    """
    Builds the final dataset from raw files.

    This function implements a caching strategy.
    1. It checks if a processed file (defined in processed_map) exists.
    2. If yes, it loads it.
    3. If no, it loads the raw data (from file_map), runs the
       transformation logic, saves the result, and returns it.
    """

    logger.setLevel(logging.INFO if verbose else logging.WARNING)
    data_file = "data_for_model.csv"
    data_key_path = processed_dir / data_file
    processed_dir.mkdir(parents=True, exist_ok=True)
    if data_key_path.exists():
        logger.info("Cache found. Loading from %s", data_key_path)
        data = pd.read_csv(data_key_path)
        return data

    logger.info("Cache not found. Building data from %s...", data_dir)
    # Load raw and processed files for data construction
    d_frame = {}
    try:
        for key, data_name in data_fred.items():
            logger.info("Loading raw CSV files: %s", data_name)
            # Assuming they all have a 'date' index
            d_temp = pd.read_csv(data_dir / data_name, index_col="date", parse_dates=True)
            c_name = d_temp.columns[0]
            d_temp = d_temp.rename(columns={c_name: key})
            d_frame[key] = d_temp

        logger.info("Loading and processing 'euro_merged.csv'")
        eu_data_path = processed_dir / "euro_merged.csv"
        eu_d_frame = pd.read_csv(eu_data_path, index_col="date", parse_dates=True)
        # logger.info(f"Colonnes trouvées dans euro_merged.csv: {eu_d_frame.columns.tolist()}")
        eu_d_frame.rename(columns=data_eu, inplace=True)
        d_frame["euro_data"] = eu_d_frame

        data_final = pd.concat(d_frame.values(), axis=1, join="outer")
        data_final = data_final.ffill()
    except FileNotFoundError:
        logger.error("Raw file missing: %s", data_name)
        raise
    except Exception as e:
        logger.error("Error loading raw data: %s", e)
        raise
    db = data_final
    all_vars = [y_var_name] + regressor
    missing_var = [j for j in all_vars if j not in db.columns]
    if missing_var:
        logger.error("Missing columns after transformation: %s", missing_var)
        raise ValueError(f"Missing columns: {missing_var}")
    data_final = db[all_vars].copy()
    data_final = data_final.dropna()
    logger.info("Build complete. %d final observations.", len(data_final))

    try:
        logger.info("Saving cache to %s", data_key_path)
        data_final.to_csv(data_key_path, index=True)
    except Exception as e:
        logger.error("Failed to save cache: %s", e)

    return data_final


def linear_data(data_model: pd.DataFrame) -> pd.DataFrame:
    """
    Transforms raw daily data into monthly data for the model.

    Economic Methodology:
    1. Aggregation: 'Last' for stocks/prices, 'Mean' for rates (Yields).
    2. Stationarity: Calculate changes (YoY for inflation, Returns for FX).
    3. Spreads: Calculate differentials (US - EU).
    4. Lag: 1-period shift (t-1) to avoid lookahead bias.
    We predict the return of month M using data known at the end of M-1.

    Args:
        data_model (pd.DataFrame): DataFrame containing merged raw columns
        (EURUSD, US_CPI, EU_CPI, US_TY10, EU_TY10, US_u, fed_ir).

    Returns:
        pd.DataFrame: Cleaned monthly dataset, ready for training.
    """

    logger.info("Starting monthly data aggregation and feature engineering...")
    data_proc = data_model.copy()
    if "date" in data_proc.columns:
        logger.info("Column 'date' found. Converting to DatetimeIndex.")
        data_proc["date"] = pd.to_datetime(data_proc["date"])
        data_proc = data_proc.set_index("date")
    elif not isinstance(data_proc.index, pd.DatetimeIndex):
        logger.info("Index is not a DatetimeIndex. Converting...")
        data_proc.index = pd.to_datetime(data_proc.index)

    # Check required columns
    data_model_vars = ["EURUSD", "US_CPI", "EU_CPI", "US_TY10", "EU_TY10", "US_u", "fed_ir"]
    missing = [c for c in data_model_vars if c not in data_proc.columns]
    if missing:
        logger.error("Missing columns for feature engineering: %s", missing)
        raise ValueError(f"Missing columns: {missing}")

    # Take the last price of the month and calculate monthly return
    eurusd_monthly = data_proc["EURUSD"].resample("ME").last()
    y_target = eurusd_monthly.pct_change(1).rename("eurusd")

    # Inflation Spread (YoY Rate - YoY Rate)
    us_cpi_monthly = data_proc["US_CPI"].resample("ME").last()
    eu_inflation_yoy = data_proc["EU_CPI"].resample("ME").last()
    us_inflation_yoy = (us_cpi_monthly.pct_change(12) * 100).rename("US_Inflation_YoY")
    inflation_spread = (us_inflation_yoy - eu_inflation_yoy).rename("inf_spread")

    # Yield Spread (US Monthly Mean - EU Monthly Mean)
    us_ty10_monthly = data_proc["US_TY10"].resample("ME").mean()
    eu_ty10_monthly = data_proc["EU_TY10"].resample("ME").mean()
    yield_spread = (us_ty10_monthly - eu_ty10_monthly).rename("yield_spread")

    # 3. Monetary policy and labor indicators (Last known value)
    us_unemployment = data_proc["US_u"].resample("ME").last().rename("us_unemployment")
    fed_rate = data_proc["fed_ir"].resample("ME").last().rename("fed_rate")
    logger.info("Applying 1-month lag to features to avoid lookahead bias.")
    df_final = pd.concat(
        [
            y_target,  # Target (t)
            inflation_spread.shift(1),  # Feature (t-1)
            yield_spread.shift(1),  # Feature (t-1)
            us_unemployment.shift(1),  # Feature (t-1)
            fed_rate.shift(1),  # Feature (t-1)
        ],
        axis=1,
    )

    # Clean NaNs created by YoY calculation (12 months) and Shift (1 month)
    initial_len = len(df_final)
    df_final = df_final.dropna()
    dropped_len = initial_len - len(df_final)

    logger.info(
        "Monthly preparation complete. Dropped %d rows (due to lags/diffs). Final shape: %s",
        dropped_len,
        df_final.shape,
    )

    return df_final


def Lstm_data(
    df: pd.DataFrame, target_col: str = "eurusd", seq_length: int = 60, test_size: float = 0.15
):
    """
    Constructs the dataset on daily data and prepares 3D tensors for LSTM.

    Methodology:
    1. Stationarity: Daily Returns for FX.
    2. Inflation: YoY calculation estimated on 260 trading days window.
    3. Spreads: Daily differentials (US - EU).
    4. Lag: 1-day shift (t-1) to avoid lookahead bias.

    Args:
        df (pd.DataFrame): data_for_model.
        target_col (str): eurusd.
        seq_length (int): Number of past days to look back.
        test_size (float): Proportion of the dataset to use for testing.

    Returns:
        X_train, y_train, X_test, y_test, scaler
    """
    logger.info("Starting daily data aggregation and LSTM feature engineering...")

    data_proc = df.copy()
    if "date" in data_proc.columns:
        data_proc["date"] = pd.to_datetime(data_proc["date"])
        data_proc = data_proc.set_index("date")
    elif not isinstance(data_proc.index, pd.DatetimeIndex):
        data_proc.index = pd.to_datetime(data_proc.index)

    y_targ = data_proc["EURUSD"].rename("eurusd")

    us_inf_yoy = data_proc["US_CPI"].pct_change(260) * 100
    eu_inf_yoy = data_proc["EU_CPI"]
    inf_spread = (us_inf_yoy - eu_inf_yoy).rename("inf_spread")
    yield_spread = (data_proc["US_TY10"] - data_proc["EU_TY10"]).rename("yield_spread")
    unemp = data_proc["US_u"].rename("US_Unemployment")
    fed = data_proc["fed_ir"].rename("Fed_Rate")

    logger.info("Applying Hybrid Lags (Market=1 day, Macro=22 days) to avoid lookahead bias.")
    MARKET_LAG = 1  # T-1 (Yesterday)
    MACRO_LAG = 22  # T-22 (1 Month ago, safe for publication delay)

    df_daily = pd.concat(
        [
            y_targ,
            inf_spread.shift(MACRO_LAG),  # Feature (t-22)
            unemp.shift(MACRO_LAG),  # Feature (t-22)
            yield_spread.shift(MARKET_LAG),  # Feature (t-1)
            fed.shift(MARKET_LAG),  # Feature (t-1)
        ],
        axis=1,
    )
    df_daily = df_daily.dropna()
    logger.info(f"Feature engineering complete. Daily dataset shape: {df_daily.shape}")
    logger.info(f"Preparing LSTM tensors with sequence length = {seq_length} days...")

    # 4. Temporal Train/Test Split
    split_idx = int(len(df_daily) * (1 - test_size))
    train_df = df_daily.iloc[:split_idx]
    test_df = df_daily.iloc[split_idx:]

    logger.info(f"Split sizes -> Train: {len(train_df)}, Test: {len(test_df)}")

    scaler = StandardScaler()
    train_scaled = scaler.fit_transform(train_df).astype(np.float32)
    test_scaled = scaler.transform(test_df).astype(np.float32)
    target_idx = df_daily.columns.get_loc("eurusd")

    def make_sequences(data_scaled):
        X, y = [], []
        for i in range(len(data_scaled) - seq_length):
            seq_x = data_scaled[i : i + seq_length]
            seq_y = data_scaled[i + seq_length, target_idx]
            X.append(seq_x)
            y.append(seq_y)
        return np.array(X), np.array(y)

    X_train, y_train = make_sequences(train_scaled)
    X_test, y_test = make_sequences(test_scaled)

    logger.info("LSTM Tensors ready.")
    logger.info(f"X_train shape: {X_train.shape} (Samples, TimeSteps, Features)")
    logger.info(f"y_train shape: {y_train.shape}")

    return X_train, y_train, X_test, y_test, scaler, target_idx


def drop_duplicate_dates_and_save(
    df: pd.DataFrame,
    processed_dir: Path,
    filename: str = "data_for_model.csv",
    keep: str = "last",
) -> pd.DataFrame:
    """
    Remove duplicate dates WITHOUT changing their type,
    then save the cleaned DataFrame to data/processed.
    """

    out = df.copy()

    if "date" in out.columns:
        out = out.drop_duplicates(subset=["date"], keep=keep)
    else:
        out = out[~out.index.duplicated(keep=keep)]

    processed_dir.mkdir(parents=True, exist_ok=True)
    out.to_csv(processed_dir / filename, index=True)

    return out
