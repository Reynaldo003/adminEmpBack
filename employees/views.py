# employees/views.py
from datetime import datetime

import openpyxl
from openpyxl.utils import get_column_letter

from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone

from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate

from .models import Employee
from .serializers import EmployeeSerializer, TerminationSerializer


# =============== Filtros comunes (lista + export) ===============

def _apply_common_filters(qs, params):
    """
    Aplica los mismos filtros que usa el frontend:

    - status:          active / terminated
    - search:          texto libre
    - position:        puesto
    - hired_from/to:   fechas (formato YYYY-MM-DD)

    Acepta tanto hired_from/hired_to como hiredFrom/hiredTo
    por compatibilidad.
    """
    status_param = params.get("status")
    search = (params.get("search") or "").strip()
    position = (params.get("position") or "").strip()

    hired_from = (
        params.get("hired_from")
        or params.get("hiredFrom")
    )
    hired_to = (
        params.get("hired_to")
        or params.get("hiredTo")
    )

    if status_param in ("active", "terminated"):
        qs = qs.filter(status=status_param)

    if search:
        qs = qs.filter(
            Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(curp__icontains=search)
            | Q(rfc__icontains=search)
            | Q(position__icontains=search)
            | Q(employee_code__icontains=search)
        )

    if position:
        qs = qs.filter(position__icontains=position)

    if hired_from:
        qs = qs.filter(hired_at__date__gte=hired_from)

    if hired_to:
        qs = qs.filter(hired_at__date__lte=hired_to)

    return qs


# ======================= VIEWSET PRINCIPAL =======================

class EmployeeViewSet(viewsets.ModelViewSet):
    """
    CRUD principal de empleados + filtros y baja.
    """
    queryset = Employee.objects.all().order_by("-hired_at")
    serializer_class = EmployeeSerializer
    permission_classes = [IsAuthenticated]

    # --------- Filtros reutilizables para la lista ---------
    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params

        qs = _apply_common_filters(qs, params)

        ordering = params.get("ordering")
        if ordering:
            qs = qs.order_by(ordering)

        return qs

    # --------- Dar de baja ---------
    @action(detail=True, methods=["post"])
    def terminate(self, request, pk=None):
        """
        POST /api/employees/{id}/terminate/
        body: {"reason": "..."}
        """
        employee = self.get_object()
        serializer = TerminationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        employee.status = "terminated"
        employee.termination_reason = serializer.validated_data["reason"]
        employee.terminated_at = timezone.now()
        employee.save(
            update_fields=[
                "status",
                "termination_reason",
                "terminated_at",
                "updated_at",
            ]
        )

        return Response(EmployeeSerializer(employee).data, status=status.HTTP_200_OK)


# ======================= EXPORTAR A EXCEL =======================
# ======================= EXPORTAR A EXCEL =======================

@api_view(["GET"])
@permission_classes([AllowAny])   # autenticación manual
def export_employees(request):
    """
    GET /api/employees/export/?status=...&search=...&hired_from=...&...

    - Usa los mismos filtros que la lista (_apply_common_filters)
    - No tiene paginación
    - El frontend manda el token en la query: ?token=<TOKEN>
      (ver exportEmployees() en src/lib/api.js)

    También acepta un usuario autenticado por sesión (DRF browsable API).
    """

    # -------- Autenticación --------
    user = None

    # 1) Si viene autenticado por sesión / header, úsalo
    if request.user and request.user.is_authenticated:
        user = request.user
    else:
        # 2) Si no, intentamos con token en la query (?token=...)
        token_key = request.query_params.get("token")
        if not token_key:
            return Response(
                {"detail": "Token requerido."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        try:
            token = Token.objects.get(key=token_key)
            user = token.user
        except Token.DoesNotExist:
            return Response(
                {"detail": "Token inválido."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

    if not user or not user.is_active:
        return Response(
            {"detail": "Usuario no autorizado."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    # -------- Query con filtros --------
    qs = Employee.objects.all()
    qs = _apply_common_filters(qs, request.query_params)

    ordering = request.query_params.get("ordering")
    if ordering:
        qs = qs.order_by(ordering)
    else:
        qs = qs.order_by("-hired_at")

    # -------- Generar Excel --------
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Empleados"

    headers = [
        "Código",
        "Nombre",
        "Apellidos",
        "Puesto",
        "Teléfono",
        "CURP",
        "RFC",
        "Edad",
        "Estado",
        "Fecha contratación",
        "Fecha baja",
        "Motivo baja",
    ]
    ws.append(headers)

    for emp in qs:
        # Fecha contratación (acepta date o datetime)
        if emp.hired_at:
            if isinstance(emp.hired_at, datetime):
                hired_dt = emp.hired_at.date()
            else:
                hired_dt = emp.hired_at
            hired_str = hired_dt.isoformat()
        else:
            hired_str = ""

        # Fecha de baja
        if emp.terminated_at:
            tz = timezone.get_current_timezone()
            terminated_dt = emp.terminated_at.astimezone(tz)
            terminated_str = terminated_dt.strftime("%Y-%m-%d %H:%M")
        else:
            terminated_str = ""

        ws.append(
            [
                emp.employee_code or "",
                emp.first_name or "",
                emp.last_name or "",
                emp.position or "",
                emp.phone or "",
                emp.curp or "",
                emp.rfc or "",
                emp.age if emp.age is not None else "",
                "Vigente" if emp.status == "active" else "Dado de baja",
                hired_str,
                terminated_str,
                emp.termination_reason or "",
            ]
        )

    # Ajustar ancho de columnas
    for col in range(1, len(headers) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 20

    # ---------- Nombre dinámico del archivo ----------
    now_str = timezone.now().strftime("%Y%m%d_%H%M")
    status_param = request.query_params.get("status")

    if status_param == "active":
        prefix = "empleados_vigentes_msvo"
    elif status_param == "terminated":
        prefix = "empleados_baja_msvo"
    else:
        prefix = "empleados_todos_msvo"

    filename = f"{prefix}_{now_str}.xlsx"

    response = HttpResponse(
        content_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml."
            "sheet"
        )
    )
    response["Content-Disposition"] = f'attachment; filename=\"{filename}\"'
    wb.save(response)
    return response

# ======================= LOGIN (TOKEN) =======================

@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    """
    POST /api/auth/login/
    body: {"username": "...", "password": "..."}
    Devuelve: {"token": "...", "username": "..."}
    """
    username = request.data.get("username")
    password = request.data.get("password")

    if not username or not password:
        return Response(
            {"detail": "Usuario y contraseña son requeridos."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = authenticate(username=username, password=password)
    if not user:
        return Response(
            {"detail": "Credenciales inválidas."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    token, _ = Token.objects.get_or_create(user=user)
    return Response({"token": token.key, "username": user.username})
