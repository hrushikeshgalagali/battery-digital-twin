"""Compare the supplied saved Keras model and NumPy engine on synthetic windows.

No retraining; no dataset accuracy claim. Use raw model fractions before clipping.
Run from backend after installing TensorFlow CPU.
"""
import json
from pathlib import Path
import numpy as np
import tensorflow as tf
from app.ai.model_loader import ArrayScaler, NumpyCnnBilstmEngine


def main():
    base = Path(__file__).resolve().parents[1] / "models"
    engine = NumpyCnnBilstmEngine(str(base / "soc_cnn_bilstm_weights_raw.npz"))
    scaler = ArrayScaler(base / "soc_scaler.json")
    keras = tf.keras.models.load_model(base / "soc_cnn_bilstm_model.keras",
                                       compile=False, safe_mode=True)
    rng = np.random.default_rng(2026)
    t = np.linspace(0, 1, 50)
    windows = [np.tile([v, -1.0, 27.0], (50, 1)) for v in (3.3, 3.8, 4.1)]
    for v in (3.4, 3.7, 4.0):
        for amp in (0.2, 0.8):
            windows.append(np.column_stack([
                v - 0.06*t + rng.normal(0, 0.005, 50),
                -0.8 + amp*np.sin(2*np.pi*t),
                25 + 3*t
            ]))
    inputs = np.asarray([scaler.transform(w) for w in windows], dtype=np.float32)
    native = np.asarray(keras(inputs, training=False)).reshape(-1)
    numpy_pred = np.asarray([engine.predict(x) for x in inputs])
    if not np.isfinite(native).all() or not np.isfinite(numpy_pred).all():
        raise AssertionError("Non-finite prediction")
    difference_pp = np.abs(native - numpy_pred)*100
    result = {
        "windows": len(windows),
        "tensorflow": tf.__version__,
        "keras_soc_percent": (native*100).tolist(),
        "numpy_soc_percent": (numpy_pred*100).tolist(),
        "max_abs_difference_percentage_points": float(difference_pp.max()),
        "mean_abs_difference_percentage_points": float(difference_pp.mean()),
        "tolerance_percentage_points": 0.02,
        "scope": "Synthetic input-window inference parity, not ground-truth model accuracy."
    }
    print(json.dumps(result, indent=2))
    if difference_pp.max() > 0.02:
        raise AssertionError("Keras and NumPy raw predictions differ above 0.02 percentage points")


if __name__ == "__main__":
    main()
