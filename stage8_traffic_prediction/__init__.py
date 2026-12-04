"""
stage8_traffic_prediction Package
---------------------------------
AI-Powered Multi-Horizon Traffic Prediction & Evaluation Subsystem.
"""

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
from .traffic_prediction_engine import TrafficPredictionEngine, get_traffic_prediction_engine

__version__ = "8.0.0"
__author__ = "Mujjamil Hajju"

__all__ = [
    "TrafficFeaturePipeline",
    "TrafficModelRegistry",
    "HybridTrafficEnsemble",
    "HistoricalPersistenceBaseline",
    "VectorizedGradientBoostingRegressor",
    "VectorizedLSTMSequenceRegressor",
    "compute_regression_metrics",
    "TrafficForecastService",
    "PredictionEvaluator",
    "TrafficPredictionEngine",
    "get_traffic_prediction_engine"
]
