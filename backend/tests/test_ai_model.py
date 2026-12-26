"""
Tests for CNN-BiLSTM SOC Model Loader and Inference Engine
"""

import numpy as np
import pytest
from app.ai.model_loader import ModelLoader


def test_ai_model_loader_initialization():
    loader = ModelLoader()
    loader.try_load()
    status = loader.status_dict()

    assert status["is_ready"] is True
    assert status["inference_enabled"] is True
    assert status["n_features"] == 3
    assert status["window_length"] == 50
    assert status["model_file_exists"] is True
    assert status["scaler_file_exists"] is True


def test_ai_model_prediction_range():
    loader = ModelLoader()
    loader.try_load()
    assert loader.is_ready is True

    # 50-step window: 3.8 V cell, -1.0 A discharge, 27.0 °C
    window = np.column_stack([
        np.full(50, 3.8),
        np.full(50, -1.0),
        np.full(50, 27.0),
    ])

    soc_pred = loader.predict(window)
    assert soc_pred is not None
    assert 0.0 <= soc_pred <= 100.0


def test_ai_model_soc_monotonicity():
    loader = ModelLoader()
    loader.try_load()
    assert loader.is_ready is True

    # High charge vs low charge window
    high_v = np.column_stack([np.full(50, 4.1), np.full(50, -1.0), np.full(50, 26.0)])
    low_v = np.column_stack([np.full(50, 3.3), np.full(50, -1.0), np.full(50, 28.0)])

    soc_high = loader.predict(high_v)
    soc_low = loader.predict(low_v)

    assert soc_high is not None and soc_low is not None
    assert soc_high > soc_low
