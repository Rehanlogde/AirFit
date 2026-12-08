import csv
from datetime import date, timedelta
import math
import logging
import numpy as np
from django.conf import settings
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, precision_score, recall_score, confusion_matrix
from .data_generation import FEATURES, india_today

logger = logging.getLogger(__name__)

class DataError(ValueError):
    pass

def read_rows(name):
    try:
        with (settings.DATA_DIR / name).open(encoding='utf-8') as handle:
            rows = list(csv.DictReader(handle))
        if not rows:
            raise DataError(f'{name} is empty. Run python manage.py regenerate_data.')
        return rows
    except OSError as exc:
        raise DataError('Dataset unavailable. Run python manage.py regenerate_data.') from exc

def number(value):
    if value in ('', None):
        return np.nan
    result = float(value)
    if not math.isfinite(result):
        raise DataError('Dataset contains a non-finite numeric value.')
    return result

def load_origins():
    rows = sorted(read_rows('aqi_forecast.csv'), key=lambda r: r['observation_date'])
    dates = [date.fromisoformat(r['observation_date']) for r in rows]
    if len(set(dates)) != len(dates):
        raise DataError('Duplicate observation dates in dataset.')
    by_day = dict(zip(dates, rows))
    for day, row in zip(dates, rows):
        if date.fromisoformat(row['target_date']) != day + timedelta(days=1):
            raise DataError('Targets must be exactly one calendar day after observations.')
        for lag in range(1, 4):
            previous = by_day.get(day - timedelta(days=lag))
            if previous and row[f'aqi_lag{lag}'] and previous['aqi'] and number(row[f'aqi_lag{lag}']) != number(previous['aqi']):
                raise DataError('AQI lags do not match actual calendar dates.')
        following = by_day.get(day + timedelta(days=1))
        if following and row['next_day_aqi'] and following['aqi'] and number(row['next_day_aqi']) != number(following['aqi']):
            raise DataError('Next-day targets do not match observations.')
    return rows

def advisory(value, profile):
    rounded = int(np.clip(math.floor(value + .5), 0, 500))
    for row in read_rows('activity_advisory.csv'):
        if row['profile'] == profile and int(row['aqi_min']) <= rounded <= int(row['aqi_max']):
            return row
    raise DataError('Advisory table is missing a required AQI band or profile.')

def history_data(days):
    rows = load_origins()
    latest = date.fromisoformat(rows[-1]['observation_date'])
    selected = [r for r in rows if date.fromisoformat(r['observation_date']) > latest - timedelta(days=days) and r['aqi']]
    values = np.array([number(r['aqi']) for r in selected])
    if not len(values):
        raise DataError('No usable AQI observations in this period.')
    return dict(location=rows[-1]['location'], points=[dict(date=r['observation_date'], aqi=number(r['aqi'])) for r in selected], stats=dict(mean=round(float(values.mean()), 1), minimum=float(values.min()), maximum=float(values.max()), standard_deviation=round(float(values.std(ddof=0)), 1), high_days=int((values > 200).sum()), count=len(values)))

