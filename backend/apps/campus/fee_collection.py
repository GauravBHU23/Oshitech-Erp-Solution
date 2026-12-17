from decimal import Decimal
from heapq import merge

from rest_framework import serializers

from apps.core.csv_export import csv_download

from .models import FeeAdjustment


class CollectionDates(serializers.Serializer):
    start = serializers.DateField()
    end = serializers.DateField()

    def validate(self, attrs):
        if attrs["start"] > attrs["end"]:
            raise serializers.ValidationError("The start date must be on or before the end date.")
        return attrs


def export_collection(payments, start, end):
    receipts = payments.filter(paid_on__range=(start, end)).order_by("paid_on", "receipt_no")
    adjustments = FeeAdjustment.objects.filter(
        payment_id__in=payments.order_by().values("pk"), effective_date__range=(start, end),
    ).select_related("payment__school", "payment__invoice__student__user").order_by("effective_date", "pk")

    def receipt_rows():
        for payment in receipts.iterator(chunk_size=500):
            yield payment.paid_on, payment, "Payment", payment.amount, payment.reference

    def adjustment_rows():
        for adjustment in adjustments.iterator(chunk_size=500):
            yield adjustment.effective_date, adjustment.payment, adjustment.get_kind_display(), -adjustment.amount, adjustment.reference

    def rows():
        for day, payment, entry, amount, reference in merge(receipt_rows(), adjustment_rows(), key=lambda row: row[0]):
            invoice = payment.invoice
            yield (day.isoformat(), payment.school.name, invoice.invoice_no, payment.receipt_no,
                   invoice.student.admission_no, invoice.student.user.get_full_name(),
                   entry, payment.get_mode_display(), amount.quantize(Decimal("0.01")), reference)

    return csv_download(
        f"fee-collection-{start}-{end}.csv",
        ("Date", "School", "Invoice", "Receipt", "Admission no.", "Student", "Entry", "Mode", "Net amount (INR)", "Reference"),
        rows(),
    )
