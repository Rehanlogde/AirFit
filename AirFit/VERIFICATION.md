# Verification record

Verified on Windows, 8 December 2026, using Python 3.14.4 and the exact runtime versions in requirements.txt.

- Generated 1,096 forecast origins through 2026-12-07 and 12 advisory rows; all three CSVs included.
- `python manage.py check`: no issues.
- `python manage.py test`: 10 tests passed. Coverage includes calendar alignment/lags, blank inference target, deterministic generation, 200/201 boundary, profile lookups, chronological splits, success/error responses, missing files, insufficient records, missing training features, single-class labels, stale date and history ranges.
- Headless installed Chrome with Playwright: dashboard renders, history switches between 14/30/90 points, focus reveals values, profile changes work, forecast success clears spinner, injected 503 displays Retry, retry recovers, a held request leaves history usable and shows spinner, the real 20-second timeout displays an error and retry recovers. No JavaScript exceptions.
- Desktop 1440px and mobile 390px layouts checked; no page-level horizontal overflow. Screenshots visually inspected. Charts adapt their coordinate width to their container.
- Archive checked for one AirFit/ root, required source/data/documentation/tests, CSV row counts, CRC integrity, and absence of environments, caches, secrets and temporary screenshots.

Bundled held-out result (219 test days): ridge MAE 19.12, RMSE 24.30; persistence MAE 20.05, RMSE 26.12; empirical interval coverage 91.8%; precision 50.0%, recall 72.2%; confusion matrix [[188, 13], [5, 13]], five missed high days. These are synthetic-data statistics, not evidence of real forecasting accuracy.

Browser error/timeout tests intercept requests in the test browser; there is no artificial failure endpoint or delay in the application. The intentional unexpected-error API unit test logs a traceback while confirming that private details do not appear in its JSON response.

UI refresh: compact visible metrics, expandable model comparison, high-AQI graph threshold, pointer scrubbing, updated responsive styling. Verified on port 8001 before switching the refreshed app to port 8000.


Prediction logging: successful forecast responses append timestamped rows to data/prediction_log.csv; /api/prediction-log/ returns the newest 10. Verified a successful write, read, profile row, and no row for an invalid profile. Browser error/retry flow passed after the change.


Console trace: verified a live request prints forecast requested, chronological split sizes, ridge/logistic fit, calibration radius, inference, saved CSV result, and history request. Django checks and 10 tests passed after console logging was added.

