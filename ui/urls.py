from django.urls import path

from . import views

app_name = 'ui'

urlpatterns = [
    path('', views.HomeLoginView.as_view(), name='home'),
    path('logout/', views.logout_view, name='logout'),
    path('exams/', views.exam_list, name='exams'),
    path('exams/download/', views.download_exams, name='download'),
    path('exams/<uuid:pk>.json', views.download_exam, name='download_one'),
    path('devices/', views.device_list, name='devices'),
    path('health/', views.health, name='health'),
]
