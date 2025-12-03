# employees/admin.py
from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME  # 👈 FIX Django 5.2
from django.shortcuts import render
from django.utils import timezone

from .models import Employee, TerminatedEmployee


class TerminateReasonForm(forms.Form):
    _selected_action = forms.CharField(widget=forms.MultipleHiddenInput)
    reason = forms.CharField(
        label="Motivo de la baja",
        widget=forms.Textarea(attrs={"rows": 4, "style": "width:100%;"}),
    )


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    # 👇 SIN "id"; usamos employee_code como primera columna y enlace
    list_display = (
        "employee_code", "first_name", "last_name",
        "position", "status", "hired_at", "terminated_at",
    )
    list_display_links = ("employee_code", "first_name", "last_name")
    search_fields = ("employee_code", "first_name", "last_name", "curp", "rfc", "position")
    list_filter = ("status",)
    readonly_fields = ("employee_code", "status", "hired_at", "updated_at",
                       "terminated_at", "termination_reason")
    ordering = ("-id",)  # o ("employee_code",) si prefieres ordenar por el código)
    # ...

    def get_queryset(self, request):
        return super().get_queryset(request).filter(status="active")

    # quitar delete masivo por defecto
    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions

    # bloquear delete en admin
    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Dar de baja (pedirá motivo)")
    def dar_de_baja(self, request, queryset):
        if "apply" in request.POST:
            form = TerminateReasonForm(request.POST)
            if form.is_valid():
                reason = form.cleaned_data["reason"].strip()
                now = timezone.now()
                updated = 0
                for emp in queryset:
                    if emp.status != "terminated":
                        emp.status = "terminated"
                        emp.terminated_at = now
                        emp.termination_reason = reason
                        emp.save()
                        updated += 1
                messages.success(request, f"Se dieron de baja {updated} empleado(s).")
                return None  # vuelve a la lista
        else:
            form = TerminateReasonForm(
                initial={"_selected_action": request.POST.getlist(ACTION_CHECKBOX_NAME)}  # 👈 FIX
            )

        return render(
            request,
            "admin/dar_de_baja.html",
            {
                "title": "Dar de baja empleados",
                "employees": queryset,
                "form": form,
                "action": "dar_de_baja",
            },
        )

    actions = ["dar_de_baja"]


@admin.register(TerminatedEmployee)
class TerminatedEmployeeAdmin(admin.ModelAdmin):
    list_display = ("employee_code", "first_name", "last_name", "position", "status", "terminated_at")
    list_display_links = ("employee_code", "first_name", "last_name")
    search_fields = ("employee_code", "first_name", "last_name", "curp", "rfc", "position")
    list_filter = ("status",)

    # Solo lectura
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

    readonly_fields = ("employee_code", "first_name", "last_name", "phone", "curp", "rfc",
                       "age", "position", "photo", "status", "hired_at", "updated_at",
                       "terminated_at", "termination_reason")
    fields = readonly_fields