import sys
import unittest
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[2] / 'app' / 'benchmarks'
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
        self.assertEqual(result.fallback_reason, 'CHRONOS_INFERENCE_FAILED')
        self.assertEqual(result.selected_method, CHRONOS_VARIANT)

    def test_adapter_reported_fallback_identifies_actual_model(self):
        outputs = [
            {'horizon_revision_steps': step, 'status': 'PERSISTENCE_FALLBACK'}
            for step in (3, 4, 12)
        ]
        fake_forecast = Mock(return_value=(outputs, {'native_crossing': True}))
        result = forecast_origin(self.request('Java-WebSocket'), (3, 4, 12), object(), fake_forecast)
        for step in (3, 4):
            prediction = result[step]
            self.assertEqual(prediction.selected_method, CHRONOS_VARIANT)
            self.assertEqual(prediction.method, 'persistence')
            self.assertEqual(prediction.prediction, 12.0)
            self.assertEqual(prediction.status, 'ROUTER_PERSISTENCE_FALLBACK')
            self.assertEqual(prediction.fallback_reason, 'CHRONOS_QUANTILE_CROSSING')
            self.assertIsNone(prediction.interval_lower)
        self.assertEqual(result[12].status, 'BASELINE')

    def test_missing_adapter_uses_explicit_fallback_without_inference(self):
        forecast = Mock()
        result = forecast_one(self.request('Java-WebSocket'), 3, chronos_forecast_fn=forecast)
        self.assertEqual(result.method, 'persistence')
        self.assertEqual(result.selected_method, CHRONOS_VARIANT)
        self.assertEqual(result.fallback_reason, 'CHRONOS_ADAPTER_UNAVAILABLE')
        forecast.assert_not_called()

    def test_malformed_chronos_metadata_falls_back(self):
        valid = dict(horizon_revision_steps=3, prediction=20., raw_prediction=20., signed_delta=8., status='SUCCESS')
        for outputs in ([dict(valid, status='UNKNOWN')], [dict(valid, q10=21., q90=22.)], [valid, valid]):
            result = forecast_one(self.request('Java-WebSocket'), 3, object(),
                                  Mock(return_value=(outputs, {})))
            self.assertEqual(result.fallback_reason, 'CHRONOS_INVALID_OUTPUT')
            self.assertEqual(result.method, 'persistence')

    def test_policy_id_is_present(self):
        result = forecast_one(self.request(), 12)
        self.assertEqual(result.policy_id, ROUTING_POLICY_ID)

    def test_invalid_origin_never_reaches_baseline_or_neural_execution(self):
        for value in (float('nan'), float('inf'), -float('inf'), -1, None, True, 'bad', 10**1000):
            for repository in ('commonsio', 'Java-WebSocket'):
                with self.subTest(value=repr(value), repository=repository):
                    request = self.request(repository)
                    request['past_values'][-1] = value
                    forecast = Mock()
                    with self.assertRaises(ValueError):
                        forecast_one(request, 3, object(), forecast)
                    forecast.assert_not_called()

    def test_invalid_selected_neural_numeric_fields_use_typed_fallback(self):
        for field in ('prediction', 'raw_prediction', 'signed_delta'):
            for value in (float('nan'), float('inf'), -float('inf'), None, True, 'bad', [], 10**1000):
                with self.subTest(field=field, value=repr(value)):
                    outputs = [dict(horizon_revision_steps=h, prediction=20., raw_prediction=20.,
                                    signed_delta=8., status='SUCCESS') for h in (3, 4, 12)]
                    outputs[1][field] = value
                    forecast = Mock(return_value=(outputs, {}))
                    result = forecast_origin(self.request('Java-WebSocket'), (3, 4, 12), object(), forecast)
                    for h in (3, 4):
                        self.assertEqual(result[h].status, 'ROUTER_PERSISTENCE_FALLBACK')
                        self.assertEqual(result[h].prediction, 12.)
                        self.assertIsNotNone(result[h].fallback_reason)
                    self.assertEqual(result[12].status, 'BASELINE')
                    forecast.assert_called_once()

    def test_negative_prediction_and_missing_field_use_fallback(self):
        for change in ('negative', 'missing'):
            with self.subTest(change=change):
                output = dict(horizon_revision_steps=3, prediction=20., raw_prediction=20.,
                              signed_delta=8., status='SUCCESS')
                if change == 'negative':
                    output['prediction'] = -1
                else:
                    del output['signed_delta']
                result = forecast_one(self.request('Java-WebSocket'), 3, object(),
                                      Mock(return_value=([output], {})))
                self.assertEqual(result.status, 'ROUTER_PERSISTENCE_FALLBACK')

    def test_signed_neural_values_and_unselected_outputs_remain_valid(self):
        outputs = [dict(horizon_revision_steps=3, prediction=0., raw_prediction=-2.,
                        signed_delta=-14., status='SUCCESS'),
                   dict(horizon_revision_steps=12, prediction=float('nan'))]
        result = forecast_one(self.request('Java-WebSocket'), 3, object(), Mock(return_value=(outputs, {})))
        self.assertEqual(result.status, 'SUCCESS')
        self.assertEqual(result.raw_prediction, -2.)
        self.assertEqual(result.signed_delta, -14.)
        request = self.request()
        request['past_values'][-1] = 0
        self.assertEqual(forecast_one(request, 3).prediction, 0.)


if __name__ == '__main__':
    unittest.main()
