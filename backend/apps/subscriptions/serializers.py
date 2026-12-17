from rest_framework import serializers

from .plans import PLAN_CATALOG, public_catalog


class PlanSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    amount = serializers.CharField()
    term = serializers.CharField()
    modules = serializers.ListField(child=serializers.CharField())


class CheckoutSerializer(serializers.Serializer):
    plan = serializers.ChoiceField(choices=tuple(PLAN_CATALOG))


class PublicCheckoutSerializer(CheckoutSerializer):
    school_name = serializers.CharField(max_length=200)
    school_code = serializers.RegexField(r"^[A-Za-z0-9-]{3,20}$", max_length=20)
    admin_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=15)
    password = serializers.CharField(min_length=10, write_only=True)


def catalog_data():
    return PlanSerializer(public_catalog(), many=True).data
