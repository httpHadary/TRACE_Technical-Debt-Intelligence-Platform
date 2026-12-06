import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from router import CHRONOS_VARIANT, ROUTING_POLICY_ID, choose_method, forecast_one, forecast_origin


class RouterTests(unittest.TestCase):
    def request(self, repository='commonsio'):
        return {'repository_id': repository, 'past_values': [10.0, 11.0, 12.0]}

    def test_persistence_route_does_not_call_chronos(self):
        adapter = Mock()
        result = forecast_one(self.request('commonsio'), 3, adapter)
        self.assertEqual(result.method, 'persistence')
        self.assertEqual(result.prediction, 12.0)
        adapter.predict.assert_not_called()

    def test_java_websocket_short_horizons_select_chronos(self):
        self.assertEqual(choose_method('Java-WebSocket', 3), CHRONOS_VARIANT)
        self.assertEqual(choose_method('java_websocket', 4), CHRONOS_VARIANT)
        self.assertEqual(choose_method('Java-WebSocket', 12), 'persistence')

    def test_chronos_route_calls_only_selected_variant_and_uses_registered_order(self):
        adapter = Mock()
        adapter_result = [
            {'horizon_revision_steps': 3, 'prediction': 20.0, 'raw_prediction': 21.0, 'signed_delta': 8.0, 'status': 'SUCCESS'},
            {'horizon_revision_steps': 4, 'prediction': 30.0, 'raw_prediction': 31.0, 'signed_delta': 18.0, 'status': 'SUCCESS'},
            {'horizon_revision_steps': 12, 'prediction': 40.0, 'raw_prediction': 41.0, 'signed_delta': 28.0, 'status': 'SUCCESS'},
        ]
        adapter.predict.return_value = adapter_result
        fake_forecast = Mock(return_value=(adapter_result, {}))
        result = forecast_one(self.request('Java-WebSocket'), 4, adapter, fake_forecast)
        self.assertEqual(result.method, CHRONOS_VARIANT)
        self.assertEqual(result.prediction, 30.0)
        fake_forecast.assert_called_once_with(adapter, self.request('Java-WebSocket'), CHRONOS_VARIANT)

    def test_multiple_selected_horizons_share_one_chronos_call(self):
        adapter = object()
        outputs = [
            {'horizon_revision_steps': 3, 'prediction': 20.0, 'raw_prediction': 20.0, 'signed_delta': 8.0, 'status': 'SUCCESS'},
            {'horizon_revision_steps': 4, 'prediction': 30.0, 'raw_prediction': 30.0, 'signed_delta': 18.0, 'status': 'SUCCESS'},
            {'horizon_revision_steps': 12, 'prediction': 40.0, 'raw_prediction': 40.0, 'signed_delta': 28.0, 'status': 'SUCCESS'},
        ]
        fake_forecast = Mock(return_value=(outputs, {}))
        result = forecast_origin(self.request('Java-WebSocket'), (3, 4), adapter, fake_forecast)
        self.assertEqual(result[3].prediction, 20.0)
        self.assertEqual(result[4].prediction, 30.0)
        fake_forecast.assert_called_once()

    def test_chronos_failure_falls_back_without_comparison_call(self):
        adapter = Mock()
        fake_forecast = Mock(side_effect=RuntimeError('synthetic failure'))
        result = forecast_one(self.request('Java-WebSocket'), 3, object(), fake_forecast)
        self.assertEqual(result.method, 'persistence')
        self.assertEqual(result.status, 'ROUTER_PERSISTENCE_FALLBACK')
        self.assertIn('synthetic failure', result.fallback_reason)

    def test_policy_id_is_present(self):
        result = forecast_one(self.request(), 12)
        self.assertEqual(result.policy_id, ROUTING_POLICY_ID)


if __name__ == '__main__':
    unittest.main()
