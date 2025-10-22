import pandas as pd
import statsmodels.api as sm
from statsmodels.regression.linear_model import RegressionResultsWrapper

def linear_regression(X: pd.DataFrame, y: pd.DataFrame) -> RegressionResultsWrapper:

    """
    Trains an Ordinary Least Squares (OLS) linear regression model.

    Args:
        X: DataFrame of predictor variables (features).
        y: DataFrame of the target variable.

    Returns:
        The fitted model results object from statsmodels.
    """
    
    # We must add an intercept manually.
    X_train = sm.add_constant(X)
    
    # Create the model
    model = sm.OLS(y, X_train)
    results = model.fit()
    
    return results