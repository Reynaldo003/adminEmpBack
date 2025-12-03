import uuid
from django.db import models
from django.db.models.signals import pre_save
from django.dispatch import receiver

def generate_employee_code():
    # 9 chars alfanuméricos (muy baja prob. de colisión)
    return "EMP-" + uuid.uuid4().hex[:9].upper()

class Employee(models.Model):
    STATUS_CHOICES = [("active","Vigente"), ("terminated","Dado de baja")]

    # ✅ Versión FINAL del campo
    employee_code = models.CharField(
        max_length=16,
        unique=True,
        editable=False,
        default=generate_employee_code,  # se evalúa al crear
        db_index=True,
    )

    first_name = models.CharField(max_length=80)
    last_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20, blank=True)
    curp = models.CharField(max_length=18, unique=True)
    rfc = models.CharField(max_length=13, unique=True)
    age = models.PositiveIntegerField()
    position = models.CharField(max_length=120)
    photo = models.ImageField(upload_to="employees/photos/", blank=True, null=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="active")
    hired_at = models.DateField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    terminated_at = models.DateTimeField(blank=True, null=True)
    termination_reason = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.employee_code} · {self.first_name} {self.last_name}"

# 🔒 Red de seguridad: si llega vacío, lo ponemos antes de guardar
@receiver(pre_save, sender=Employee)
def ensure_employee_code(sender, instance, **kwargs):
    if not instance.employee_code:
        instance.employee_code = generate_employee_code()

class TerminationRecord(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="terminations")
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

# 👇 Proxy para mostrar “Empleados dados de baja” como sección aparte en el admin
class TerminatedEmployee(Employee):
    class Meta:
        proxy = True
        verbose_name = "Empleado dado de baja"
        verbose_name_plural = "Empleados dados de baja"
