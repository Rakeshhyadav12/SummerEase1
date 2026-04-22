from django.urls import path
from . import views

urlpatterns = [
    path('upload-pdf/', views.upload_pdf, name='upload-pdf'),
    path('process-youtube/', views.process_youtube, name='process-youtube'),
    path('status/<str:task_id>/', views.get_task_status, name='get-task-status'),
]
