import csv
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.test import SimpleTestCase, override_settings
from .data_generation import generate, write_csv
from .forecasting import advisory, forecast_data, read_rows, DataError, load_origins

class AirFitTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.temp = TemporaryDirectory()
        cls.directory = Path(cls.temp.name)
        generate(cls.directory, end_date=date(2026, 12, 6))
        cls.setting = override_settings(DATA_DIR=cls.directory)
        cls.setting.enable()

    @classmethod
    def tearDownClass(cls):
        cls.setting.disable()
        cls.temp.cleanup()
        super().tearDownClass()

    def test_calendar_alignment_and_inference(self):
        rows = load_origins()
        self.assertEqual(rows[-1]['next_day_aqi'], '')
        self.assertEqual(rows[-1]['target_date'], '2026-12-07')
        by_day = {r['observation_date']: r for r in rows}
        for r in rows[3:-1]:
            day = date.fromisoformat(r['observation_date'])
            self.assertEqual(r['target_date'], (day + timedelta(days=1)).isoformat())
            self.assertEqual(r['next_day_aqi'], by_day[r['target_date']]['aqi'])
            for lag in range(1, 4):
                self.assertEqual(r[f'aqi_lag{lag}'], by_day[(day-timedelta(days=lag)).isoformat()]['aqi'])

    def test_boundary_and_lookup(self):
        for profile in ['General', 'Sensitive']:
            self.assertEqual(advisory(200, profile)['category'], 'Moderately polluted')
            self.assertEqual(advisory(201, profile)['category'], 'Poor')
            self.assertEqual(advisory(201, profile)['optional_short_walk'], 'No')
        self.assertEqual(advisory(100, 'Sensitive')['optional_short_walk'], 'Yes')
        self.assertEqual(advisory(101, 'Sensitive')['optional_short_walk'], 'No')
        self.assertEqual(advisory(200, 'General')['optional_short_walk'], 'Yes')
        forecasts = read_rows('aqi_forecast.csv')
        labels = read_rows('high_pollution.csv')
        for r, label in zip(forecasts[:-1], labels[:-1]):
            self.assertEqual(label['high_pollution'], 'Yes' if float(r['next_day_aqi']) > 200 else 'No')

    def test_success_api_and_split(self):
        response = self.client.get('/api/forecast/')
        self.assertEqual(response.status_code, 200)
        d = response.json()
        self.assertEqual(d['forecast_date'], '2026-12-07')
        m = d['metrics']
        self.assertLess(m['train_dates'][1], m['calibration_dates'][0])
        self.assertLess(m['calibration_dates'][1], m['test_dates'][0])
        self.assertEqual(sum(map(sum, m['confusion_matrix'])), m['test_count'])
        self.assertGreaterEqual(d['guidance_aqi'], d['aqi'] - .5)
        self.assertIn('logged_at_ist', d)
        latest = self.client.get('/api/prediction-log/').json()['predictions'][0]
        self.assertEqual(latest['forecast_date'], d['forecast_date'])
        self.assertEqual(latest['predicted_aqi'], str(d['aqi']))
        self.assertEqual(latest['profile'], 'General')

    def test_prediction_log_records_each_success_only(self):
        before = len(self.client.get('/api/prediction-log/').json()['predictions'])
        response = self.client.get('/api/forecast/?profile=Sensitive')
        self.assertEqual(response.status_code, 200)
        latest = self.client.get('/api/prediction-log/').json()['predictions']
        self.assertEqual(len(latest), before + 1)
        self.assertEqual(latest[0]['profile'], 'Sensitive')
        self.assertTrue((self.directory / 'prediction_log.csv').exists())
        self.assertEqual(self.client.get('/api/forecast/?profile=Bad').status_code, 400)
        self.assertEqual(len(self.client.get('/api/prediction-log/').json()['predictions']), before + 1)

    def test_dashboard_and_history_periods(self):
        self.assertContains(self.client.get('/'), 'Historical AQI')
        for days in [14, 30, 90]:
            self.assertEqual(len(self.client.get(f'/api/history/?days={days}').json()['points']), days)
        self.assertEqual(self.client.get('/api/history/?days=3').status_code, 400)
        self.assertEqual(self.client.get('/api/forecast/?profile=Unknown').status_code, 400)

    def test_error_api_and_missing_data(self):
        with override_settings(DATA_DIR=self.directory / 'absent'):
            response = self.client.get('/api/forecast/')
            self.assertEqual(response.status_code, 503)
            self.assertIn('regenerate_data', response.json()['error'])
        with patch('dashboard.views.forecast_data', side_effect=RuntimeError('private detail')):
            response = self.client.get('/api/forecast/')
            self.assertEqual(response.status_code, 503)
            self.assertNotIn('private detail', response.json()['error'])

    def test_stale_date(self):
        with patch('dashboard.forecasting.india_today', return_value=date(2026, 12, 9)):
            result = forecast_data()
            self.assertTrue(result['stale'])
            self.assertEqual(result['forecast_date'], '2026-12-07')

    def test_insufficient_data(self):
        with patch('dashboard.forecasting.load_origins', return_value=load_origins()[-50:]):
            with self.assertRaisesRegex(DataError, 'Insufficient'):
                forecast_data()

    def test_single_class_and_missing_feature(self):
        original = read_rows
        rows = load_origins()
        low_rows = [dict(r, next_day_aqi='100' if r['next_day_aqi'] else '') for r in rows]
        labels = [dict(r, high_pollution='No' if r['next_day_aqi'] else '') for r in low_rows]
        with patch('dashboard.forecasting.load_origins', return_value=low_rows), patch('dashboard.forecasting.read_rows', side_effect=lambda name: labels if name=='high_pollution.csv' else original(name)):
            with self.assertRaisesRegex(DataError, 'both low- and high'):
                forecast_data()
        missing_rows = [dict(r, temperature='') for r in rows]
        missing_labels = [dict(r, temperature='') for r in read_rows('high_pollution.csv')]
        with patch('dashboard.forecasting.load_origins', return_value=missing_rows), patch('dashboard.forecasting.read_rows', side_effect=lambda name: missing_labels if name=='high_pollution.csv' else original(name)):
            with self.assertRaisesRegex(DataError, 'no training observations'):
                forecast_data()

    def test_deterministic_generation(self):
        with TemporaryDirectory() as path:
            generate(Path(path), end_date=date(2026,12,6))
            self.assertEqual((Path(path)/'aqi_forecast.csv').read_bytes(), (self.directory/'aqi_forecast.csv').read_bytes())
