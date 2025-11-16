import pytest
import matplotlib.pyplot as plt
import numpy as np

from src.forexalt.analysis.model_quality import (
    result_model,
    visualize_model_results,
)


# ---------------------------------------------------------------------
# Fake model for testing
# ---------------------------------------------------------------------
class DummyModel:
    """Simple fake regression model with a .predict method."""
    def predict(self, x_test):
        return np.array(x_test) * 2  # deterministic transformation


# ---------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------
@pytest.fixture
def model():
    return DummyModel()


@pytest.fixture
def test_data():
    x_test = np.array([1, 2, 3, 4], dtype=float)
    y_test = np.array([2, 4, 6, 8], dtype=float)
    return x_test, y_test


# ---------------------------------------------------------------------
# Tests: result_model
# ---------------------------------------------------------------------
class TestResultModel:
    """
    Unit tests for result_model.

    Tests:
        - Computes each metric correctly.
        - Returns a float.
        - Raises ValueError for invalid metric names.
    """

    def test_mse(self, model, test_data):
        x_test, y_test = test_data
        value = result_model(model, x_test, y_test, metric="MSE")
        assert isinstance(value, float)
        assert value == 0.0

    def test_rmse(self, model, test_data):
        x_test, y_test = test_data
        value = result_model(model, x_test, y_test, metric="RMSE")
        assert value == 0.0

    def test_mae(self, model, test_data):
        x_test, y_test = test_data
        value = result_model(model, x_test, y_test, metric="MAE")
        assert value == 0.0

    def test_r2(self, model, test_data):
        x_test, y_test = test_data
        value = result_model(model, x_test, y_test, metric="R2")
        assert value == 1.0

    def test_invalid_metric(self, model, test_data):
        x_test, y_test = test_data

        with pytest.raises(ValueError, match="Unknown metric"):
            result_model(model, x_test, y_test, metric="WRONG")


# ---------------------------------------------------------------------
# Tests: visualize_model_results
# ---------------------------------------------------------------------
class TestVisualizeModelResults:
    """
    Unit tests for visualize_model_results.

    Tests:
        - Function returns None.
        - Creates a Matplotlib figure without error.
        - Accepts multiple models.
    """

    def test_visualization_runs(self):
        model_results = {"ModelA": 0.95, "ModelB": 0.87}

        # Prevent actual window popup
        plt.ioff()

        result = visualize_model_results(model_results)
        assert result is None  # function does not return anything

        # Check that a figure exists in the Matplotlib state
        assert len(plt.get_fignums()) > 0

        plt.close("all")
