import pandas as pd
import pytest
from statsmodels.regression.linear_model import RegressionResultsWrapper

from models.linear_model import linear_regression

def test_linear_regression():
    """
    Tests the linear_regression function
    to ensure it fits a model and finds the correct coefficients.
    """
    
    # 1. ARRANGE: Create mock data where we know the answer
    # We will model: y = 2*X1 + 5*X2 + 3
    X_data = {
        'X1': [1, 2, 3, 4, 5],
        'X2': [2, 3, 2, 4, 3]
    }
    X = pd.DataFrame(X_data)
    
    # y = (2*X1) + (5*X2) + 3 
    # y = [2+10+3, 4+15+3, 6+10+3, 8+20+3, 10+15+3]
    # y = [15, 22, 19, 31, 28]
    # We add tiny noise (.01) so it's not a perfect fit
    y_data = {'target': [15.01, 22.01, 19.01, 31.01, 28.01]}
    y = pd.DataFrame(y_data)

    # 2. ACT: Call the function
    results = linear_regression(X, y)

    # 3. ASSERT: Check the results
    
    # Check that it returned the correct object type
    assert isinstance(results, RegressionResultsWrapper)
    
    # Check that R-squared is very high (close to 1.0)
    assert results.rsquared > 0.999
    
    # Check the coefficients (the params)
    # 'pytest.approx' checks if a number is "close enough"
    
    # The intercept (B0) should be ~3.0
    assert results.params['const'] == pytest.approx(3.0, abs=0.02)
    
    # The coeff for X1 should be ~2.0
    assert results.params['X1'] == pytest.approx(2.0, abs=0.02)
    
    # The coeff for X2 should be ~5.0
    assert results.params['X2'] == pytest.approx(5.0, abs=0.02)