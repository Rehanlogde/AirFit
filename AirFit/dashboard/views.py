import logging
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from .forecasting import DataError, history_data, forecast_data
from .prediction_log import record_prediction, recent_predictions

logger = logging.getLogger(__name__)

@require_GET
def index(request):
    return render(request, 'dashboard/index.html')

def api_error(exc):
    if isinstance(exc, (DataError, ValueError, KeyError)):
        logger.warning('Request failed: %s', exc)
        return JsonResponse({'error': str(exc) if isinstance(exc, DataError) else 'Dataset is malformed. Run python manage.py regenerate_data.'}, status=503)
    logger.exception('Forecast processing failed')
    return JsonResponse({'error': 'Prediction unavailable. Please retry; if it persists, check the server console.'}, status=503)

@require_GET
def history(request):
    if request.GET.get('days', '30') not in ('14', '30', '90'):
        return JsonResponse({'error': 'Choose 14, 30, or 90 days.'}, status=400)
    try:
        result = history_data(int(request.GET.get('days', '30')))
        logger.info('History requested: days=%s, returned=%s, mean_aqi=%s', request.GET.get('days', '30'), result['stats']['count'], result['stats']['mean'])
        return JsonResponse(result)
    except Exception as exc:
        return api_error(exc)

@require_GET
def forecast(request):
    profile = request.GET.get('profile', 'General')
    if profile not in ('General', 'Sensitive'):
        return JsonResponse({'error': 'Choose General or Sensitive.'}, status=400)
    try:
        logger.info('Forecast requested: profile=%s', profile)
        result = forecast_data(profile)
        result['logged_at_ist'] = record_prediction(result, profile)['logged_at_ist']
        logger.info('Forecast saved: date=%s, input_date=%s, AQI=%.1f, category=%s, range=%s-%s, high_pollution=%s, probability=%.1f%%, profile=%s, recorded=%s', result['forecast_date'], result['last_observation'], result['aqi'], result['category'], *result['range'], result['high_pollution'], result['probability'], profile, result['logged_at_ist'])
        return JsonResponse(result)
    except Exception as exc:
        return api_error(exc)

@require_GET
def prediction_log(request):
    try:
        return JsonResponse({'predictions': recent_predictions()})
    except OSError as exc:
        return api_error(exc)
