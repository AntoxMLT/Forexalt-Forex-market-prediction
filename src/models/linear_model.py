# ============================================================
# Build and train the macroeconomic forecasting model
# using monthly aggregated data for the ForeXalt project.
# The pipeline includes data aggregation, stationarity testing,
# model training (Linear Regression), evaluation, and export.
# ============================================================

import pandas as pd
import numpy as np
import pickle
from statsmodels.tsa.stattools import adfuller
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from pathlib import Path

# ============================================================
# 1. DATA PREPARATION
# ============================================================

def prepare_monthly_data(df_raw: pd.DataFrame) -> pd.DataFrame:
    """Aggregate raw daily data into a monthly DataFrame with lagged features.

    Args:
        df_raw (pd.DataFrame): Raw daily data containing columns such as
            'EURUSD', 'US_CPI', 'EU_CPI', 'US_TY10', 'EU_TY10',
            'US_u', and 'fed_ir'.

    Returns:
        pd.DataFrame: Monthly aggregated dataset with lagged macroeconomic features.
    """
    print("1. Preparing monthly data...")
    
    # Ensure 'date' is a proper DatetimeIndex
    if 'date' in df_raw.columns:
        print("   -> Colonne 'date' trouvée. Conversion en DatetimeIndex.")
        # 2. Convertir la colonne 'date' en datetime
        df_raw['date'] = pd.to_datetime(df_raw['date'])
        # 3. La définir comme index
        df_raw = df_raw.set_index('date')
    elif not isinstance(df_raw.index, pd.DatetimeIndex):
        print("   -> Index n'est pas un DatetimeIndex. Tentative de conversion...")
        df_raw.index = pd.to_datetime(df_raw.index)
    

    # --- Target variable (EUR/USD return) ---
    eurusd_monthly = df_raw['EURUSD'].resample('ME').last()
    y_target = eurusd_monthly.pct_change(1).rename('r_t')


    # --- Macroeconomic features ---
    # Inflation spread
    us_cpi_monthly = df_raw['US_CPI'].resample('ME').last()
    eu_cpi_monthly = df_raw['EU_CPI'].resample('ME').last()
    us_inflation_yoy = (us_cpi_monthly.pct_change(12) * 100).rename('US_Inflation_YoY')
    inflation_spread = (us_inflation_yoy - eu_cpi_monthly).rename('Inflation_Spread_YoY')


    # Yield spread
    us_ty10_monthly = df_raw['US_TY10'].resample('ME').mean()
    eu_ty10_monthly = df_raw['EU_TY10'].resample('ME').mean()
    yield_spread = (us_ty10_monthly - eu_ty10_monthly).rename('Yield_Spread_10Y')

    # Labor and policy indicators
    us_unemployment = df_raw['US_u'].resample('ME').last().rename('US_Unemployment')
    fed_rate = df_raw['fed_ir'].resample('ME').last().rename('Fed_Rate')


    # --- Assemble final dataset with 1-period lags ---
    df_monthly = pd.concat([
        y_target, 
        inflation_spread.shift(1), 
        yield_spread.shift(1),     
        us_unemployment.shift(1),
        fed_rate.shift(1)
    ], axis=1)

    df_monthly = df_monthly.dropna()
    
    print(f"   -> Données mensuelles prêtes ({df_monthly.shape[0]} observations)")
    return df_monthly


# ============================================================
# 2. MODELING PIPELINE
# ============================================================

