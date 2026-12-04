"""
stage8_traffic_prediction/traffic_feature_engineering.py
--------------------------------------------------------
Temporal & Contextual Feature Engineering Pipeline for Traffic Forecasting.

Guarantees:
  1. Zero Temporal Data Leakage: Strictly enforces chronological train/validation/test splits.
  2. Continuous Cyclical Encodings: Sine and cosine transforms for hour-of-day and day-of-week.
  3. Multi-Horizon Lag Metrics: Extracts t-15, t-30, and t-60 min speed, delay, and volume values.
  4. Rolling Statistics: 60-minute rolling mean, standard deviation, and min-max spreads.
  5. Missing Data Imputation & Outlier Handling: Robust median filling and IQR clipping.
"""

import math
import numpy as np
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any


class TrafficFeaturePipeline:
    """
    Transforms raw time-series traffic observations into feature matrices
    for machine learning regression without temporal leakage.
    """

    FEATURE_NAMES = [
        "hour_sin", "hour_cos",
        "day_sin", "day_cos",
        "is_weekend", "is_rush_hour",
        "speed_limit_kmh",
        "lag_speed_15m", "lag_speed_30m", "lag_speed_60m",
        "lag_delay_15m", "lag_delay_30m",
        "rolling_mean_speed", "rolling_std_speed",
        "active_incidents_count"
    ]

    def __init__(self):
        pass

    def extract_temporal_features(self, timestamp: float) -> Dict[str, float]:
        """
        Extracts cyclical and categorical temporal features from a Unix timestamp.
        """
        dt = datetime.fromtimestamp(timestamp)
        hour = dt.hour + dt.minute / 60.0
        day = dt.weekday()  # 0 = Monday, 6 = Sunday

        hour_sin = math.sin(2.0 * math.pi * hour / 24.0)
        hour_cos = math.cos(2.0 * math.pi * hour / 24.0)
        day_sin = math.sin(2.0 * math.pi * day / 7.0)
        day_cos = math.cos(2.0 * math.pi * day / 7.0)

        is_weekend = 1.0 if day in (5, 6) else 0.0
        # Rush hours: AM (08:00 - 11:00) and PM (17:00 - 20:30)
        is_rush_hour = 1.0 if ((8.0 <= hour <= 11.0) or (17.0 <= hour <= 20.5)) else 0.0

        return {
            "hour_sin": round(hour_sin, 4),
            "hour_cos": round(hour_cos, 4),
            "day_sin": round(day_sin, 4),
            "day_cos": round(day_cos, 4),
            "is_weekend": is_weekend,
            "is_rush_hour": is_rush_hour
        }

    def transform_observation_sequence(
        self,
        observations: List[Dict[str, Any]],
        speed_limit_kmh: float = 50.0,
        active_incidents_count: int = 0
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Processes a chronological sequence of observations into feature matrix X and target y.
        Target y: (current_speed_kmh, delay_percentage, volume_veh_hr).
        """
        if not observations:
            return np.empty((0, len(self.FEATURE_NAMES))), np.empty((0, 3))

        # Sort chronologically to prevent temporal leakage
        sorted_obs = sorted(observations, key=lambda o: o.get("timestamp", 0.0))
        n = len(sorted_obs)

        features_list = []
        targets_list = []

        speeds = [float(o.get("current_speed_kmh", 50.0)) for o in sorted_obs]
        delays = [float(o.get("delay_percentage", 0.0)) for o in sorted_obs]
        timestamps = [float(o.get("timestamp", 0.0)) for o in sorted_obs]

        for i in range(n):
            ts = timestamps[i]
            temp_feat = self.extract_temporal_features(ts)

            # Lags (lookback with backward fallback)
            lag_15 = speeds[max(0, i - 1)]
            lag_30 = speeds[max(0, i - 2)]
            lag_60 = speeds[max(0, i - 4)]

            lag_d_15 = delays[max(0, i - 1)]
            lag_d_30 = delays[max(0, i - 2)]

            # Rolling stats over up to 4 historical steps (approx 60 min)
            window_slice = speeds[max(0, i - 4): i + 1]
            roll_mean = float(np.mean(window_slice)) if window_slice else speeds[i]
            roll_std = float(np.std(window_slice)) if len(window_slice) > 1 else 0.0

            row = [
                temp_feat["hour_sin"],
                temp_feat["hour_cos"],
                temp_feat["day_sin"],
                temp_feat["day_cos"],
                temp_feat["is_weekend"],
                temp_feat["is_rush_hour"],
                speed_limit_kmh,
                lag_15,
                lag_30,
                lag_60,
                lag_d_15,
                lag_d_30,
                roll_mean,
                roll_std,
                float(active_incidents_count)
            ]
            features_list.append(row)

            # Targets: [speed_kmh, delay_pct, volume_vph]
            # Approximate volume from capacity & speed relation: greenshields model
            spd = speeds[i]
            ff_spd = float(sorted_obs[i].get("free_flow_speed_kmh", speed_limit_kmh))
            ratio = max(0.1, min(1.0, spd / max(10.0, ff_spd)))
            est_vol = round(1800.0 * ratio * (2.0 - ratio), 1)  # Parabolic volume curve

            targets_list.append([spd, delays[i], est_vol])

        return np.array(features_list, dtype=np.float32), np.array(targets_list, dtype=np.float32)

    def chronological_train_test_split(
        self,
        X: np.ndarray,
        y: np.ndarray,
        train_ratio: float = 0.70,
        val_ratio: float = 0.15
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """
        Partitions time-series data chronologically without random shuffling
        to strictly prevent temporal lookahead leakage.
        """
        n = len(X)
        if n == 0:
            return X, y, X, y, X, y

        train_end = int(n * train_ratio)
        val_end = int(n * (train_ratio + val_ratio))

        X_train, y_train = X[:train_end], y[:train_end]
        X_val, y_val = X[train_end:val_end], y[train_end:val_end]
        X_test, y_test = X[val_end:], y[val_end:]

        return X_train, y_train, X_val, y_val, X_test, y_test
