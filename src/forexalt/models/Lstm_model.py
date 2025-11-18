import os
import pickle
from pathlib import Path
import numpy as np
import tensorflow as tf
from tensorflow.keras.callbacks import EarlyStopping
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout, Bidirectional
import logging

logger = logging.getLogger(__name__)

def lstm_model_train(input_shape):
    """
    Constructs a robust Stacked Bidirectional LSTM model suitable for noisy time-series data.

    Args:
        input_shape (tuple): Shape of the input sequences (Time Steps, Features).

    Returns:
        tf.keras.Model: Compiled Keras Sequential Model.
    """
    logger.info(f"Building BiLSTM model with input shape: {input_shape}")
    model = Sequential()
    model.add(Bidirectional(
        LSTM(units=64, return_sequences=True), 
        input_shape=input_shape
    ))
    model.add(Dropout(0.2))
    model.add(LSTM(units=32, return_sequences=False))
    model.add(Dropout(0.1))
    model.add(Dense(units=1, activation='linear'))

    # Compilation
    model.compile(
        optimizer='adam',
        loss='mse',
        metrics=['mae'] # Mean Absolute Error : easy for interpretation
    )
    
    logger.info("Model compiled successfully.")
    return model

def train_evaluate_lstm(
    model_builder_func,
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_test: np.ndarray,
    y_test: np.ndarray,
    models_dir: Path,
    model_name: str = "lstm_model_v1",
    epochs: int = 50,
    batch_size: int = 32,
):
    """
    Handles training, evaluation, and saving of the LSTM model.
    Args:
        model_builder_func: The function that builds the compiled model (e.g., lstm_model_train).
        X_train, y_train, X_test, y_test: The pre-processed and scaled data tensors.
        models_dir (Path): Directory for saving the model.
        model_name (str): Base name for saving files.
        epochs (int): Max training epochs.
        batch_size (int): Training batch size.
    
    Returns:
        tf.keras.Model: The trained model.
    """
    input_shape = (X_train.shape[1], X_train.shape[2])
    model = model_builder_func(input_shape)
    callback = EarlyStopping(
        monitor='val_loss', 
        patience=5, 
        restore_best_weights=True
    )
    logger.info(f"Starting model training for up to {epochs} epochs...")
    history = model.fit(
        X_train, 
        y_train,
        epochs=epochs,
        batch_size=batch_size,
        validation_data=(X_test, y_test),
        callbacks=[callback],
        shuffle=False,
        verbose=1
    )
    logger.info("Training finished. Evaluating final performance...")
    loss, mae = model.evaluate(X_test, y_test, verbose=0)
    logger.info("--- Performance (Test Set) ---")
    logger.info(f"Final Test Loss (MSE): {loss:.6f}")
    logger.info(f"Final Test MAE: {mae:.6f}")
    models_dir.mkdir(parents=True, exist_ok=True)
    keras_save_path = models_dir / f"{model_name}.keras"
    try:
        model.save(keras_save_path)
        logger.info(f"Keras model saved successfully to: {keras_save_path}")
        
    except Exception as e:
        logger.error(f"Error saving Keras model: {e}")
        raise 
    return model

