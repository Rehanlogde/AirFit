from django.urls import path
from dashboard import views

urlpatterns = [path('', views.index, name='dashboard'), path('api/history/', views.history), path('api/forecast/', views.forecast), path('api/prediction-log/', views.prediction_log)]
