"""Benchmark the CNN-LSTM weather model against simple baselines on the held-out test set.

Baselines
  persistence : every forecast day = last observed daily mean temperature
  climatology : smoothed mean tavg for the target day-of-year, estimated on the TRAINING split only

Usage (from repo root):
  python evaluation/baselines.py            # auto-detects the model folder
  python evaluation/baselines.py --model-dir CNN_Model --out docs
Writes baseline_comparison.png, forecast_vs_actual.png and baseline_results.json to --out.
"""
import argparse, json, os, warnings
import numpy as np, joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")
import tensorflow as tf  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--model-dir", default=None,
                help="folder holding the .keras model, scalers and .npz (auto-detected if omitted)")
ap.add_argument("--out", default="docs")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
NEEDED = ["hybrid_weather_model.keras", "input_scaler.joblib", "target_scaler.joblib", "hybrid_preprocessed_data.npz"]
here = os.path.dirname(os.path.abspath(__file__))
candidates = [a.model_dir] if a.model_dir else [".", "CNN_Model", os.path.join(here, "..", "CNN_Model"), os.path.join(here, "..")]
model_dir = next((c for c in candidates if c and all(os.path.exists(os.path.join(c, f)) for f in NEEDED)), None)
if model_dir is None:
    raise SystemExit("Could not find %s. Pass --model-dir <folder containing them>." % ", ".join(NEEDED))
P = lambda f: os.path.join(model_dir, f)

d = np.load(P("hybrid_preprocessed_data.npz"), allow_pickle=True)
ins, ts = joblib.load(P("input_scaler.joblib")), joblib.load(P("target_scaler.joblib"))
feats = [str(x) for x in d["input_features"]]
model = tf.keras.models.load_model(P("hybrid_weather_model.keras"), compile=False)

H = int(d["n_future"])
inv_y = lambda y: ts.inverse_transform(y.reshape(-1, 1)).reshape(-1, H)
inv_x = lambda X: ins.inverse_transform(X.reshape(-1, X.shape[-1])).reshape(X.shape)
mae = lambda y, p: float(np.mean(np.abs(y - p)))
rmse = lambda y, p: float(np.sqrt(np.mean((y - p) ** 2)))

Xte, yte = inv_x(d["X_test"]), inv_y(d["y_test"])
Xtr, ytr = inv_x(d["X_train"]), inv_y(d["y_train"])

pred = inv_y(model.predict(d["X_test"], verbose=0))

# persistence: last observed tavg = (tmax + tmin) / 2 on the final day of the input window
it, il = feats.index("tmax"), feats.index("tmin")
pers = np.repeat(((Xte[:, -1, it] + Xte[:, -1, il]) / 2)[:, None], H, axis=1)

# climatology: day-of-year recovered from the (sin, cos) encoding; train split only
def doy(X):
    s, c = X[:, -1, feats.index("day_sin")], X[:, -1, feats.index("day_cos")]
    return np.round((np.arctan2(s, c) % (2 * np.pi)) / (2 * np.pi) * 365.25).astype(int) % 366

dtr, dte = doy(Xtr), doy(Xte)
tot, cnt = np.zeros(366), np.zeros(366)
for h in range(H):
    np.add.at(tot, (dtr + 1 + h) % 366, ytr[:, h]); np.add.at(cnt, (dtr + 1 + h) % 366, 1)
clim = tot / np.maximum(cnt, 1)
ext = np.concatenate([clim[-15:], clim, clim[:15]])
clim = np.convolve(ext, np.ones(15) / 15, mode="same")[15:-15]
climo = np.stack([clim[(dte + 1 + h) % 366] for h in range(H)], axis=1)

methods = {"CNN-LSTM (ours)": pred, "Persistence": pers, "Climatology": climo}
res = {n: {"MAE": mae(yte, p), "RMSE": rmse(yte, p),
           "MAE_by_day": [mae(yte[:, h], p[:, h]) for h in range(H)]} for n, p in methods.items()}
res["n_test_windows"] = int(len(yte))
json.dump(res, open(os.path.join(a.out, "baseline_results.json"), "w"), indent=2)
for n in methods: print(f"{n:16s} MAE {res[n]['MAE']:.2f}  RMSE {res[n]['RMSE']:.2f}  per-day MAE {np.round(res[n]['MAE_by_day'],2)}")

# --- figure 1: MAE by forecast day ---
fig, ax = plt.subplots(figsize=(8, 4.5))
w, x = 0.26, np.arange(H)
cols = ["#1f6feb", "#8b949e", "#d29922"]
for i, (n, c) in enumerate(zip(methods, cols)):
    b = ax.bar(x + (i - 1) * w, res[n]["MAE_by_day"], w, label=n, color=c)
    ax.bar_label(b, fmt="%.2f", fontsize=8, padding=2)
ax.set_xticks(x, [f"Day +{h+1}" for h in range(H)]); ax.set_ylabel("MAE (°C)")
ax.set_title("Forecast error by horizon on the held-out test set"); ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False); fig.tight_layout()
fig.savefig(os.path.join(a.out, "baseline_comparison.png"), dpi=160)

# --- figure 2: day+1 forecast vs observed, whole test set ---
fig, ax = plt.subplots(figsize=(11, 4.2))
ax.plot(yte[:, 0], label="Observed", color="#24292f", lw=1.6)
ax.plot(pred[:, 0], label="CNN-LSTM forecast (day +1)", color="#1f6feb", lw=1.4, ls="--")
ax.set_xlabel("Test-set day"); ax.set_ylabel("Mean temperature (°C)")
ax.set_title(f"Day-ahead forecast vs observed ({len(yte)} test days)"); ax.legend(frameon=False)
ax.grid(alpha=0.25); ax.spines[["top", "right"]].set_visible(False); fig.tight_layout()
fig.savefig(os.path.join(a.out, "forecast_vs_actual.png"), dpi=160)
