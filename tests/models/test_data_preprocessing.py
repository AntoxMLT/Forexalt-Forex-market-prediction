import pandas as pd
import numpy as np
import pytest
from pandas.testing import assert_frame_equal
from models.feature_selection import process_feature


def test_process_feature():

    """
    Tests the main success case:
    - Selects correct columns
    - Drops rows with NaN
    - Sets the date index
    - Splits X and y correctly
    """
    
    # 1. ARRANGE: Create mock input data
    data = {
        'date': ['2025-01-01', '2025-01-02', '2025-01-03'],
        'DEXUSEU': [1.1, 1.2, 1.3],
        'FEDFUNDS': [3.0, 3.1, 3.2],
        'CPIAUCSL': [100, np.nan, 102],    # <- Add a NaN to test the dropna
        'irt_lt_mcby_m': [2.5, 2.6, 2.7],
        'useless_col': ['A', 'B', 'C']     # <- Add a column to be ignored
    }
    data_input = pd.DataFrame(data)

    # 2. ACT: Call the function
    X, y, processed = process_feature(data_input)

    # 3. ASSERT: Define what the outputs should look like
    
    # The '2025-01-02' row should be dropped
    expected_index = pd.to_datetime(['2025-01-01', '2025-01-03'])
    expected_index.name = 'date'

    # Expected target (y)
    expected_y_data = {'DEXUSEU': [1.1, 1.3]}
    expected_y = pd.DataFrame(expected_y_data, index=expected_index)

    # Expected predictors (X)
    expected_X_data = {
        'FEDFUNDS': [3.0, 3.2],
        'CPIAUCSL': [100.0, 102.0],
        'irt_lt_mcby_m': [2.5, 2.7]
    }
    expected_X = pd.DataFrame(expected_X_data, index=expected_index)
    
    # Expected combined dataframe
    expected_processed = pd.concat([expected_y, expected_X], axis=1)

    # Check that the frames are identical
    assert_frame_equal(y, expected_y)
    assert_frame_equal(X, expected_X)
    assert_frame_equal(processed, expected_processed)
    
    # Check that the index is a DatetimeIndex
    assert isinstance(X.index, pd.DatetimeIndex)


def test_process_features_missing_column():
    """
    Tests that the function fails correctly if a required column is missing.
    """
    # 1. ARRANGE: Data missing the 'FEDFUNDS' column
    data = {
        'date': ['2025-01-01'],
        'DEXUSEU': [1.1],
        'CPIAUCSL': [100], 
        'irt_lt_mcby_m': [2.5] 
    }
    data_input = pd.DataFrame(data)

    # 2. ACT & 3. ASSERT:
    # We assert that running the function MUST raise a KeyError
    with pytest.raises(KeyError):
        process_feature(data_input)