"""Deterministic synthetic observations; no real monitoring measurements."""
import csv
import math
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np

CPCB = 'https://airquality.cpcb.gov.in/ccr_docs/About_AQI.pdf'
NCDC = 'https://ncdc.mohfw.gov.in/uploads/pdf/Enclosure%201.%20DO%20letter%20from%20Secretary%2C%20DoHFW%20to%20CS_AP%20Advisory_2025.pdf'
FEATURES = ['aqi', 'aqi_lag1', 'aqi_lag2', 'aqi_lag3', 'pm25', 'pm10', 'temperature', 'humidity', 'wind_speed', 'rainfall', 'season_sin', 'season_cos']
BANDS = [(0, 50, 'Good'), (51, 100, 'Satisfactory'), (101, 200, 'Moderately polluted'), (201, 300, 'Poor'), (301, 400, 'Very Poor'), (401, 500, 'Severe')]

def india_today():
    return datetime.now(ZoneInfo('Asia/Kolkata')).date()

def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def generate(directory, seed=42, location='Pune', end_date=None, days=1096):
    if days < 365:
        raise ValueError('Generate at least 365 days for chronological model evaluation.')
    end = end_date or india_today() - timedelta(days=1)
    rng = np.random.default_rng(seed)
    observations = {}
    previous = 150.0
    for offset in range(days + 3):
        day = end - timedelta(days=days + 2 - offset)
        phase = 2 * math.pi * day.timetuple().tm_yday / 365.25
        rain = max(0, rng.normal(8 if 6 <= day.month <= 9 else 0.5, 3))
        wind = max(0.2, rng.normal(2.7, 1))
        equilibrium = 170 + 115 * math.cos(phase) - 4 * rain - 6 * wind
        current = int(np.clip(0.72 * previous + 0.28 * equilibrium + rng.normal(0, 25), 12, 490))
        observations[day] = dict(aqi=current, pm25=round(max(2, current * .43 + rng.normal(0, 8)), 2), pm10=round(max(5, current * .8 + rng.normal(0, 14)), 2), temperature=round(26 - 5 * math.cos(phase) + rng.normal(0, 2), 2), humidity=round(np.clip(48 + rain * 3 + rng.normal(0, 8), 15, 99), 2), wind_speed=round(wind, 2), rainfall=round(rain, 2), season_sin=round(math.sin(phase), 6), season_cos=round(math.cos(phase), 6))
        previous = current
    forecast, classification = [], []
    for day in sorted(observations)[3:]:
        target = day + timedelta(days=1)
        row = dict(observation_date=day.isoformat(), target_date=target.isoformat(), location=location, data_kind='synthetic', seed=seed, **observations[day])
        for lag in range(1, 4):
            row[f'aqi_lag{lag}'] = observations[day - timedelta(days=lag)]['aqi']
        outcome = observations.get(target, {}).get('aqi', '')
        forecast.append(dict(row, next_day_aqi=outcome))
        classification.append(dict(row, high_pollution='' if outcome == '' else ('Yes' if outcome > 200 else 'No')))
    advice = []
    for low, high, category in BANDS:
        for profile in ['General', 'Sensitive']:
            restricted = low > (100 if profile == 'Sensitive' else 200)
            walk = 'Skip optional outdoor walks; choose an indoor alternative.' if restricted else ('Keep the walk short and gentle; stop if symptoms occur.' if low > 50 else 'A short, easy outdoor walk is reasonable.')
            workout = 'Move workouts indoors and avoid outdoor exertion.' if restricted else ('Reduce prolonged or strenuous outdoor exercise.' if low > 100 or (profile == 'Sensitive' and low > 50) else 'Usual outdoor activity is reasonable; monitor how you feel.')
            mask = 'For unavoidable trips, consider a well-fitted N95/N99 particulate respirator; it does not remove gases or make exertion safe.' if low > 200 or (profile == 'Sensitive' and low > 100) else 'No pollution-specific mask suggestion for this demo band.'
            advice.append(dict(aqi_min=low, aqi_max=high, category=category, profile=profile, optional_short_walk='No' if restricted else 'Yes', walking_guidance=walk, workout_guidance=workout, mask_guidance=mask, source_reference=CPCB + ' | ' + NCDC, policy_note='Synthetic project recommendation; conservative short-walk rule, not an official Yes/No prescription.', data_kind='synthetic_policy_table'))
    directory.mkdir(parents=True, exist_ok=True)
    write_csv(directory / 'aqi_forecast.csv', forecast)
    write_csv(directory / 'high_pollution.csv', classification)
    write_csv(directory / 'activity_advisory.csv', advice)
    return len(forecast)
