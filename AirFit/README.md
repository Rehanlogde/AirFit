# AirFit

A complete local Django Probability & Statistics course project: synthetic Pune AQI history, next-day ridge regression, high-pollution logistic classification, and a CSV-driven activity advisory. Yellow-and-white responsive dashboard; no external scripts, fonts, API keys, or runtime services.

**Simulation only.** Every observation is generated, not measured in Pune. Pollutants are illustrative covariates; this generator does not implement CPCB pollutant-to-AQI calculations. The activity table is a project policy informed by official bands and health guidance, not an official personalized prescription.

## Run on Windows PowerShell

Install Python 3.14 (the tested interpreter was 3.14.4). Extract `AirFit_Django.zip`, open its `AirFit` folder in VS Code, then run:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py regenerate_data
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py runserver
```

Open http://127.0.0.1:8000/. Stop with Ctrl+C. Activation is unnecessary, so PowerShell execution-policy changes are unnecessary. No migrations are required: this app reads CSV files and uses no database models. Internet is needed to install dependencies, then the application runs offline. `tzdata` supplies Windows time-zone data. Local DEBUG settings and the public demo secret are intentionally unsuitable for deployment.

The bundled data ends on **2026-12-07**, forecasting **2026-12-08**. Run regeneration on the day of your presentation to end on yesterday in Asia/Kolkata. The app never silently changes the forecast date: if inputs are older, it marks the actual forecast as stale. The observation timestamp is a daily date, not a fabricated intraday sensor timestamp.

```powershell
# Reproduce the bundled data exactly:
.\.venv\Scripts\python.exe manage.py regenerate_data --seed 42 --location Pune --end-date 2026-12-07 --days 1096
```

The generator overwrites the three data CSVs. The same seed, end date, number of days and dependency versions produce the same files. A location label is metadata only; it does not calibrate the model to a real city. Avoid regenerating while a request is running.

## Directory tree

```text
AirFit/
  manage.py
  requirements.txt
  requirements-dev.txt
  README.md
  VERIFICATION.md
  browser_check.py
  airfit/
    settings.py
    urls.py
    wsgi.py
  dashboard/
    data_generation.py
    forecasting.py
    prediction_log.py
    views.py
    tests.py
    management/commands/regenerate_data.py
    templates/dashboard/index.html
    static/dashboard/style.css
    static/dashboard/app.js
  data/
    aqi_forecast.csv
    high_pollution.csv
    activity_advisory.csv
    prediction_log.csv (created on first successful forecast)
