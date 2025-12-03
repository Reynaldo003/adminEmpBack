from rest_framework import serializers
from .models import Employee


class EmployeeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Employee
        fields = "__all__"
        read_only_fields = [
            "employee_code",       # se genera solo en el back
            "status",
            "hired_at",
            "updated_at",
            "terminated_at",
            "termination_reason",
        ]


class TerminationSerializer(serializers.Serializer):
    reason = serializers.CharField()