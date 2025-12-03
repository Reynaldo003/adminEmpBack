from django.db import migrations
import uuid

def gen():
    return "EMP-" + uuid.uuid4().hex[:9].upper()

def populate_codes(apps, schema_editor):
    Employee = apps.get_model("employees", "Employee")
    seen = set(
        Employee.objects.exclude(employee_code__isnull=True)
                        .exclude(employee_code__exact="")
                        .values_list("employee_code", flat=True)
    )
    to_update = []
    for e in Employee.objects.all():
        if not e.employee_code:
            code = gen()
            # (colisiones son muy improbables, pero evitamos por si acaso)
            while code in seen:
                code = gen()
            e.employee_code = code
            seen.add(code)
            to_update.append(e)
    if to_update:
        Employee.objects.bulk_update(to_update, ["employee_code"])

class Migration(migrations.Migration):
    dependencies = [
        ("employees", "0002_add_employee_code_nullable"),  # ajusta al nombre real de tu 0002
    ]
    operations = [
        migrations.RunPython(populate_codes, migrations.RunPython.noop),
    ]
