from django.contrib import admin

from apps.agenda.models import CapacidadSemanal, DiaNoLaborable


@admin.register(CapacidadSemanal)
class CapacidadSemanalAdmin(admin.ModelAdmin):
    list_display = ["__str__", "updated_at"]


@admin.register(DiaNoLaborable)
class DiaNoLaborableAdmin(admin.ModelAdmin):
    list_display = ["fecha", "motivo"]