def forecast_data(profile='General'):
    rows = load_origins()
    usable = [r for r in rows if r['aqi']]
    if not usable:
        raise DataError('No usable latest AQI observation.')
    latest = usable[-1]
    training_rows = [r for r in usable if r['next_day_aqi'] and r['target_date'] <= latest['observation_date']]
    if len(training_rows) < 180:
        raise DataError('Insufficient data: at least 180 labeled observations are required.')
    labels = {r['observation_date']: r for r in read_rows('high_pollution.csv')}
    for row in training_rows:
        label = labels.get(row['observation_date'])
        expected = 'Yes' if number(row['next_day_aqi']) > 200 else 'No'
        if not label or label['high_pollution'] != expected or label['target_date'] != row['target_date'] or any(label[f] != row[f] for f in FEATURES):
            raise DataError('Classification dataset is not aligned with regression features and targets.')
    x = np.array([[number(r[f]) for f in FEATURES] for r in training_rows])
    y = np.array([number(r['next_day_aqi']) for r in training_rows])
    z = np.array([labels[r['observation_date']]['high_pollution'] == 'Yes' for r in training_rows], dtype=int)
    n = len(y)
    a, b = int(n * .6), int(n * .8)
    logger.info('Model data: %s labeled days; training=%s, calibration=%s, test=%s; latest input=%s', n, a, b-a, n-b, latest['observation_date'])
    if np.isnan(x[:a]).all(axis=0).any():
        raise DataError('A feature has no training observations; regenerate the dataset.')
    if len(np.unique(z[:a])) < 2:
        raise DataError('Classifier needs both low- and high-pollution days in the training period.')
    reg = make_pipeline(SimpleImputer(strategy='median'), StandardScaler(), Ridge(alpha=10))
    clf = make_pipeline(SimpleImputer(strategy='median'), StandardScaler(), LogisticRegression(max_iter=2000, random_state=42))
    reg.fit(x[:a], y[:a])
    clf.fit(x[:a], z[:a])
    logger.info('Models fitted: Ridge regression for next-day AQI; Logistic regression for AQI > 200')
    calibration = np.abs(y[a:b] - np.clip(reg.predict(x[a:b]), 0, 500))
    # Finite-sample split-conformal order statistic, nominal 90% marginal coverage.
    rank = min(len(calibration), math.ceil((len(calibration) + 1) * .90))
    radius = float(np.sort(calibration)[rank - 1])
    logger.info('Range calibrated: nominal 90%%, radius=%.1f AQI points', radius)
    predicted = np.clip(reg.predict(x[b:]), 0, 500)
    baseline = x[b:, 0]
    classified = clf.predict(x[b:])
    matrix = confusion_matrix(z[b:], classified, labels=[0, 1]).tolist()
    current = np.array([[number(latest[f]) for f in FEATURES]])
    estimate = float(np.clip(reg.predict(current)[0], 0, 500))
    low, high = max(0, estimate - radius), min(500, estimate + radius)
    guidance_aqi = int(np.clip(math.floor(high + .5), 0, 500))
    advice = advisory(guidance_aqi, profile)
    probability = float(clf.predict_proba(current)[0, 1])
    logger.info('Inference: ridge=%.1f AQI; logistic high-pollution probability=%.1f%%; guidance uses upper bound=%s', estimate, probability * 100, guidance_aqi)
    metrics = dict(mae=round(float(mean_absolute_error(y[b:], predicted)), 2), rmse=round(float(mean_squared_error(y[b:], predicted) ** .5), 2), baseline_mae=round(float(mean_absolute_error(y[b:], baseline)), 2), baseline_rmse=round(float(mean_squared_error(y[b:], baseline) ** .5), 2), coverage=round(float(np.mean((y[b:] >= np.maximum(0, predicted - radius)) & (y[b:] <= np.minimum(500, predicted + radius)))) * 100, 1), precision=round(float(precision_score(z[b:], classified, zero_division=0)) * 100, 1), recall=round(float(recall_score(z[b:], classified, zero_division=0)) * 100, 1), confusion_matrix=matrix, missed_high_days=matrix[1][0], train_count=a, calibration_count=b-a, test_count=n-b, train_dates=[training_rows[0]['target_date'], training_rows[a-1]['target_date']], calibration_dates=[training_rows[a]['target_date'], training_rows[b-1]['target_date']], test_dates=[training_rows[b]['target_date'], training_rows[-1]['target_date']])
    forecast_date = latest['target_date']
    return dict(forecast_date=forecast_date, stale=date.fromisoformat(forecast_date) < india_today(), last_observation=latest['observation_date'], aqi=round(estimate, 1), category=advisory(estimate, profile)['category'], range=[round(low, 1), round(high, 1)], probability=round(probability * 100, 1), high_pollution='Yes' if probability >= .5 else 'No', guidance_aqi=guidance_aqi, uncertain=advisory(low, profile)['category'] != advice['category'], advice=advice, metrics=metrics, comparison=[dict(date=r['target_date'], observed=float(actual), predicted=round(float(pred), 1), baseline=float(base)) for r, actual, pred, base in zip(training_rows[b:], y[b:], predicted, baseline)])
