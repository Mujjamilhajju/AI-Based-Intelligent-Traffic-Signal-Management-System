"""
stage11_digital_twin/digital_twin_replay.py
-------------------------------------------
Stage 11: Digital Twin Historical Timeline Replay Engine.

Records discrete temporal snapshots of the entire city road network graph
and provides high-fidelity timeline scrubbing and event replay.
"""

import time
from typing import Dict, List, Any, Optional

class DigitalTwinReplayService:
    """
    Manages historical timeline frames for scrubbable event playback and retrospective analysis.
    """

    def __init__(self, max_frames: int = 500, db=None):
        self.max_frames = max_frames
        self.db = db
        # In-memory chronological timeline: city_id -> list of snapshot dictionaries
        self._timeline_by_city: Dict[str, List[Dict[str, Any]]] = {}

    def capture_snapshot(
        self,
        city_id: str,
        network_state: Dict[str, Any],
        active_incidents: List[Dict[str, Any]],
        overall_health_score: float = 100.0,
        timestamp: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Record a snapshot frame of the city digital twin network.
        """
        ts = timestamp or time.time()
        snapshot = {
            "city_id": city_id,
            "timestamp": ts,
            "overall_health_score": round(overall_health_score, 1),
            "nodes_count": len(network_state.get("nodes", [])),
            "edges_count": len(network_state.get("edges", [])),
            "network_state": network_state,
            "active_incidents": active_incidents
        }

        frames = self._timeline_by_city.setdefault(city_id, [])
        frames.append(snapshot)
        if len(frames) > self.max_frames:
            frames.pop(0)

        # Persist to SQLite if DB available
        if self.db is not None and hasattr(self.db, "record_digital_twin_snapshot"):
            try:
                self.db.record_digital_twin_snapshot(snapshot)
            except Exception as ex:
                print(f"[!] Warning persisting twin snapshot: {ex}")

        return snapshot

    def get_timeline(
        self,
        city_id: str,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        limit: int = 60
    ) -> List[Dict[str, Any]]:
        """
        Retrieves chronological timeline frames for replay within a time window.
        """
        frames = self._timeline_by_city.get(city_id, [])
        if not frames and self.db is not None and hasattr(self.db, "get_digital_twin_snapshots"):
            try:
                frames = self.db.get_digital_twin_snapshots(city_id, limit=limit)
            except Exception:
                frames = []

        if start_time is not None:
            frames = [f for f in frames if f["timestamp"] >= start_time]
        if end_time is not None:
            frames = [f for f in frames if f["timestamp"] <= end_time]

        return frames[-limit:]

    def get_snapshot_at(self, city_id: str, target_time: float) -> Optional[Dict[str, Any]]:
        """
        Binary search / closest match for snapshot nearest to target timestamp.
        """
        frames = self._timeline_by_city.get(city_id, [])
        if not frames:
            return None

        closest = min(frames, key=lambda f: abs(f["timestamp"] - target_time))
        return closest
