"""Local CSV audit trail for successful forecast requests."""
import csv
from collections import deque
from datetime import datetime
from threading import Lock
from zoneinfo import ZoneInfo
from django.conf import settings

FIELDS = ('logged_at_ist', 'observation_date', 'forecast_date', 'profile',
          'predicted_aqi', 'category', 'range_low', 'range_high',
          'high_pollution', 'high_pollution_probability_percent', 'stale')
_write_lock = Lock()

def log_path():
    return settings.DATA_DIR / 'prediction_log.csv'

def record_prediction(result, profile):
    entry = dict(logged_at_ist=datetime.now(ZoneInfo('Asia/Kolkata')).isoformat(timespec='seconds'),
                 observation_date=result['last_observation'], forecast_date=result['forecast_date'],
                 profile=profile, predicted_aqi=result['aqi'], category=result['category'],
                 range_low=result['range'][0], range_high=result['range'][1],
                 high_pollution=result['high_pollution'],
                 high_pollution_probability_percent=result['probability'], stale=result['stale'])
    path = log_path()
    with _write_lock:
        with path.open('a', newline='', encoding='utf-8') as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            if handle.tell() == 0:
                writer.writeheader()
            writer.writerow(entry)
    return entry

def recent_predictions(limit=10):
    path = log_path()
    if not path.exists():
        return []
    with _write_lock:
        with path.open(newline='', encoding='utf-8') as handle:
            return list(reversed(list(deque(csv.DictReader(handle), maxlen=limit))))
