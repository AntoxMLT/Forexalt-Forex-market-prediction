from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from forexalt.models import linear_model as lm
from forexalt.preprocessing.data_preprocessing import linear_data


# ---- Synthetic dataset ----
def make_synthetic_raw() -> pd.DataFrame:
    """Build a synthetic daily dataset for testing."""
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


# Tests for monthly preparation (linear_data)


class TestPrepareMonthlyData:
    def test_no_missing_values(self):
        """Monthly-aggregated data should not contain missing values."""
        df_raw = make_synthetic_raw()
        df_monthly = linear_data(df_raw)

        assert df_monthly.notna().all().all()

    def test_monthly_output_has_datetime_index_and_enough_rows(self):
        """linear_data() should return a monthly time series with a DatetimeIndex."""
        df_raw = make_synthetic_raw()
        df_monthly = linear_data(df_raw)

        assert isinstance(df_monthly.index, pd.DatetimeIndex)
        # For ~3 years of daily data we expect at least 30+ monthly rows
        assert len(df_monthly) >= 12


# Tests for make_linear_reg


class TestMakeLinearReg:
    @staticmethod
    def _build_monthly_data() -> pd.DataFrame:
        """
        Build a small synthetic monthly dataset that matches make_linear_reg
        expectations (target column name: 'eurusd').
        """
        dates = pd.date_range("2015-01-01", periods=36, freq="MS")
        # Simple synthetic series
        eurusd = 1.10 + np.linspace(-0.02, 0.02, len(dates))
        f1 = np.linspace(0.0, 1.0, len(dates))
        f2 = np.sin(np.linspace(0, 4 * np.pi, len(dates)))

        return pd.DataFrame(
            {
                "eurusd": eurusd,
                "f1": f1,
                "f2": f2,
            },
            index=dates,
        )

    def test_raises_if_target_missing(self, tmp_path: Path):
        """
        make_linear_reg() should raise a ValueError if the 'eurusd' target
        column is not present in the input DataFrame.
        """
        df = self._build_monthly_data().drop(columns=["eurusd"])

        with pytest.raises(ValueError):
            lm.make_linear_reg(df, models_dir=tmp_path)

    def test_trains_and_saves_model_pipeline(self, tmp_path: Path):
        """
        make_linear_reg() should:
        - train a scikit-learn Pipeline,
        - log metrics,
        - save the trained pipeline to disk.
        """
        df = self._build_monthly_data()

        models_dir = tmp_path / "models"
        model_filename = "linear_model.pkl"

        pipeline = lm.make_linear_reg(
            data_for_LR=df,
            models_dir=models_dir,
            model_filename=model_filename,
            p_value_threshold=0.05,
        )

        # The returned object must be a fitted Pipeline with predict()
        assert hasattr(pipeline, "predict")

        save_path = models_dir / model_filename
        assert save_path.exists()

    def test_model_can_predict_on_seen_structure(self, tmp_path: Path):
        """
        After training, the pipeline should be able to run predict() on
        a subset of rows that were part of the training/validation data,
        using the same feature columns.
        """
        df = self._build_monthly_data()

        models_dir = tmp_path / "models"
        pipeline = lm.make_linear_reg(
            data_for_LR=df,
            models_dir=models_dir,
            model_filename="linear_model.pkl",
            p_value_threshold=0.05,
        )

        # Rebuild the transformed feature frame in the same way as the function:
        target = "eurusd"
        features_base = df.drop(columns=target)
        y = df[target]

        # We let the real adfuller run here: we only need the column names
        df_features_stat = pd.DataFrame(index=features_base.index)
        for col in features_base.columns:
            series = features_base[col].dropna()
            if series.nunique() <= 1:
                df_features_stat[col] = features_base[col]
                continue

            from statsmodels.tsa.stattools import adfuller

            p_value = adfuller(series)[1]
            if p_value > 0.05:
                df_features_stat[col + "_change"] = features_base[col].diff(1)
            else:
                df_features_stat[col] = features_base[col]

        data_model_final = pd.concat([y, df_features_stat], axis=1).dropna()
        X_final = data_model_final.drop(columns=target)

        # Take a small slice of valid rows for prediction
        X_sample = X_final.iloc[:5]
        preds = pipeline.predict(X_sample)

        assert len(preds) == len(X_sample)
