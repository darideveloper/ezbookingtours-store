from django.contrib import admin
from rhea_peeyush_airport_transfers import models
from ezbookingtours_store.admin import ModelAdminUnfoldBase


@admin.register(models.Sale)
class SaleAdmin(ModelAdminUnfoldBase):
    list_display = (
        "name",
        "last_name",
        "is_paid",
        "price",
        "sale_datetime",
        "transport_type",
        "hotel",
        "passengers",
        "arriving_date",
        "arriving_time",
        "arriving_airline",
        "arriving_flight",
        "departing_date",
        "departing_time",
        "departing_airline",
        "departing_flight",
        "vip_code",
        "phone",
        "email",
    )
    ordering = ("-sale_datetime", "name", "last_name")
    list_filter = ("sale_datetime", "is_paid", "vip_code", "transport_type")
    search_fields = (
        "name",
        "last_name",
        "vip_code",
        "stripe_data",
        "phone",
        "email",
        "arriving_flight",
        "departing_flight",
    )
    list_max_show_all = 50


@admin.register(models.VipCode)
class VipCodeAdmin(ModelAdminUnfoldBase):
    list_display = ("value", "enabled")
    ordering = ("value",)
    list_filter = ("enabled",)
    list_max_show_all = 50


@admin.register(models.Hotel)
class HotelAdmin(ModelAdminUnfoldBase):
    list_display = ("name", "extra_price")
    ordering = ("name", "extra_price")


@admin.register(models.Transport)
class TransportAdmin(ModelAdminUnfoldBase):
    list_display = ("key", "name", "price", "by_default")
    ordering = ("key", "name", "price", "by_default")


@admin.register(models.FreeDays)
class FreeDaysAdmin(ModelAdminUnfoldBase):
    list_display = ("date", "category")
    ordering = ("date", "category")

    def has_module_permission(self, request):
        # Hidden from the sidebar and the app index; the changelist stays
        # reachable by its URL.
        return False


@admin.register(models.FreeDaysCategory)
class FreeDaysCategoryAdmin(ModelAdminUnfoldBase):
    list_display = ("name",)
    ordering = ("name",)

    def has_module_permission(self, request):
        # Hidden from the sidebar and the app index; the changelist stays
        # reachable by its URL.
        return False
