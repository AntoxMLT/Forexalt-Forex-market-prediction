import pandas as pd

def process_feature(data: pd.DataFrame, date: str = 'date', target: str = 'DEXUSEU') -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:

    """
    Prepares the raw DataFrame for modeling.

    Actions:
    1. Selects the relevant columns (regressors + target).
    2. Converts the date column to a Datetime index.
    3. Splits and returns the predictors X and the target (y).

    Args:
        data: The raw DataFrame.
        date: The name of the column containing the dates.
        target: The name of the target column Y.

    Returns:
        A tuple (X, y, data_processed) where: # <-- CHANGED: Added data_processed
        - X is the DataFrame of predictors.
        - y is the DataFrame of the target.
        - data_processed is the full cleaned DataFrame (X and y combined).
    """
    
    # Define the list of predictor columns
    regressor = [
        'FEDFUNDS', 
        'CPIAUCSL', 
        'irt_lt_mcby_m', 
    ]
    
    # Create a full list of columns to keep
    all_variables = [date] + [target] + regressor
    
    try:
        # Filter the DataFrame and create a copy to avoid warnings !
        data_processed = data[all_variables].copy()

    except KeyError as e:
        # Handle error if a column is missing
        print(f"Error: A column is missing from the input DataFrame. {e}")
        raise
        
    # Convert the date column to datetime objects
    data_processed[date] = pd.to_datetime(data_processed[date])
    data_processed = data_processed.set_index(date)
    
    # Drop any rows with missing (NaN) values
    data_processed = data_processed.dropna()

    # Split into target (y) and predictors (X)
    y = data_processed[[target]]  # Double brackets keep it as a DataFrame
    X = data_processed[regressor]

    return X, y, data_processed


