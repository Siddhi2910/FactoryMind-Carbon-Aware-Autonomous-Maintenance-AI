from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import IsolationForest


@dataclass
class HybridResult:
    anomaly_score: float
    health_class: str
    failure_risk: float
    urgency: str
    tta_hours: float
    features: dict


class HybridDetector:
    def __init__(self, *, window: int = 240, train_min: int = 120, seed: int = 7):
        self.window = window
        self.train_min = train_min
        self.seed = seed
        self._buf: deque[np.ndarray] = deque(maxlen=window)
        self._model: IsolationForest | None = None

    def update(self, x: np.ndarray) -> HybridResult:
        self._buf.append(x)
        arr = np.stack(self._buf, axis=0)
        filled = arr.copy()

        if np.isnan(filled[:, 3]).all():
            filled[:, 3] = 0.0
        else:
            pressure_median = float(np.nanmedian(filled[:, 3]))
            filled[:, 3] = np.where(np.isnan(filled[:, 3]), pressure_median, filled[:, 3])

        # Fit/update model after enough history
        if self._model is None and len(self._buf) >= self.train_min:
            self._model = IsolationForest(
                n_estimators=150,
                contamination=0.05,
                random_state=self.seed,
                max_samples="auto",
            )
            self._model.fit(filled)
        elif self._model is not None and len(self._buf) % 60 == 0:
            self._model.fit(filled)

        iso_score = 0.0
        if self._model is not None:
            s = float(self._model.score_samples(filled[-1:].reshape(1, -1))[0])
            iso_score = float(np.clip(-s, 0.0, 1.5))

        # rolling stats
        vib = arr[:, 0]
        temp = arr[:, 1]
        load = arr[:, 2]
        pressure = filled[:, 3]

        vib_z = _zscore(vib)
        temp_z = _zscore(temp)
        load_z = _zscore(load)
        pressure_z = _zscore(pressure)
        vib_slope = _slope(vib[-min(len(vib), 60) :])
        temp_slope = _slope(temp[-min(len(temp), 60) :])
        load_slope = _slope(load[-min(len(load), 60) :])

        pressure_dev = float(abs(pressure[-1] - np.nanmedian(pressure))) if not np.isnan(pressure[-1]) else 0.0

        # combine into anomaly score (0..1)
        score = 0.40 * _sigmoid(iso_score * 1.5)
        score += 0.22 * _sigmoid(abs(vib_z) / 2.5)
        score += 0.18 * _sigmoid(abs(temp_z) / 2.5)
        score += 0.10 * _sigmoid(abs(load_z) / 2.0)
        score += 0.05 * _sigmoid(abs(pressure_z) / 2.0)
        score += 0.05 * _sigmoid((abs(vib_slope) + abs(temp_slope) + abs(load_slope)) * 6)
        score = float(np.clip(score, 0.0, 1.0))

        # failure risk (0..1) with trend, load, and pressure deviations
        risk = (
            0.42 * score
            + 0.18 * _sigmoid(abs(vib_slope) * 10)
            + 0.15 * _sigmoid(abs(temp_slope) * 8)
            + 0.10 * float(np.clip(load[-1], 0.0, 1.0))
            + 0.08 * _sigmoid(pressure_dev / 80.0)
            + 0.07 * _sigmoid(abs(load_slope) * 8)
        )
        risk = float(np.clip(risk, 0.0, 1.0))

        health = "healthy"
        urgency = "low"
        if score > 0.80 or risk > 0.85:
            health, urgency = "critical", "critical"
        elif score > 0.65 or risk > 0.70:
            health, urgency = "warning", "high"
        elif score > 0.45 or risk > 0.55:
            health, urgency = "watch", "medium"

        # time-to-attention heuristic
        tta = 72.0
        if urgency == "medium":
            tta = 24.0
        elif urgency == "high":
            tta = 8.0
        elif urgency == "critical":
            tta = 2.0
        tta = float(max(0.5, tta * (1.1 - score)))

        return HybridResult(
            anomaly_score=score,
            health_class=health,
            failure_risk=risk,
            urgency=urgency,
            tta_hours=tta,
            features={
                "iso_score": iso_score,
                "vibration_z": float(vib_z),
                "temperature_z": float(temp_z),
                "load_z": float(load_z),
                "pressure_z": float(pressure_z),
                "vibration_slope": float(vib_slope),
                "temperature_slope": float(temp_slope),
                "load_slope": float(load_slope),
                "pressure_dev": float(pressure_dev),
            },
        )


def _zscore(x: np.ndarray) -> float:
    if len(x) < 10:
        return 0.0
    mu = float(np.nanmean(x))
    sd = float(np.nanstd(x) + 1e-6)
    return float((x[-1] - mu) / sd)


def _slope(x: np.ndarray) -> float:
    if len(x) < 8:
        return 0.0
    t = np.arange(len(x), dtype=float)
    y = x.astype(float)
    t = t - t.mean()
    y = y - np.nanmean(y)
    denom = float((t * t).sum() + 1e-6)
    return float((t * y).sum() / denom)


def _sigmoid(z: float) -> float:
    return float(1.0 / (1.0 + np.exp(-z)))

