import matplotlib.pyplot as plt
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import numpy as np

BRAND_GREEN = "#007F5F"
BACKGROUND = "#FFFFFF"

def result_model(model, X_test, y_test, metric="R2"):
    """
    Compute a regression performance metric for a trained model on test data.

    Parameters
    ----------
    model : sklearn.base.BaseEstimator
        Trained regression model with a `predict` method.
    X_test : array-like or pandas.DataFrame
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

    Returns
    -------
    float
        The computed metric value.

    Raises
    ------
    ValueError
        If the specified metric is not recognized.
    """
    y_pred = model.predict(X_test)
    metric = metric.upper()

    if metric == "MSE":
        return mean_squared_error(y_test, y_pred)
    elif metric == "RMSE":
        return mean_squared_error(y_test, y_pred, squared=False)
    elif metric == "MAE":
        return mean_absolute_error(y_test, y_pred)
    elif metric == "R2":
        return r2_score(y_test, y_pred)
    else:
        raise ValueError("Unknown metric. Choose from: 'MSE', 'RMSE', 'MAE', 'R2'.")


def visualize_model_results(model_results, metric_name="R2"):
    """
    Display a bar chart comparing regression model performance.

    Parameters
    ----------
    model_results : dict
        Dictionary mapping model names (str) to their evaluation scores (float).
    metric_name : str, optional
        Name of the metric displayed on the y-axis and in the chart title.
        Default is "R2".

    Returns
    -------
    None
        Displays a matplotlib bar plot.
    """
    plt.figure(figsize=(8, 5), facecolor=BACKGROUND)
    ax = plt.gca()
    ax.set_facecolor(BACKGROUND)

    models = list(model_results.keys())
    scores = list(model_results.values())

    bars = plt.bar(models, scores, color=BRAND_GREEN, edgecolor="black", linewidth=0.8)

    for bar in bars:
        height = bar.get_height()
        plt.text(bar.get_x() + bar.get_width() / 2, height + 0.005,
                 f"{height:.3f}", ha="center", va="bottom", fontsize=10, color="black")

    plt.title(f"Model Comparison ({metric_name})", fontsize=14, color="black", pad=15)
    plt.ylabel(metric_name, fontsize=12, color="black")
    plt.xticks(rotation=20, fontsize=10, color="black")
    plt.yticks(fontsize=10, color="black")
    plt.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    plt.show()

