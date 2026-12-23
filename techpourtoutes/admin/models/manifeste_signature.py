from django.contrib import admin

from techpourtoutes.models import ManifesteSignature


@admin.register(ManifesteSignature)
class ManifesteSignatureAdmin(admin.ModelAdmin):
    fields = ("first_name", "last_name", "email", "structure_name", "created_at", "updated_at")
    readonly_fields = ("created_at", "updated_at")
    list_display = ("first_name", "last_name", "email", "structure_name", "created_at")
    list_display_links = list_display
    list_filter = (("created_at", admin.DateFieldListFilter),)
    search_fields = ("first_name", "last_name", "email", "structure_name")
    ordering = ("-created_at",)