```

Package initializer files and `.gitignore` are also included.

## Dataset dictionary

`aqi_forecast.csv`: 1,096 forecast-origin rows, including 1,095 labeled rows and one latest row with a blank target. Three earlier warm-up observations supply the first row's lags.

| Column | Meaning |
| --- | --- |
| observation_date | ISO calendar date when all inputs are available; daily summary |
| target_date | observation_date + one actual calendar day |
| location, data_kind, seed | Configurable city label, synthetic provenance, generator seed |
| aqi | Integer AQI on the origin date (0â€“500 scale) |
| aqi_lag1, aqi_lag2, aqi_lag3 | AQI one, two, three calendar days before the origin |
| pm25, pm10 | Synthetic concentrations, micrograms/mÂ³ |
| temperature | Synthetic daily temperature, Â°C |
| humidity | Relative humidity, % |
| wind_speed | Synthetic wind speed, m/s |
| rainfall | Synthetic daily rainfall, mm |
| season_sin, season_cos | Sine/cosine of origin day-of-year with a 365.25-day period |
| next_day_aqi | Next calendar day's observed synthetic AQI; blank on latest inference row |

`high_pollution.csv`: same origin dates, metadata and input features. It replaces the numeric next-day outcome with `high_pollution`: `Yes` when next-day AQI > 200, otherwise `No`; latest inference label is blank. **Next-day AQI is never a classifier input.** AQI 200 is not high; 201 is high. The application checks alignment between these files before training.

`activity_advisory.csv`: 12 rows (six CPCB bands Ã— General/Sensitive).

| Columns | Meaning |
| --- | --- |
| aqi_min, aqi_max, category | Inclusive integer band endpoints and category name |
| profile | General or Sensitive |
| optional_short_walk | Project Yes/No recommendation |
| walking_guidance, workout_guidance, mask_guidance | Displayed text read directly from the table |
| source_reference | CPCB and NCDC source URLs |
| policy_note, data_kind | Explicit project-policy and synthetic-table metadata |

Generated AQI has seasonal variation, a monsoon reduction, autocorrelation, weather variation and random innovations. It includes both low and high pollution days. Missing input values are represented by empty fields, never by an invented zero.

## Model methodology and viva notes

1. Sort observations chronologically. Validate unique dates, next-calendar-day targets and lag/target agreement where neighboring observations exist. Inputs are limited to the origin date or earlier.
2. Use labeled rows with usable current AQI whose outcomes are available by the latest usable observation. Drop rows without current AQI or targets. Require at least 180 labeled origins. Missing individual covariates are median-imputed using training data only; entirely missing training features cause a clear error.
3. Split chronologically into 60% training, 20% calibration, 20% test (integer boundaries). No shuffle. The dashboard shows the dates and sizes. Each preceding split's final outcome is available at the next split's first forecast origin. No future covariates are used.
4. Fit separate `SimpleImputer â†’ StandardScaler â†’ Ridge(alpha=10)` and `SimpleImputer â†’ StandardScaler â†’ LogisticRegression` pipelines on training only. Settings are fixed rather than selected using test performance. A single-class training set produces an actionable error. Classification inputs are explicitly allowlisted.
5. On calibration only, calculate absolute regression errors. Use the ceil((n+1)Ã—0.90)-th ordered error as a symmetric range radius. Clip regression predictions and interval endpoints to [0,500]. Do not refit on calibration or test.
6. Evaluate ridge and persistence (tomorrow equals origin AQI) on identical test rows. MAE is average absolute error; RMSE emphasizes big errors. Report empirical interval coverage, classifier precision/recall, confusion matrix (actual rows, predicted columns; No then Yes), and false negatives as missed high days. Undefined precision/recall is reported as zero via `zero_division=0`.
7. Forecast one day beyond the latest usable input. Logistic probability â‰¥0.5 means Yes. The probability is a model estimate, not independently calibrated or a personal health risk probability. It can disagree with the regression category.

The range follows split-conformal calibration, but serial correlation and seasonal distribution shifts violate the usual exchangeability assumption. **90% is nominal, not guaranteed coverage**, particularly for one future day. Report actual test coverage, not just the target. On bundled data, seasonal class imbalance is substantial, so inspect the confusion matrix rather than accuracy alone.

Historical standard deviation is the population standard deviation (`ddof=0`) for available daily observations in the selected calendar window, ending at the newest stored observation. Missing dates are not forward-filled. High-day counts use observed AQI >200.

## Advisory policy and sources

CPCB bands: Good 0â€“50, Satisfactory 51â€“100, Moderately polluted 101â€“200, Poor 201â€“300, Very Poor 301â€“400, Severe 401â€“500. Continuous regression output is rounded half-up to an integer for band lookup.

- [CPCB: About the National Air Quality Index](https://airquality.cpcb.gov.in/ccr_docs/About_AQI.pdf)
- [NCDC: air pollution health advisory, 2025](https://ncdc.mohfw.gov.in/uploads/pdf/Enclosure%201.%20DO%20letter%20from%20Secretary%2C%20DoHFW%20to%20CS_AP%20Advisory_2025.pdf)
- [NCDC: air pollution and health handbook](https://ncdc.mohfw.gov.in/wp-content/uploads/2025/11/Handbook-for-ASHA_Air-Pollution-and-its-impact-on-Health_2024.pdf)

The health guidance supports reducing exposure/exertion as air quality worsens and fitted particulate respirators for unavoidable polluted-air exposure. This project translates that into a conservative **optional short walk** policy: General Yes through 200; Sensitive Yes through 100. These thresholds and binary walk labels are project choices, not verbatim official prescriptions. The application uses the **rounded upper interval bound** for every activity lookup, displays that value, and flags any band crossed by the interval. The category beside the main forecast uses the regression point estimate. Essential-trip mask advice does not imply that outdoor exercise becomes safe or that particulate masks filter gases.

## Demo and API

1. Start the server; history loads independently while â€œFetching AQI predictionâ€¦â€ and a spinner appear.
2. In Historical AQI, select 14/30/90 days. Hover, tap or Tab to a chart point for date/AQI; inspect the five summary statistics.
3. Inspect prediction date, observation date, estimated range and separate high-pollution classifier.
4. Switch General/Sensitive and explain why conservative upper-bound guidance may differ from the point category.
5. Open Model evidence to discuss the held-out accuracy, comparison chart and confusion matrix; five high days were missed in the bundled example.
6. For a manual error demo, stop the server and temporarily rename `data/aqi_forecast.csv`, restart and reload: history and forecast show errors. Restore the filename and press Retry (and Retry history). Do not leave the data renamed.

`GET /api/history/?days=14|30|90`; `GET /api/forecast/?profile=General|Sensitive`; `GET /api/prediction-log/` returns the newest 10 saved predictions. Unsupported parameters return 400; unavailable/malformed data returns JSON with status 503. Each browser request has a 20-second timeout and a retry control. Older overlapping responses cannot overwrite a newer selection. No inference result is shown before successful API completion.

Each successful forecast API request appends one row to `data/prediction_log.csv`. The dashboard's **Recent prediction log** disclosure shows the newest entries. It records the India local timestamp, observation and forecast dates, population profile, predicted AQI and category, estimated range, classifier result and probability, and stale-data flag. Opening the page, switching profiles, or retrying a successful request creates a new row, even when the numerical prediction is unchanged. Failed requests are not logged. This is a record of model outputs; it does not insert predicted values into the training datasets or treat them as observed AQI. Regenerating the synthetic datasets leaves the log intact. To start a fresh demo log, stop the server and delete only `data/prediction_log.csv`; it will be recreated on the next successful forecast.

### Request and model workflow

1. Opening `/` renders the HTML template. Its local JavaScript starts two independent requests: `/api/history/?days=30` and `/api/forecast/?profile=General`. The history chart can appear while the forecast spinner is still visible.
2. The history endpoint reads the synthetic forecast CSV and returns the selected daily points plus mean, minimum, maximum, population standard deviation, and count of observed AQI above 200. Period buttons issue a fresh history request.
3. The forecast endpoint reads the two aligned model CSVs. It verifies calendar-day lags, next-day targets, classification labels, and usable latest inputs. It creates an input feature matrix from values available on or before each forecast origin date. The target AQI and high-pollution label belong to the next day and are **not** input features.
4. Labeled records are split by date: 60% training, 20% calibration, 20% untouched test. Median imputation and scaling are fitted using training data only. Ridge regression learns to predict the numeric next-day AQI. Logistic regression learns the binary target `next_day_aqi > 200` (Yes/No). Each forecast request fits these lightweight models in memory; no saved model weights are loaded.
5. Absolute ridge errors on calibration data set the nominal 90% prediction-range radius. The test period measures ridge/baseline MAE and RMSE, range coverage, classifier precision/recall, and the confusion matrix. Test observations are never used to fit or select the models.
6. Both trained models receive the latest observation row. Ridge returns the next-day AQI estimate; logistic returns the probability of high pollution. A probability of at least 50% becomes classifier **Yes**. The regression estimate is separately mapped to a CPCB AQI category. The upper end of the estimated range selects General/Sensitive walking, workout, and mask text from `activity_advisory.csv`; that text is a deterministic project policy, not another trained model.
7. A successful request appends one prediction row to `data/prediction_log.csv`, prints the key steps in the Django server terminal, then sends JSON to the browser. JavaScript removes the spinner and fills the forecast, advice, metrics, and recent log. An error returns JSON and a Retry button without writing a prediction row.

To see live logs, start Django **in the VS Code PowerShell terminal** using `.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8004` when your working directory is `AirFit`. Open http://127.0.0.1:8004/ and keep that terminal open. Use port 8004 if an older background demo already occupies 8000. Refresh the browser page to trigger `Forecast requested`, `Models fitted`, `Inference`, and `Forecast saved` messages in that terminal. The CSV prediction log is separate and persistent.

## Optional browser verification

Chrome must be installed. In a second terminal while runserver is running:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe browser_check.py
```

This verifies loading, history independence, period changes, focus tooltips, both profiles, charts, injected server failure, actual timeout, recovery and mobile overflow. It writes desktop/mobile screenshots locally; screenshots are excluded from the delivery ZIP. Application tests run without browser dependencies.

## Limitations

Synthetic data only; no validated real-world forecasts, current measurements or individual health assessment. Features are simplified and assume complete daily summaries at the origin. Seasonal holdouts differ in class prevalence. The model is fitted per forecast request for transparent classroom behavior, not production throughput. Static local demo settings do not provide production hosting, authentication or a deployed service. Refresh generated data before each later demonstration.




