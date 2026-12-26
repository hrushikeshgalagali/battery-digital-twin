"""
CNN-BiLSTM Model Loader and Inference Engine
============================================
Loads and executes the CNN-BiLSTM State-of-Charge (SOC) estimation model.

Architecture (trained on ICR18650 Li-ion battery dataset):
  - Input: 50 time-step sliding window × 3 features [cell_voltage_V, current_A, temperature_C]
  - Conv1D Block 1: 2× 128 filters (kernel=5, padding="same", ELU), BatchNorm, MaxPool1D(2)
  - Conv1D Block 2: 2× 256 filters (kernel=3, padding="same", ELU), BatchNorm, MaxPool1D(2)
  - BiLSTM Layer 1: Bidirectional LSTM (128 units, return_sequences=True) -> (12, 256)
  - BiLSTM Layer 2: Bidirectional LSTM (64 units, return_sequences=False) -> (128,)
  - Decision Head: Dense(256, ELU) -> Dense(128, ELU) -> Dense(1, Linear)
  - Normalization: StandardScaler (fitted to NASA battery dataset)

Engine strategy:
  1. Primary: Optimized NumPy neural engine loading weights from H5/NPZ
     (runtime depends on platform and supplied weights).
  2. Secondary: Keras/TensorFlow model loading when TF runtime is healthy.
"""

from __future__ import annotations

import logging
import os
from typing import Optional, List, Tuple

import numpy as np

logger = logging.getLogger("battery_twin.ai")

# Candidate model paths (checked in order of preference)
CANDIDATE_MODEL_PATHS = ["models/soc_cnn_bilstm_weights_raw.npz", "models/soc_cnn_bilstm_model.h5", "models/soc_cnn_bilstm_model.keras"]
CANDIDATE_SCALER_PATHS = ["models/soc_scaler.json"]


class ArrayScaler:
    def __init__(self, path):
        import json
        with open(path) as handle:
            data = json.load(handle)
        self.mean = np.asarray(data["mean"])
        self.scale = np.asarray(data["scale"])
        if self.mean.shape != (3,) or self.scale.shape != (3,) or np.any(self.scale <= 0):
            raise ValueError("Expected three positive scaler values")

    def transform(self, values):
        return (values - self.mean) / self.scale


def _elu(x: np.ndarray) -> np.ndarray:
    return np.where(x > 0, x, np.exp(np.clip(x, -50.0, 50.0)) - 1.0)


def _sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def _conv1d_same(x: np.ndarray, kernel: np.ndarray, bias: np.ndarray) -> np.ndarray:
    """1D convolution with 'same' zero-padding.
    x: (T, Cin), kernel: (K, Cin, Cout), bias: (Cout,)
    """
    K, Cin, Cout = kernel.shape
    T = x.shape[0]
    pad_left = (K - 1) // 2
    pad_right = (K - 1) - pad_left
    x_pad = np.pad(x, ((pad_left, pad_right), (0, 0)), mode="constant")
    out = np.zeros((T, Cout), dtype=np.float32)
    for t in range(T):
        patch = x_pad[t : t + K, :]
        out[t] = np.sum(patch[:, :, None] * kernel, axis=(0, 1)) + bias
    return out


def _batch_norm(
    x: np.ndarray, gamma: np.ndarray, beta: np.ndarray, mean: np.ndarray, var: np.ndarray, eps: float = 1e-3
) -> np.ndarray:
    return gamma * (x - mean) / np.sqrt(var + eps) + beta


def _max_pool1d(x: np.ndarray, pool_size: int = 2) -> np.ndarray:
    T, C = x.shape
    T_out = T // pool_size
    return np.max(x[: T_out * pool_size].reshape(T_out, pool_size, C), axis=1)


