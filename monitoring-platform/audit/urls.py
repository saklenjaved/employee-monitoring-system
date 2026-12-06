from django.urls import path

from . import views

urlpatterns = [
    path("", views.audit_log_list, name="audit_log_list"),
    path("export.csv", views.audit_log_export, name="audit_log_export"),
]
