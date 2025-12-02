from pathlib import Path

import numpy as np
import pytest

from forexalt.models import Lstm_model as lm


# Dummy model for fast unit tests of train_evaluate_lstm


class _DummyModel:
    """
    Lightweight stand-in for a Keras model.

    It mimics the methods used in train_evaluate_lstm:
    - fit()
    - evaluate()
    - save()
    """

    def __init__(self, input_shape):
        self.input_shape = input_shape
        self.fit_called = False
        self.evaluate_called = False
        self.saved_path = None
        self.last_fit_args = None
        self.last_evaluate_args = None

    def fit(self, X, y, **kwargs):
        self.fit_called = True
        self.last_fit_args = {"X_shape": X.shape, "y_shape": y.shape, "kwargs": kwargs}
        # Simulate a Keras History-like object
        return type("History", (), {"history": {"loss": [1.0]}})()

    def evaluate(self, X, y, verbose=0):
        self.evaluate_called = True
        self.last_evaluate_args = {"X_shape": X.shape, "y_shape": y.shape, "verbose": verbose}
        # Return fake (loss, mae)
        return 0.5, 0.3

    def save(self, path):
        self.saved_path = Path(path)
        self.saved_path.parent.mkdir(parents=True, exist_ok=True)
        # Write a tiny placeholder file
        self.saved_path.write_bytes(b"DUMMY MODEL")


# Tests for train_evaluate_lstm


class TestTrainEvaluateLstm:
    def test_train_evaluate_lstm_calls_builder_and_saves_model(self, tmp_path: Path):
        """
        train_evaluate_lstm() should:
        - call the provided model_builder_func with correct input_shape,
        - run fit() and evaluate() on the model,
        - save the model to the given directory,
        - and return the trained model.
        """
        # Tiny synthetic dataset: (samples, timesteps, features)
        X_train = np.random.randn(16, 5, 3).astype("float32")
        y_train = np.random.randn(16).astype("float32")
        X_test = np.random.randn(4, 5, 3).astype("float32")
        y_test = np.random.randn(4).astype("float32")

        builder_calls = {"n": 0, "input_shape": None}

        def dummy_builder(input_shape):
            builder_calls["n"] += 1
            builder_calls["input_shape"] = input_shape
            return _DummyModel(input_shape)

        models_dir = tmp_path / "models"

        model = lm.train_evaluate_lstm(
            model_builder_func=dummy_builder,
            X_train=X_train,
            y_train=y_train,
            X_test=X_test,
            y_test=y_test,
            models_dir=models_dir,
            model_name="lstm_test",
            epochs=3,
            batch_size=4,
        )

        # Builder should have been called exactly once with the right shape
        assert builder_calls["n"] == 1
        assert builder_calls["input_shape"] == (X_train.shape[1], X_train.shape[2])

        # Returned model is our dummy instance
        assert isinstance(model, _DummyModel)
        assert model.fit_called is True
        assert model.evaluate_called is True

        # Saved file should exist
        expected_path = models_dir / "lstm_test.keras"
        assert model.saved_path == expected_path
        assert expected_path.exists()

    def test_train_evaluate_lstm_raises_if_save_fails(self, tmp_path: Path):
        """
        If model.save() raises, train_evaluate_lstm should propagate the exception.
        """

        class FailingModel(_DummyModel):
            def save(self, path):
                raise RuntimeError("Save failed")

        def failing_builder(input_shape):
            return FailingModel(input_shape)

        X_train = np.random.randn(8, 4, 2).astype("float32")
        y_train = np.random.randn(8).astype("float32")
        X_test = np.random.randn(2, 4, 2).astype("float32")
        y_test = np.random.randn(2).astype("float32")

        with pytest.raises(RuntimeError):
            lm.train_evaluate_lstm(
                model_builder_func=failing_builder,
                X_train=X_train,
                y_train=y_train,
                X_test=X_test,
                y_test=y_test,
                models_dir=tmp_path,
                model_name="should_fail",
                epochs=2,
                batch_size=2,
            )
