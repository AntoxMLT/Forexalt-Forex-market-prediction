import matplotlib.pyplot as plt
import numpy as np
import pytest

from forexalt.analysis.model_quality import (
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
        value_perfect = result_model(model, x_test, y_test, metric="MSE")
        
        y_imperfect = y_test + 2.0
        value_imperfect = result_model(model, x_test, y_imperfect, metric="MSE")

        assert isinstance(value_perfect, float)
        assert value_perfect == 0.0
        assert value_imperfect == 4.0

    def test_rmse(self, model, test_data):
        x_test, y_test = test_data
        value_perfect = result_model(model, x_test, y_test, metric="RMSE")

        y_imperfect = y_test + 2.0
        value_imperfect = result_model(model, x_test, y_imperfect, metric="RMSE")

        assert isinstance(value_perfect, float)
        assert value_perfect == 0.0
        assert value_imperfect == 2.0

    def test_mae(self, model, test_data):
        x_test, y_test = test_data
        value_perfect = result_model(model, x_test, y_test, metric="MAE")

        y_imperfect = y_test - 2.0
        value_imperfect = result_model(model, x_test, y_imperfect, metric="MAE")

        assert isinstance(value_perfect, float)
        assert value_perfect == 0.0
        assert value_imperfect == 2.0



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

        plt.ioff()
        # Clear previous figures to ensure clean state
        plt.close("all")

        result = visualize_model_results(model_results)
        
        assert result is None

        figs = plt.get_fignums()
        assert len(figs) > 0

        fig = plt.gcf()
        ax = plt.gca()

        # Assuming the visualization uses a bar chart
        bars = ax.patches
        assert len(bars) == 2
        
        heights = [rect.get_height() for rect in bars]
        assert 0.95 in heights
        assert 0.87 in heights
        
        xticklabels = [label.get_text() for label in ax.get_xticklabels()]
        assert "ModelA" in xticklabels
        assert "ModelB" in xticklabels

        plt.close("all")