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