def _run_lstm(
    x: np.ndarray,
    W_x: np.ndarray,
    W_h: np.ndarray,
    b: np.ndarray,
    return_sequences: bool = True,
    go_backwards: bool = False,
) -> np.ndarray:
    """LSTM cell forward propagation.
    Gates: i, f, c, o (Standard Keras LSTM gate ordering)
    W_x: (Cin, 4*units), W_h: (units, 4*units), b: (4*units,)
    """
    units = W_h.shape[0]
    seq = x[::-1] if go_backwards else x
    h = np.zeros(units, dtype=np.float32)
    c = np.zeros(units, dtype=np.float32)
    outputs = []
    for xt in seq:
        z = xt @ W_x + h @ W_h + b
        i = _sigmoid(z[0 * units : 1 * units])
        f = _sigmoid(z[1 * units : 2 * units])
        c_tilde = np.tanh(z[2 * units : 3 * units])
        o = _sigmoid(z[3 * units : 4 * units])
        c = f * c + i * c_tilde
        h = o * np.tanh(c)
        outputs.append(h)
    if go_backwards:
        outputs = outputs[::-1]
    return np.array(outputs, dtype=np.float32) if return_sequences else h


class NumpyCnnBilstmEngine:
    """NumPy neural engine for CNN-BiLSTM inference."""

    def __init__(self, h5_path: str):
        self.h5_path = h5_path
        if h5_path.endswith(".npz"):
            names = """k0 b0 g0 bt0 m0 v0 k1 b1 g1 bt1 m1 v1 k2 b2 g2 bt2 m2 v2 k3 b3 g3 bt3 m3 v3 fwd_k fwd_rk fwd_b bwd_k bwd_rk bwd_b fwd_k2 fwd_rk2 fwd_b2 bwd_k2 bwd_rk2 bwd_b2 d0_k d0_b d1_k d1_b d2_k d2_b""".split()
            with np.load(h5_path, allow_pickle=False) as weights:
                for i, name in enumerate(names):
                    setattr(self, name, weights[f"arr_{i}"])
            return

        import h5py
        with h5py.File(h5_path, "r") as f:
            mw = f["model_weights"]

            # Block 1
            self.k0 = mw["conv1d/conv1d/kernel"][:]
            self.b0 = mw["conv1d/conv1d/bias"][:]
            self.g0 = mw["batch_normalization/batch_normalization/gamma"][:]
            self.bt0 = mw["batch_normalization/batch_normalization/beta"][:]
            self.m0 = mw["batch_normalization/batch_normalization/moving_mean"][:]
            self.v0 = mw["batch_normalization/batch_normalization/moving_variance"][:]

            self.k1 = mw["conv1d_1/conv1d_1/kernel"][:]
            self.b1 = mw["conv1d_1/conv1d_1/bias"][:]
            self.g1 = mw["batch_normalization_1/batch_normalization_1/gamma"][:]
            self.bt1 = mw["batch_normalization_1/batch_normalization_1/beta"][:]
            self.m1 = mw["batch_normalization_1/batch_normalization_1/moving_mean"][:]
            self.v1 = mw["batch_normalization_1/batch_normalization_1/moving_variance"][:]

            # Block 2
            self.k2 = mw["conv1d_2/conv1d_2/kernel"][:]
            self.b2 = mw["conv1d_2/conv1d_2/bias"][:]
            self.g2 = mw["batch_normalization_2/batch_normalization_2/gamma"][:]
            self.bt2 = mw["batch_normalization_2/batch_normalization_2/beta"][:]
            self.m2 = mw["batch_normalization_2/batch_normalization_2/moving_mean"][:]
            self.v2 = mw["batch_normalization_2/batch_normalization_2/moving_variance"][:]

            self.k3 = mw["conv1d_3/conv1d_3/kernel"][:]
            self.b3 = mw["conv1d_3/conv1d_3/bias"][:]
            self.g3 = mw["batch_normalization_3/batch_normalization_3/gamma"][:]
            self.bt3 = mw["batch_normalization_3/batch_normalization_3/beta"][:]
            self.m3 = mw["batch_normalization_3/batch_normalization_3/moving_mean"][:]
            self.v3 = mw["batch_normalization_3/batch_normalization_3/moving_variance"][:]

            # BiLSTM 1 (128 units, sequences=True)
            self.fwd_k = mw["bidirectional/forward_lstm/lstm_cell/kernel"][:]
            self.fwd_rk = mw["bidirectional/forward_lstm/lstm_cell/recurrent_kernel"][:]
            self.fwd_b = mw["bidirectional/forward_lstm/lstm_cell/bias"][:]
            self.bwd_k = mw["bidirectional/backward_lstm/lstm_cell/kernel"][:]
            self.bwd_rk = mw["bidirectional/backward_lstm/lstm_cell/recurrent_kernel"][:]
            self.bwd_b = mw["bidirectional/backward_lstm/lstm_cell/bias"][:]

            # BiLSTM 2 (64 units, sequences=False)
            self.fwd_k2 = mw["bidirectional_1/forward_lstm_1/lstm_cell/kernel"][:]
            self.fwd_rk2 = mw["bidirectional_1/forward_lstm_1/lstm_cell/recurrent_kernel"][:]
            self.fwd_b2 = mw["bidirectional_1/forward_lstm_1/lstm_cell/bias"][:]
            self.bwd_k2 = mw["bidirectional_1/backward_lstm_1/lstm_cell/kernel"][:]
            self.bwd_rk2 = mw["bidirectional_1/backward_lstm_1/lstm_cell/recurrent_kernel"][:]
            self.bwd_b2 = mw["bidirectional_1/backward_lstm_1/lstm_cell/bias"][:]

            # Dense Head
            self.d0_k = mw["dense/dense/kernel"][:]
            self.d0_b = mw["dense/dense/bias"][:]
            self.d1_k = mw["dense_1/dense_1/kernel"][:]
            self.d1_b = mw["dense_1/dense_1/bias"][:]
            self.d2_k = mw["dense_2/dense_2/kernel"][:]
            self.d2_b = mw["dense_2/dense_2/bias"][:]

    def predict(self, scaled_seq: np.ndarray) -> float:
        """scaled_seq: shape (50, 3) normalized by StandardScaler."""
        x = _elu(_conv1d_same(scaled_seq, self.k0, self.b0))
        x = _batch_norm(x, self.g0, self.bt0, self.m0, self.v0)
        x = _elu(_conv1d_same(x, self.k1, self.b1))
        x = _batch_norm(x, self.g1, self.bt1, self.m1, self.v1)
        x = _max_pool1d(x, 2)

        x = _elu(_conv1d_same(x, self.k2, self.b2))
        x = _batch_norm(x, self.g2, self.bt2, self.m2, self.v2)
        x = _elu(_conv1d_same(x, self.k3, self.b3))
        x = _batch_norm(x, self.g3, self.bt3, self.m3, self.v3)
        x = _max_pool1d(x, 2)

        h_f = _run_lstm(x, self.fwd_k, self.fwd_rk, self.fwd_b, return_sequences=True, go_backwards=False)
        h_b = _run_lstm(x, self.bwd_k, self.bwd_rk, self.bwd_b, return_sequences=True, go_backwards=True)
        x = np.concatenate([h_f, h_b], axis=-1)

        h_f2 = _run_lstm(x, self.fwd_k2, self.fwd_rk2, self.fwd_b2, return_sequences=False, go_backwards=False)
        h_b2 = _run_lstm(x, self.bwd_k2, self.bwd_rk2, self.bwd_b2, return_sequences=False, go_backwards=True)
        x = np.concatenate([h_f2, h_b2], axis=-1)

        x = _elu(x @ self.d0_k + self.d0_b)
        x = _elu(x @ self.d1_k + self.d1_b)
        out = float((x @ self.d2_k + self.d2_b)[0])
        return out


