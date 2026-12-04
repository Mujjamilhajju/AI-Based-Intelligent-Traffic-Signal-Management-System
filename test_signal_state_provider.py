"""
test_signal_state_provider.py
Automated Unit Tests for Physical Signal State Provider Subsystem.
"""

import unittest
from stage7_city_intelligence.signal_state_provider import (
    UnavailableSignalProvider,
    MunicipalApiSignalProvider,
    get_signal_state_provider
)


class TestSignalStateProvider(unittest.TestCase):
    """Test suite for pluggable municipal traffic signal state provider."""

    def test_unavailable_provider_default(self):
        """
        CRITICAL ACCURACY INVARIANT:
        When no authorized municipal traffic API or physical signal
        controller is connected, the provider MUST strictly report:
        'ACTUAL SIGNAL STATUS: UNAVAILABLE' with zero hallucination.
        """
        provider = UnavailableSignalProvider()
        state = provider.get_signal_state("INT_PUNE_UNIV")

        self.assertFalse(state["is_available"])
        self.assertEqual(state["status"], "UNAVAILABLE")
        self.assertIn("ACTUAL SIGNAL STATUS: UNAVAILABLE", state["message"])
        self.assertEqual(state["phases"], {})
        self.assertIsNone(state["current_green_approach"])

    def test_municipal_api_provider_mock(self):
        """Verifies municipal mock provider generates structured phase states."""
        provider = MunicipalApiSignalProvider(endpoint_url=None, mock_mode=True)
        state = provider.get_signal_state("INT_PUNE_UNIV")

        self.assertTrue(state["is_available"])
        self.assertEqual(state["status"], "AUTHORIZED_MUNICIPAL_FEED")
        self.assertIn("phases", state)
        self.assertGreater(len(state["phases"]), 0)

        # Check phase structure
        for app_id, phase_data in state["phases"].items():
            self.assertIn("state", phase_data)
            self.assertIn(phase_data["state"], {"RED", "YELLOW", "GREEN"})
            self.assertIn("countdown_s", phase_data)
            self.assertGreaterEqual(phase_data["countdown_s"], 0)

    def test_factory_function_defaults_to_unavailable(self):
        """Verifies factory returns UnavailableSignalProvider when config is empty."""
        provider = get_signal_state_provider({})
        self.assertIsInstance(provider, UnavailableSignalProvider)
        state = provider.get_signal_state("TEST_ID")
        self.assertFalse(state["is_available"])


if __name__ == "__main__":
    unittest.main()
