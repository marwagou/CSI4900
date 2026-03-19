# evaluation/weather_metrics.py
from __future__ import annotations

import numpy as np

from pathlib import Path
import sys

if __package__ in {None, ""}:
    repo_root = Path(__file__).resolve().parents[1]
    repo_root_str = str(repo_root)
    if repo_root_str not in sys.path:
        sys.path.insert(0, repo_root_str)

from integration.weather_adapter import inverse_scale_targets, load_weather_artifacts


def mae(y_true, y_pred) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def rmse(y_true, y_pred) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def backtest_from_npz(model_dir: str | Path = "CNN_Model") -> dict:
    model_dir = Path(model_dir)

    d = np.load(model_dir / "hybrid_preprocessed_data.npz", allow_pickle=True)
    X_test = d["X_test"]
    y_test = d["y_test"]

    art = load_weather_artifacts(model_dir=model_dir)

    yhat = art.model.predict(X_test, verbose=0)
    n_targets = len(art.target_features)

    if yhat.ndim == 2:
        yhat = yhat.reshape(yhat.shape[0], -1, n_targets)
    if y_test.ndim == 2:
        y_test = y_test.reshape(y_test.shape[0], -1, n_targets)

    yhat_raw = inverse_scale_targets(art.target_scaler, yhat, n_targets=n_targets)
    ytest_raw = inverse_scale_targets(art.target_scaler, y_test, n_targets=n_targets)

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