class ModelLoader:
    """Manages AI model loading, validation, and inference."""

    def __init__(self):
        self.model = None
        self.scaler = None
        self.engine: Optional[NumpyCnnBilstmEngine] = None
        self.is_ready: bool = False
        self.n_features: Optional[int] = 3
        self.window_length: Optional[int] = 50
        self.output_scale: str = "fraction_to_percent"
        self.error_message: Optional[str] = None
        self.model_path: str = ""
        self.scaler_path: str = ""
        import importlib.util
        self.tf_available = importlib.util.find_spec("tensorflow") is not None
        self.joblib_available: bool = True
        self._find_paths()

    def _find_paths(self):
        # Locate model
        for p in CANDIDATE_MODEL_PATHS:
            if os.path.exists(p):
                self.model_path = p
                break
        if not self.model_path:
            self.model_path = "models/soc_cnn_bilstm_model.h5"

        # Locate scaler
        for p in CANDIDATE_SCALER_PATHS:
            if os.path.exists(p):
                self.scaler_path = p
                break
        if not self.scaler_path:
            self.scaler_path = "models/soc_scaler.pkl"

    def try_load(self):
        """Attempt to load model and scaler."""
        self.is_ready = False
        self.engine = None
        self.model = None
        self.error_message = None
        self._find_paths()

        if not os.path.exists(self.model_path):
            self.error_message = f"Model file not found: {self.model_path}"
            logger.warning(self.error_message)
            return

        if not os.path.exists(self.scaler_path):
            self.error_message = f"Scaler file not found: {self.scaler_path}"
            logger.warning(self.error_message)
            return

        # Load numeric scaler without executing pickle files.
        try:
            self.scaler = ArrayScaler(self.scaler_path)
        except Exception as exc:
            self.error_message = f"Failed to load scaler: {exc}"
            return

        # 2. Load Neural Engine
        try:
            # Load H5 model via NumpyCnnBilstmEngine
            if self.model_path.endswith((".h5", ".npz")):
                self.engine = NumpyCnnBilstmEngine(self.model_path)
                self.is_ready = True
                self.n_features = 3
                self.window_length = 50
                self.output_scale = "fraction_to_percent"
                logger.info("CNN-BiLSTM neural engine initialized successfully with weights from %s", self.model_path)
                return
        except Exception as exc:
            logger.warning("H5 neural engine load failed: %s. Attempting fallback.", exc)

        # 3. Keras Fallback
        try:
            import tensorflow as tf
            self.model = tf.keras.models.load_model(self.model_path, compile=False)
            self.is_ready = True
            shape = self.model.input_shape
            self.window_length = shape[1] if len(shape) == 3 else 1
            self.n_features = shape[-1]
            self.output_scale = "fraction_to_percent"
            logger.info("TensorFlow Keras model loaded: shape=%s", shape)
        except Exception as exc:
            if not self.is_ready:
                self.error_message = f"Failed to initialize model engine: {exc}"
                logger.warning(self.error_message)

    def predict(self, feature_window: np.ndarray) -> Optional[float]:
        """Run inference on a (window_length, n_features) numpy array.

        Returns SOC [%] in [0.0, 100.0] or None.
        """
        if not self.is_ready:
            return None

        try:
            if feature_window.shape != (50, 3) or not np.isfinite(feature_window).all():
                return None

            # Scaler normalization
            scaled = self.scaler.transform(feature_window)

            # Engine inference
            if self.engine is not None:
                val = self.engine.predict(scaled)
            elif self.model is not None:
                x = scaled.reshape(1, self.window_length, self.n_features)
                val = float(self.model.predict(x, verbose=0).flatten()[0])
            else:
                return None

            # The supplied model and original GUI use fraction output.
            val *= 100.0
            if not np.isfinite(val):
                return None

            return float(np.clip(val, 0.0, 100.0))
        except Exception as exc:
            logger.debug("Inference error: %s", exc)
            return None

    def status_dict(self) -> dict:
        return {
            "tf_available": self.tf_available,
            "joblib_available": True,
            "model_path": self.model_path,
            "scaler_path": self.scaler_path,
            "model_file_exists": os.path.exists(self.model_path),
            "scaler_file_exists": os.path.exists(self.scaler_path),
            "is_ready": self.is_ready,
            "n_features": self.n_features,
            "window_length": self.window_length,
            "output_scale": self.output_scale,
            "error_message": self.error_message,
            "inference_enabled": self.is_ready,
        }