def build_model_pipeline(df_raw: pd.DataFrame, model_filename: str = 'linear_model.pkl', p_value_threshold: float = 0.05):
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
    
    target = 'r_t'
    features_base = df_model_base.drop(columns=target)
    y = df_model_base[target]

    # Step 2: Stationarity testing and differencing
    print("\n2. Running ADF test on features...")
    df_features_stat = pd.DataFrame(index=features_base.index)
    
    for col in features_base.columns:
        result = adfuller(features_base[col].dropna())
        p_value = result[1]
        
        if p_value > p_value_threshold:
            # NON-STATIONNAIRE -> On différencie
            print(f"   -> '{col}' (p={p_value:.3f}) is non-stationary. Applying .diff(1).")
            df_features_stat[col + '_change'] = features_base[col].diff(1)
        else:
            # STATIONNAIRE -> On garde l'original
            print(f"   -> '{col}' (p={p_value:.3f}) is stationary. Keeping original.")
            df_features_stat[col] = features_base[col]
            
    # Step 3: Build final modeling DataFrame
    df_model_final = pd.concat([y, df_features_stat], axis=1).dropna()
    y_final = df_model_final[target]
    X_final = df_model_final.drop(columns=target)
    features_final = X_final.columns.tolist()

    print(f"   -> Final model features : {features_final}")

    # Step 4: Temporal train/test split (80/20)
    split_point = int(len(df_model_final) * 0.8)
    
    X_train = X_final.iloc[:split_point]
    y_train = y_final.iloc[:split_point]
    X_test = X_final.iloc[split_point:]
    y_test = y_final.iloc[split_point:]
    
    print(f"\n3. Train/Test split : {len(X_train)} Train, {len(X_test)} Test")

    # Step 5: Create modeling pipeline (scaler + regression)
    preprocessor = ColumnTransformer(
        transformers=[
            ('num', StandardScaler(), features_final)
        ],
        remainder='passthrough'
    )
    
    model_pipeline = Pipeline(steps=[
        ('preprocessor', preprocessor),
        ('regressor', LinearRegression())
    ])

    # Step 6: Train model
    print("4. Training model...")
    model_pipeline.fit(X_train, y_train)

    # Step 7: Evaluate performance
    predictions = model_pipeline.predict(X_test)
    r2 = r2_score(y_test, predictions)
    print(f"\n--- 5. MODEL EVALUATION (Out-of-Sample) ---")
    print(f"Score R² : {r2:.4f}")

    final_model = model_pipeline.named_steps['regressor']
    print("\nStandardized coefficients (comparables) :")
    print(pd.Series(final_model.coef_, index=features_final))

    # Step 8: Save model to file
    SCRIPT_DIR = Path(__file__).parent
    SAVE_PATH = SCRIPT_DIR / model_filename
    
    print(f"\n6. Saving trained pipeline to '{SAVE_PATH}'...")
    
    with open(SAVE_PATH, 'wb') as file:
        pickle.dump(model_pipeline, file)
    
    print("Model pipeline completed successfully.")
    return model_pipeline
    
    print("Model pipeline completed successfully.")
    return model_pipeline

# ============================================================
# 3. SCRIPT EXECUTION
# ============================================================

if __name__ == "__main__":
    """Standalone execution: trains the model with example or user data."""
    print("Loading raw data (simulation)...")
    try:
        df_final = pd.read_csv(r"C:\Users\RiL\Desktop\Prog\forexalt\data\processed\data_for_model.csv")
    except FileNotFoundError:
        print("Data file not found. Creating synthetic dataset for testing...")
        dates = pd.date_range('2014-01-01', '2025-10-31', freq='B') # Jours ouvrés
        n = len(dates)
        df_final = pd.DataFrame(
            {
                'EURUSD': 1.1 + np.random.randn(n).cumsum() * 0.001,
                'fed_ir': (np.sin(np.linspace(0, 5, n)) * 2 + 2.5).clip(0.1, 5.0),
                'US_CPI': (1.0 + np.sin(np.linspace(0, 10, n)) * 0.1 + np.linspace(0, 0.5, n)) * 230,
                'US_TY10': (np.cos(np.linspace(0, 10, n)) * 1.5 + 2.5) + np.random.rand(n) * 0.1,
                'US_u': (np.cos(np.linspace(0, 5, n)) * 2 + 5.5).clip(3.5, 9.0),
                'EU_CPI': (np.sin(np.linspace(0, 10, n)) * 1.5 + 2.0).clip(0, 4.0),
                'EU_TY10': (np.cos(np.linspace(0, 10, n)) * 1.0 + 1.5) + np.random.rand(n) * 0.1,
            }, index=dates
        )
        # Simulate monthly interpolation
        df_final['fed_ir'] = df_final['fed_ir'].resample('M').ffill().ffill()
        df_final['US_CPI'] = df_final['US_CPI'].resample('M').ffill().ffill()
        df_final['US_u'] = df_final['US_u'].resample('M').ffill().ffill()
        df_final['EU_CPI'] = df_final['EU_CPI'].resample('M').ffill().ffill()
        df_final.index.name = 'date'

    # Execute pipeline
    build_model_pipeline(df_final, model_filename='linear_model.pkl')