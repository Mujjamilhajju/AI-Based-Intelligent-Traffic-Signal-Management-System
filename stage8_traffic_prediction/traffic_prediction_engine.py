"""
stage8_traffic_prediction/traffic_prediction_engine.py
------------------------------------------------------
Central Facade for Stage 8: AI-Powered Traffic Prediction Engine.

Integrates:
  - Feature Engineering
  - Model Training & Registry
  - Multi-Horizon Forecast Service (15m, 30m, 60m, 120m)
  - Ground-Truth Accuracy Evaluator
  - Cyber-Physical Controller Signal Time Integration
"""

import logging
from typing import Dict, List, Optional, Any

from .traffic_feature_engineering import TrafficFeaturePipeline
from .traffic_model_registry import TrafficModelRegistry
from .traffic_model_trainer import (
    HybridTrafficEnsemble,
    HistoricalPersistenceBaseline,
    VectorizedGradientBoostingRegressor,
    VectorizedLSTMSequenceRegressor,
    compute_regression_metrics
)
from .traffic_forecast_service import TrafficForecastService
from .prediction_evaluator import PredictionEvaluator
from stage7_city_intelligence.traffic_database import TrafficDatabase, get_traffic_database
from stage7_city_intelligence.city_registry import CityRegistry, get_city_registry

logger = logging.getLogger("TrafficPredictionEngine")


class TrafficPredictionEngine:
    """
    Unified entry point for AI traffic prediction, model tracking, and evaluation.
    """

    def __init__(
        self,
        database: Optional[TrafficDatabase] = None,
        registry: Optional[CityRegistry] = None
    ):
        self.database = database or get_traffic_database()
        self.city_registry = registry or get_city_registry()
        self.forecast_service = TrafficForecastService(database=self.database, registry=self.city_registry)
        self.evaluator = PredictionEvaluator(database=self.database)
        self.model_registry = self.forecast_service.model_registry

    def predict_city_traffic(self, city_id: str, horizon_minutes: int = 30) -> Dict[str, Any]:
        """Generates a prediction for a specific city and horizon."""
        return self.forecast_service.generate_city_forecast(city_id, horizon_minutes=horizon_minutes)

    def predict_all_horizons(self, city_id: str) -> Dict[str, Any]:
        """Generates multi-horizon forecasts (15, 30, 60, 120 min) for a city."""
        return self.forecast_service.generate_all_horizons_forecast(city_id)

    def evaluate_predictions(self, city_id: str) -> Dict[str, Any]:
        """Returns accuracy metrics and actual-vs-predicted comparisons for a city."""
        return self.evaluator.evaluate_city_predictions(city_id)

    def list_models(self) -> List[Dict[str, Any]]:
        """Lists registered machine learning models and active status."""
        return self.model_registry.list_models()

    def get_signal_timing_adjustment(self, city_id: str, horizon_minutes: int = 15) -> Dict[str, Any]:
        """
        Translates predicted arrival rate and congestion probability into recommended
        adaptive green timing adjustments while strictly respecting CPS safety envelopes
        (5.0s <= G <= 25.0s, yellow 3.0s).
        """
        pred = self.predict_city_traffic(city_id, horizon_minutes=horizon_minutes)
        if not pred.get("success"):
            return {"success": False, "error": pred.get("error")}

        cong_prob = pred["congestion_probability"]
        arrival_lambda = pred["predicted_arrival_rate_lambda"]

        # Base nominal green time
        nominal_green = 15.0
        # Dynamic adjustment: if high congestion probability, allocate more green time
        delta_green = (cong_prob - 0.5) * 12.0
        recommended_green = max(5.0, min(25.0, round(nominal_green + delta_green, 1)))

        return {
            "success": True,
            "city_id": city_id,
            "horizon_minutes": horizon_minutes,
            "congestion_probability": cong_prob,
            "predicted_arrival_rate_lambda": arrival_lambda,
            "nominal_green_seconds": nominal_green,
            "recommended_green_seconds": recommended_green,
            "safety_envelope": "Enforced: Min 5.0s, Max 25.0s, Yellow 3.0s, All-Red 1.0s"
        }


# Global singleton instance
_prediction_engine_instance: Optional[TrafficPredictionEngine] = None


def get_traffic_prediction_engine() -> TrafficPredictionEngine:
    """Returns or initializes the global TrafficPredictionEngine singleton."""
    global _prediction_engine_instance
    if _prediction_engine_instance is None:
        _prediction_engine_instance = TrafficPredictionEngine()
    return _prediction_engine_instance
