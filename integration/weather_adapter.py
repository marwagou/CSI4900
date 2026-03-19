# integration/weather_adapter.py
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import List

import joblib
import numpy as np
import pandas as pd
import tensorflow as tf


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_DIR = REPO_ROOT / "CNN_Model"
LEGACY_BATCHNORM_KEYS = (
    "renorm",
    "renorm_clipping",
    "renorm_momentum",
    "synchronized",
)


@dataclass
class WeatherArtifacts:
    model: tf.keras.Model
    input_scaler: object
    target_scaler: object
    n_past: int
    n_future: int
    input_features: List[str]
    target_features: List[str]


def _resolve_model_dir(model_dir: str | Path | None) -> Path:
    if model_dir is None:
        return DEFAULT_MODEL_DIR

    candidate = Path(model_dir).expanduser()
    if candidate.is_absolute():
        return candidate

    if candidate.exists():
        return candidate.resolve()

    return (REPO_ROOT / candidate).resolve()


@contextmanager
def _legacy_batchnorm_compat():
    patched_classes: list[tuple[type, object]] = []
    seen: set[int] = set()

    candidates = [tf.keras.layers.BatchNormalization]
    try:
        import keras

        candidates.append(keras.layers.BatchNormalization)
    except Exception:
        pass

    for cls in candidates:
        cls_id = id(cls)
        if cls_id in seen:
            continue
        seen.add(cls_id)

        original_init = cls.__init__

        def patched_init(self, *args, __original_init=original_init, **kwargs):
            for key in LEGACY_BATCHNORM_KEYS:
                kwargs.pop(key, None)
            return __original_init(self, *args, **kwargs)

        cls.__init__ = patched_init
        patched_classes.append((cls, original_init))

    try:
        yield
    finally:
        for cls, original_init in reversed(patched_classes):
            cls.__init__ = original_init


def load_weather_artifacts(
    model_dir: str | Path | None = None,
    model_name: str = "hybrid_weather_model.keras",
    npz_name: str = "hybrid_preprocessed_data.npz",
    input_scaler_name: str = "input_scaler.joblib",
    target_scaler_name: str = "target_scaler.joblib",
) -> WeatherArtifacts:
    model_dir = _resolve_model_dir(model_dir)

    meta = np.load(model_dir / npz_name, allow_pickle=True)
    n_past = int(meta["n_past"])
    n_future = int(meta["n_future"])
    input_features = [str(feature) for feature in meta["input_features"]]
    target_features = [str(feature) for feature in meta["target_features"]]

    # compile=False avoids optimizer/metrics deserialization issues
    with _legacy_batchnorm_compat():
        model = tf.keras.models.load_model(
            model_dir / model_name,
            compile=False,
        )

    input_scaler = joblib.load(model_dir / input_scaler_name)
    target_scaler = joblib.load(model_dir / target_scaler_name)

    return WeatherArtifacts(
        model=model,
        input_scaler=input_scaler,
        target_scaler=target_scaler,
        n_past=n_past,
        n_future=n_future,
        input_features=input_features,
        target_features=target_features,
    )


def scale_window(input_scaler, X_window_raw: np.ndarray) -> np.ndarray:
    """
    Scaler expects 2D (samples, features).
    We flatten (batch*time, features), transform, then reshape back.
    """
    b, t, f = X_window_raw.shape
    X2 = X_window_raw.reshape(-1, f)
    feature_names = list(getattr(input_scaler, "feature_names_in_", []))
    if len(feature_names) == f:
        X2_input = pd.DataFrame(X2, columns=feature_names)
    else:
        X2_input = X2
    X_scaled = input_scaler.transform(X2_input).reshape(b, t, f)
    return X_scaled


def inverse_scale_targets(target_scaler, y_scaled: np.ndarray, n_targets: int) -> np.ndarray:
    """
    Inverse transform targets back to RAW units.
    Supports multiple targets.
    """
    b = y_scaled.shape[0]
    y2 = y_scaled.reshape(-1, n_targets)
    y_raw2 = target_scaler.inverse_transform(y2)
    return y_raw2.reshape(b, -1, n_targets)


def predict_next_days(art: WeatherArtifacts, X_window_raw: np.ndarray) -> np.ndarray:
    """
    X_window_raw: (1, n_past, n_features) in RAW units ordered by art.input_features
    Returns: (n_future, n_targets) in RAW units.
    """
    X_scaled = scale_window(art.input_scaler, X_window_raw)

    yhat = art.model.predict(X_scaled, verbose=0)

    # Handle common output shapes:
    # (1, n_future*n_targets) or (1, n_future, n_targets)
    n_targets = len(art.target_features)

    if yhat.ndim == 2:
        # (1, n_future*n_targets) -> (1, n_future, n_targets)
        yhat = yhat.reshape(1, art.n_future, n_targets)
    elif yhat.ndim == 3:
        # already (1, n_future, n_targets)
        pass
    else:
        raise ValueError(f"Unexpected model output shape: {yhat.shape}")

    y_raw = inverse_scale_targets(art.target_scaler, yhat, n_targets=n_targets)  # (1, n_future, n_targets)
    return y_raw[0]  # (n_future, n_targets)


def predict_tavg_next_days(art: WeatherArtifacts, X_window_raw: np.ndarray) -> np.ndarray:
    """
    Convenience wrapper for your pipeline (if you're only outputting tavg).
    Returns: (n_future,) tavg in RAW units.
    """
    y = predict_next_days(art, X_window_raw)  # (n_future, n_targets)
    if "tavg" not in art.target_features:
        raise ValueError(f"'tavg' not found in target_features={art.target_features}")
    idx = art.target_features.index("tavg")
    return y[:, idx]
