import numpy as np
import pandas as pd

from forexalt.preprocessing.data_preprocessing import linear_data


# ---- Synthetic dataset ----
def make_synthetic_raw():
    dates = pd.date_range("2020-01-01", "2022-12-31", freq="D")
    n = len(dates)

    return pd.DataFrame(
        {
            "date": dates,
            "EURUSD": 1.10 + np.random.randn(n).cumsum() * 0.0005,
            "US_CPI": 200 + np.linspace(0, 8, n),
            "EU_CPI": 180 + np.linspace(0, 5, n),
            "US_TY10": 2.0 + 0.01 * np.sin(np.linspace(0, 10, n)),
            "EU_TY10": 1.5 + 0.01 * np.cos(np.linspace(0, 12, n)),
            "US_u": 5 + 0.1 * np.sin(np.linspace(0, 8, n)),
            "fed_ir": 1.5 + 0.05 * np.cos(np.linspace(0, 6, n)),
        }
    )


# ---- Tests ----
class TestPrepareMonthlyData:
    """def test_monthly_data_structure(self):
    df = make_synthetic_raw()
    df_monthly = linear_data(df)

    assert isinstance(df_monthly.index, pd.DatetimeIndex)
    assert len(df_monthly) > 10

    required = {
        "r_t",
        "Inflation_Spread_YoY",
        "Yield_Spread_10Y",
        "US_Unemployment",
        "Fed_Rate",
    }
    assert required.issubset(df_monthly.columns)"""

    def test_no_missing_values(self):
        df = make_synthetic_raw()
        df_monthly = linear_data(df)
        assert df_monthly.notna().all().all()


class TestBuildModelPipeline:
    """def test_pipeline_training_and_prediction(self, tmp_path: Path):
        df = make_synthetic_raw()
        save_path = tmp_path / "linear_model.pkl"

        pipeline = make_linear_reg(df, model_filename=save_path, p_value_threshold = 0.05)

        assert hasattr(pipeline, "predict")
        assert save_path.exists()

        df_monthly = linear_data(df)

        X = df_monthly.drop(columns=["r_t"]).iloc[:5]

        # Align columns with those the pipeline expects
        preprocessor = pipeline.named_steps["preprocessor"]
        cols_fit = preprocessor.feature_names_in_

        # Build full DF with all required columns
        X_full = pd.DataFrame(index=df_monthly.index)

        for col in cols_fit:
            X_full[col] = df_monthly[col] if col in df_monthly.columns else 0.0

        X = X_full.iloc[:5]

        preds = pipeline.predict(X)
        assert len(preds) == len(X)

    def test_pipeline_coefficients_exist(self, tmp_path: Path):
        df = make_synthetic_raw()
        save_path = tmp_path / "linear_model.pkl"
        pipeline = make_linear_reg(df, model_filename=save_path, p_value_threshold = 0.05)

        reg = pipeline.named_steps["regressor"]
        assert hasattr(reg, "coef_")
        assert len(reg.coef_) > 0"""
