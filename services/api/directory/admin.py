from django.contrib import admin

from .models import Listing


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "area_name", "status")
    list_filter = ("status", "kind")
    search_fields = ("name", "area_name")
