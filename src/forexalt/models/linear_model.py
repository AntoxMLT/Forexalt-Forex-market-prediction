# ------------------------------------------------------------
# Build and train the macroeconomic forecasting model
# using monthly aggregated data for the ForeXalt project.
# The pipeline includes data aggregation, stationarity testing,
# model training (Linear Regression), evaluation, and export.
# ------------------------------------------------------------

import json
import logging
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.stattools import adfuller

# ---- Logging configuration ----
logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)

# ---- 1. DATA PREPARATION ----


def prepare_monthly_data(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Aggregate raw daily data into a monthly DataFrame with lagged features.

    Args:
        df_raw (pd.DataFrame): Raw daily data containing columns such as
            'EURUSD', 'US_CPI', 'EU_CPI', 'US_TY10', 'EU_TY10',
            'US_u', and 'fed_ir'.

    Returns:
        pd.DataFrame: Monthly aggregated dataset with lagged macroeconomic features.
    """
    logger.info("Preparing monthly data...")

    # Ensure 'date' is a proper DatetimeIndex
    if "date" in df_raw.columns:
        logger.info("Column 'date' found. Converting to DatetimeIndex.")
        df_raw["date"] = pd.to_datetime(df_raw["date"])
        df_raw = df_raw.set_index("date")
    elif not isinstance(df_raw.index, pd.DatetimeIndex):
        logger.info("Index is not a DatetimeIndex. Converting...")
        df_raw.index = pd.to_datetime(df_raw.index)

    # --- Target variable (EUR/USD return) ---
    eurusd_monthly = df_raw["EURUSD"].resample("ME").last()
    y_target = eurusd_monthly.pct_change(1).rename("r_t")

    # --- Macroeconomic features ---
    # Inflation spread
    us_cpi_monthly = df_raw["US_CPI"].resample("ME").last()
    eu_cpi_monthly = df_raw["EU_CPI"].resample("ME").last()
    us_inflation_yoy = (us_cpi_monthly.pct_change(12) * 100).rename("US_Inflation_YoY")
    inflation_spread = (us_inflation_yoy - eu_cpi_monthly).rename("Inflation_Spread_YoY")

    # Yield spread
    us_ty10_monthly = df_raw["US_TY10"].resample("ME").mean()
    eu_ty10_monthly = df_raw["EU_TY10"].resample("ME").mean()
    yield_spread = (us_ty10_monthly - eu_ty10_monthly).rename("Yield_Spread_10Y")

    # Labor and policy indicators
    us_unemployment = df_raw["US_u"].resample("ME").last().rename("US_Unemployment")
    fed_rate = df_raw["fed_ir"].resample("ME").last().rename("Fed_Rate")

    # Final dataset with 1-period lags
    df_monthly = pd.concat(
        [
            y_target,
            inflation_spread.shift(1),
            yield_spread.shift(1),
            us_unemployment.shift(1),
            fed_rate.shift(1),
        ],
        axis=1,
    )

    df_monthly = df_monthly.dropna()

    logger.info("Monthly dataset ready with %d observations.", len(df_monthly))
    return df_monthly


# ---- 2. MODELING PIPELINE ----


def build_model_pipeline(
    df_raw: pd.DataFrame,
    model_filename: str = "linear_model.pkl",
    p_value_threshold: float = 0.05,
) -> Pipeline:
    """Execute the full modeling pipeline.

    Steps:
        1. Prepare monthly data.
        2. Test stationarity using the ADF test.
        3. Apply differencing where needed.
        4. Split into train/test sets.
        5. Train Linear Regression model with scaling.
        6. Evaluate R² score.
        7. Save the trained pipeline as a .pkl file.

    Args:
        df_raw (pd.DataFrame): Input DataFrame with daily macroeconomic data.
        model_filename (str, optional): Output filename for the trained model. Defaults to 'linear_model.pkl'.
        p_value_threshold (float, optional): ADF significance threshold. Defaults to 0.05.

    Returns:
        Pipeline: Trained scikit-learn Pipeline (StandardScaler + LinearRegression).
    """

    # Step 1: Prepare monthly dataset
    df_model_base = prepare_monthly_data(df_raw)

    target = "r_t"
    features_base = df_model_base.drop(columns=target)
    y = df_model_base[target]

    # Step 2: Stationarity testing and differencing
    logger.info("Running ADF stationarity tests...")
    df_features_stat = pd.DataFrame(index=features_base.index)

    for col in features_base.columns:
        result = adfuller(features_base[col].dropna())
        p_value = result[1]

        if p_value > p_value_threshold:
            logger.info("%s non-stationary (p=%.3f). Applying diff(1).", col, p_value)
            df_features_stat[col + "_change"] = features_base[col].diff(1)
        else:
            logger.info("%s stationary (p=%.3f). Keeping original.", col, p_value)
            df_features_stat[col] = features_base[col]

    # Step 3: Build final modeling DataFrame
    df_model_final = pd.concat([y, df_features_stat], axis=1).dropna()
    y_final = df_model_final[target]
    X_final = df_model_final.drop(columns=target)
    features_final = X_final.columns.tolist()

    logger.info("Final features: %s", features_final)

    # Step 4: Temporal train/test split (80/20)
    split_point = int(len(df_model_final) * 0.8)

    X_train = X_final.iloc[:split_point]
    y_train = y_final.iloc[:split_point]
    X_test = X_final.iloc[split_point:]
    y_test = y_final.iloc[split_point:]

    logger.info("Train/Test sizes: %d / %d", len(X_train), len(X_test))

    # Step 5: Create modeling pipeline (scaler + regression)
    preprocessor = ColumnTransformer(
        transformers=[("num", StandardScaler(), features_final)], remainder="passthrough"
    )

    model_pipeline = Pipeline(
        steps=[("preprocessor", preprocessor), ("regressor", LinearRegression())]
    )

    model_pipeline.X_columns_ = features_final

    # Step 6: Train model
    logger.info("Training regression model...")
    model_pipeline.fit(X_train, y_train)

    # Step 7: Evaluate performance
    predictions = model_pipeline.predict(X_test)
    r2 = r2_score(y_test, predictions)
    mae = mean_absolute_error(y_test, predictions)
    rmse = np.sqrt(mean_squared_error(y_test, predictions))

    SCRIPT_DIR = Path(__file__).parent
    METRICS_PATH = SCRIPT_DIR / "linear_model_metrics.json"

    metrics = {
        "r2": float(r2),
        "mae": float(mae),
        "rmse": float(rmse),
        "n_train": int(len(X_train)),
        "n_test": int(len(X_test)),
    }

    with open(METRICS_PATH, "w") as f:
        json.dump(metrics, f, indent=4)

    logger.info("Saved metrics to %s", METRICS_PATH)

    final_model = model_pipeline.named_steps["regressor"]
    logger.info(
        "Standardized coefficients:\n%s", pd.Series(final_model.coef_, index=features_final)
    )

    # Step 8: Save model to file
    SAVE_PATH = SCRIPT_DIR / model_filename

    logger.info("Saving trained pipeline to %s", SAVE_PATH)

    with open(SAVE_PATH, "wb") as file:
        pickle.dump(model_pipeline, file)

    logger.info("Model pipeline completed successfully.")
    return model_pipeline


if __name__ == "__main__":
    DATA = Path(__file__).resolve().parents[3] / "data" / "processed" / "data_for_model.csv"
    df = pd.read_csv(DATA)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    build_model_pipeline(df)
