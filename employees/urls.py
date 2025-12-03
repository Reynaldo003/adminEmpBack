# employees/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import EmployeeViewSet, export_employees, login_view

router = DefaultRouter()
router.register("employees", EmployeeViewSet, basename="employee")

urlpatterns = [
    # IMPORTANTE: primero las rutas "especiales"
    path("employees/export/", export_employees, name="employees_export"),
    path("auth/login/", login_view, name="api_login"),

    # y al final todo lo que venga del router
    path("", include(router.urls)),
]
