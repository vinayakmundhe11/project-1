from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('upload/', views.upload_file, name='upload'),
    path('api/stats/', views.api_stats, name='api_stats'),
    path('api/table/', views.api_table, name='api_table'),
    path('api/chart/', views.api_chart, name='api_chart'),
    path('api/compare/', views.api_compare, name='api_compare'),
    path('api/column-values/', views.api_column_values, name='api_column_values'),
]
