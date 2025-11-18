import logging
import pickle
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.stattools import adfuller

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

if not logger.hasHandlers():
    handler = logging.StreamHandler()
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)



import logging
import pickle
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score, mean_absolute_error, mean_squared_error
from statsmodels.tsa.stattools import adfuller

logger = logging.getLogger(__name__)

def make_linear_reg(
    data_for_LR: pd.DataFrame,
    models_dir: Path,
    model_filename: str = "linear_model.pkl",
    p_value_threshold: float = 0.05,
) -> Pipeline:
    """
    Executes the modeling pipeline: Stationarity check -> Train/Test Split -> Linear Regression.

    Note: This function expects the data to be already aggregated monthly 
    (output of 'linear_data').

    Steps:
        1. Separate Target (r_t) and Features.
        2. Test stationarity (ADF test). Apply differencing if needed.
        3. Split into train/test sets (Temporal split).
        4. Train Linear Regression model with scaling.
        5. Evaluate and Log performance metrics.
        6. Save the trained pipeline as a .pkl file.

    Args:
        data_for_LR (pd.DataFrame): Monthly aggregated dataset (from linear_data).
        models_dir (Path): Directory where the model .pkl will be saved.
        model_filename (str, optional): Output filename. Defaults to 'linear_model.pkl'.

    Returns:
        Pipeline: Trained scikit-learn Pipeline (StandardScaler + LinearRegression).
    """
    
    logger.info("Starting model build pipeline...")

    target = "eurusd"
    
    # Safety check
    if target not in data_for_LR.columns:
        raise ValueError(f"Target column '{target}' not found in dataframe.")

    features_base = data_for_LR.drop(columns=target)
    y = data_for_LR[target]

    # Stationarity testing and differencing (ADF Test)
    logger.info(f"Running ADF stationarity tests (Threshold p={p_value_threshold})...")
    df_features_stat = pd.DataFrame(index=features_base.index)

    for col in features_base.columns:
        series = features_base[col].dropna()
        if series.nunique() <= 1:
             logger.warning(f"Feature '{col}' is constant or empty. Keeping original.")
             df_features_stat[col] = features_base[col]
             continue

        result = adfuller(series)
        p_value = result[1]

        if p_value > p_value_threshold:
            logger.info(f" {col:<20} non-stationary (p={p_value:.3f}). Applying diff(1).")
            df_features_stat[col + "_change"] = features_base[col].diff(1)
        else:
            logger.info(f" {col:<20} stationary     (p={p_value:.3f}). Keeping original.")
            df_features_stat[col] = features_base[col]

    # Concatenate y and transformed features, then drop rows with NaNs created by diff()
    data_model_final = pd.concat([y, df_features_stat], axis=1).dropna()
    
    y_final = data_model_final[target]
    X_final = data_model_final.drop(columns=target)
    features_final = X_final.columns.tolist()

    logger.info(f"Final features used for training: {features_final}")

    # Temporal train/test split (90/10)
    # No shuffling for time series!
    split_point = int(len(data_model_final) * 0.9)

    X_train = X_final.iloc[:split_point]
    y_train = y_final.iloc[:split_point]
    X_test = X_final.iloc[split_point:]
    y_test = y_final.iloc[split_point:]

    logger.info(f"Train set: {len(X_train)} obs | Test set: {len(X_test)} obs")

    # Create modeling pipeline
    preprocessor = ColumnTransformer(
        transformers=[("num", StandardScaler(), features_final)], 
        remainder="passthrough"
    )

    model_pipeline = Pipeline(
        steps=[("preprocessor", preprocessor), ("regressor", LinearRegression())]
    )

    #model_pipeline.feature_names_in_ = features_final

    # Train model
    logger.info("Training regression model...")
    model_pipeline.fit(X_train, y_train)

    predictions = model_pipeline.predict(X_test)
    r2 = r2_score(y_test, predictions)
    mae = mean_absolute_error(y_test, predictions)
    rmse = np.sqrt(mean_squared_error(y_test, predictions))

    logger.info("--- Model Performance on Test Set ---")
    logger.info(f"Out-of-sample R²   = {r2:.4f}")
    logger.info(f"Out-of-sample MAE  = {mae:.6f}")
    logger.info(f"Out-of-sample RMSE = {rmse:.6f}")

    final_model = model_pipeline.named_steps["regressor"]
    coefs = pd.Series(final_model.coef_, index=features_final)
    logger.info(f"Standardized coefficients:\n{coefs}")
    models_path = Path(models_dir)
    SAVE_PATH = models_path / model_filename
    models_path.mkdir(parents=True, exist_ok=True)
    logger.info(f"Saving trained pipeline to {SAVE_PATH}")

    with open(SAVE_PATH, "wb") as file:
        pickle.dump(model_pipeline, file)

    logger.info("Model pipeline completed successfully.")
    return model_pipeline