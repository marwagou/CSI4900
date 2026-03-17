# evaluation/weather_metrics.py
from __future__ import annotations

import numpy as np
import joblib
import tensorflow as tf

from pathlib import Path


def mae(y_true, y_pred) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def rmse(y_true, y_pred) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def backtest_from_npz(model_dir: str | Path = "CNN_Model") -> dict:
    model_dir = Path(model_dir)

    d = np.load(model_dir / "hybrid_preprocessed_data.npz", allow_pickle=True)
    X_test = d["X_test"]
    y_test = d["y_test"]

    model = tf.keras.models.load_model(model_dir / "hybrid_weather_model.keras")
    target_scaler = joblib.load(model_dir / "target_scaler.joblib")

    yhat = model.predict(X_test, verbose=0)

    # Assume y_test and yhat are scaled
    yhat_raw = target_scaler.inverse_transform(yhat.reshape(-1, 1)).reshape(yhat.shape)
    ytest_raw = target_scaler.inverse_transform(y_test.reshape(-1, 1)).reshape(y_test.shape)

    out = {
        "MAE_tavg": mae(ytest_raw.flatten(), yhat_raw.flatten()),
        "RMSE_tavg": rmse(ytest_raw.flatten(), yhat_raw.flatten()),
        "y_test_shape": y_test.shape,
        "yhat_shape": yhat.shape,
    }
    return out


if __name__ == "__main__":
    results = backtest_from_npz()
    print("Weather backtest results:")
    for k, v in results.items():
        print(f"{k}: {v}")