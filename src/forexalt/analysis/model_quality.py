import matplotlib.pyplot as plt
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    root_mean_squared_error,
)

from forexalt.config.constants import (
    BACKGROUND,
    BRAND_GREEN,
)


def result_model(
    model,
    x_test,
    y_test,
    metric: str = "R2",
) -> float:
    """
    Compute a regression performance metric for a trained model on test data.

    Args:
        model : sklearn.base.BaseEstimator
            Trained regression model with a `predict` method.
        x_test : array-like or pandas.DataFrame
            Test features.
        y_test : array-like or pandas.Series
            True target values for the test set.
        metric : str, optional
            The metric to compute. Must be one of:
            "MSE" (Mean Squared Error),
            "RMSE" (Root Mean Squared Error),
            "MAE" (Mean Absolute Error),
            "R2" (R-squared).
            Default is "R2".

    Returns:
        The computed metric value.

    Raises:
        ValueError : If the specified metric is not recognized.
    """
    y_pred = model.predict(x_test)
    metric = metric.upper()

    metrics = {
        "MSE": lambda: mean_squared_error(y_test, y_pred),
        "RMSE": lambda: root_mean_squared_error(y_test, y_pred),
        "MAE": lambda: mean_absolute_error(y_test, y_pred),
        "R2": lambda: r2_score(y_test, y_pred),
    }

    if metric not in metrics:
        raise ValueError("Unknown metric. Choose 'MSE', 'RMSE', 'MAE', or 'R2'.")

    return float(metrics[metric]())


def visualize_model_results(
    model_results: dict[str, float],
    metric_name: str = "R2",
) -> None:
    """Display a bar chart comparing regression model performance.

    Args:
        model_results : Dictionary mapping model names (str) to their evaluation scores (float).
        metric_name : Name of the metric displayed on the y-axis and in the chart title. Optional. Defaults to "R2".

    Returns:
        None. Displays a matplotlib bar plot.
    """
    plt.figure(figsize=(8, 5), facecolor=BACKGROUND)
    ax = plt.gca()
    ax.set_facecolor(BACKGROUND)

    models = list(model_results.keys())
    scores = list(model_results.values())

    bars = plt.bar(models, scores, color=BRAND_GREEN, edgecolor="black", linewidth=0.8)

    for bar in bars:
        height = bar.get_height()
        plt.text(
            bar.get_x() + bar.get_width() / 2,
            height + 0.005,
            f"{height:.3f}",
            ha="center",
            va="bottom",
            fontsize=10,
            color="black",
        )

    plt.title(f"Model Comparison ({metric_name})", fontsize=14, color="black", pad=15)
    plt.ylabel(metric_name, fontsize=12, color="black")
    plt.xticks(rotation=20, fontsize=10, color="black")
    plt.yticks(fontsize=10, color="black")
    plt.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    plt.show()
