from django.contrib import admin

from .models import SchoolSubscription, SubscriptionCheckout


@admin.register(SchoolSubscription)
class SchoolSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("school", "plan", "status", "amount", "starts_at", "expires_at")
    list_filter = ("plan", "status")
    search_fields = ("school__name", "school__code", "cashfree_subscription_id")


@admin.register(SubscriptionCheckout)
class SubscriptionCheckoutAdmin(admin.ModelAdmin):
    list_display = ("school", "plan", "status", "amount", "created_at")
    list_filter = ("plan", "status")
    search_fields = ("school__name", "school__code", "cashfree_subscription_id")
