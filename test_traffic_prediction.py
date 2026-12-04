"""
test_traffic_prediction.py
--------------------------
Comprehensive Automated Test Suite for Stage 8: AI-Powered Traffic Prediction Engine.
"""

import unittest
import numpy as np
import time

from stage8_traffic_prediction.traffic_feature_engineering import TrafficFeaturePipeline
from stage8_traffic_prediction.traffic_model_registry import TrafficModelRegistry
from stage8_traffic_prediction.traffic_model_trainer import (
    HistoricalPersistenceBaseline,
    VectorizedGradientBoostingRegressor,
    VectorizedLSTMSequenceRegressor,
    HybridTrafficEnsemble,
    compute_regression_metrics
)
from stage8_traffic_prediction.traffic_forecast_service import TrafficForecastService
from stage8_traffic_prediction.prediction_evaluator import PredictionEvaluator
from stage8_traffic_prediction.traffic_prediction_engine import get_traffic_prediction_engine


class TestTrafficPredictionEngine(unittest.TestCase):

    def setUp(self):
        self.feature_pipeline = TrafficFeaturePipeline()
        self.engine = get_traffic_prediction_engine()

    def test_temporal_feature_extraction(self):
        # Monday 09:00 AM (Rush hour, non-weekend)
        # Using a deterministic timestamp: 2026-11-02 09:00:00 UTC (1762074000)
        t = 1762074000.0
        feat = self.feature_pipeline.extract_temporal_features(t)

        self.assertIn("hour_sin", feat)
        self.assertIn("hour_cos", feat)
        self.assertIn("day_sin", feat)
        self.assertIn("day_cos", feat)
        self.assertTrue(-1.0 <= feat["hour_sin"] <= 1.0)
        self.assertTrue(-1.0 <= feat["hour_cos"] <= 1.0)
        self.assertIn(feat["is_weekend"], [0.0, 1.0])
        self.assertIn(feat["is_rush_hour"], [0.0, 1.0])

    def test_chronological_split_no_leakage(self):
        # Generate monotonic dummy data
        X = np.arange(100).reshape((50, 2))
        y = np.arange(50)

        X_tr, y_tr, X_val, y_val, X_te, y_te = self.feature_pipeline.chronological_train_test_split(
            X, y, train_ratio=0.6, val_ratio=0.2
        )

        self.assertEqual(len(X_tr), 30)
        self.assertEqual(len(X_val), 10)
        self.assertEqual(len(X_te), 10)

        # Verify chronological ordering: max(train) < min(val) < min(test)
        self.assertLess(np.max(y_tr), np.min(y_val))
        self.assertLess(np.max(y_val), np.min(y_te))

    def test_regression_metrics(self):
        y_true = np.array([50.0, 40.0, 30.0, 20.0])
        y_pred = np.array([48.0, 42.0, 29.0, 22.0])

        m = compute_regression_metrics(y_true, y_pred)
        self.assertGreaterEqual(m["mae"], 0.0)
        self.assertGreaterEqual(m["rmse"], 0.0)
        self.assertGreaterEqual(m["mape"], 0.0)
        self.assertGreater(m["r2"], 0.8)

    def test_candidate_models_fit_and_predict(self):
        # Synthesize realistic training samples
        np.random.seed(42)
        X = np.random.randn(20, 15)
        X[:, 7] = 40.0 + np.random.randn(20) * 5.0
        X[:, 8] = 42.0 + np.random.randn(20) * 5.0
        X[:, 9] = 45.0 + np.random.randn(20) * 5.0
        y = X[:, 7] * 0.8 + 8.0

        # 1. Baseline
        base = HistoricalPersistenceBaseline()
        base.fit(X, y)
        p_base = base.predict(X, horizon_minutes=30)
        self.assertEqual(len(p_base), 20)

        # 2. GBDT
        gbdt = VectorizedGradientBoostingRegressor(n_estimators=10)
        gbdt.fit(X, y)
        p_gbdt = gbdt.predict(X)
        self.assertEqual(len(p_gbdt), 20)
        self.assertTrue(np.all(np.isfinite(p_gbdt)))

        # 3. LSTM
        lstm = VectorizedLSTMSequenceRegressor(hidden_dim=8, epochs=5)
        lstm.fit(X, y)
        p_lstm = lstm.predict(X)
        self.assertEqual(len(p_lstm), 20)
        self.assertTrue(np.all(np.isfinite(p_lstm)))

        # 4. Ensemble
        ens = HybridTrafficEnsemble(horizon_minutes=30)
        ens.fit(X[:14], y[:14], X[14:], y[14:])
        p_ens = ens.predict(X)
        self.assertEqual(len(p_ens), 20)
        weight_sum = sum(ens.weights.values())
        self.assertAlmostEqual(weight_sum, 1.0, places=1)

    def test_multi_horizon_forecasting_pune(self):
        forecast = self.engine.predict_city_traffic("pune", horizon_minutes=30)
        self.assertTrue(forecast["success"])
        self.assertEqual(forecast["city_id"], "pune")
        self.assertEqual(forecast["forecast_horizon_minutes"], 30)

        # Verify predicted output fields
        self.assertIn("predicted_speed_kmh", forecast)
        self.assertIn("predicted_volume_vph", forecast)
        self.assertIn("predicted_arrival_rate_lambda", forecast)
        self.assertIn("predicted_queue_length_veh", forecast)
        self.assertIn("predicted_waiting_time_sec", forecast)
        self.assertIn("congestion_probability", forecast)
        self.assertIn("confidence", forecast)

        self.assertGreater(forecast["predicted_speed_kmh"], 0.0)
        self.assertGreater(forecast["predicted_volume_vph"], 0.0)
        self.assertTrue(0.0 <= forecast["congestion_probability"] <= 1.0)
        self.assertTrue(0.0 <= forecast["confidence"] <= 1.0)

    def test_all_target_cities_coverage(self):
        target_cities = ["pune", "mumbai", "bengaluru", "delhi"]
        for c in target_cities:
            all_h = self.engine.predict_all_horizons(c)
            self.assertTrue(all_h["success"], f"Forecast failed for city {c}")
            self.assertEqual(len(all_h["horizons"]), 4)
            h_mins = [item["forecast_horizon_minutes"] for item in all_h["horizons"]]
            self.assertEqual(h_mins, [15, 30, 60, 120])

    def test_prediction_evaluation_metrics(self):
        eval_res = self.engine.evaluate_predictions("pune")
        self.assertTrue(eval_res["success"])
        self.assertIn("overall_mae", eval_res)
        self.assertIn("overall_rmse", eval_res)
        self.assertIn("overall_r2", eval_res)
        self.assertIn("horizon_breakdown", eval_res)
        self.assertIn(15, eval_res["horizon_breakdown"])
        self.assertIn(120, eval_res["horizon_breakdown"])

    def test_cps_signal_timing_adjustment(self):
        timing = self.engine.get_signal_timing_adjustment("pune", horizon_minutes=15)
        self.assertTrue(timing["success"])
        rec_green = timing["recommended_green_seconds"]
        # Must enforce strict CPS bounds: 5.0s <= G <= 25.0s
        self.assertGreaterEqual(rec_green, 5.0)
        self.assertLessEqual(rec_green, 25.0)


if __name__ == "__main__":
    unittest.main()
