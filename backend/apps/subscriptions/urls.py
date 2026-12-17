from django.urls import path

from .views import PublicSubscriptionCheckoutView, SubscriptionCatalogView, SubscriptionCheckoutView, SubscriptionMeView, SubscriptionReturnView, SubscriptionWebhookView, SubscriptionUsageView

urlpatterns = [
    path("subscriptions/catalog/", SubscriptionCatalogView.as_view(), name="subscription-catalog"),
    path("subscriptions/me/", SubscriptionMeView.as_view(), name="subscription-me"),
    path("subscriptions/usage/", SubscriptionUsageView.as_view(), name="subscription-usage"),
    path("subscriptions/checkout/", SubscriptionCheckoutView.as_view(), name="subscription-checkout"),
    path("subscriptions/public-checkout/", PublicSubscriptionCheckoutView.as_view(), name="subscription-public-checkout"),
    path("subscriptions/return/", SubscriptionReturnView.as_view(), name="subscription-return"),
    path("subscriptions/cashfree-webhook/", SubscriptionWebhookView.as_view(), name="subscription-cashfree-webhook"),
]
