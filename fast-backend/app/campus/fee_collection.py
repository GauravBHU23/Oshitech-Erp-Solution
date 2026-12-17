"""Port of apps/campus/fee_collection.py — merges payments + adjustments
(signed -amount for adjustments, so refunds net out of the daily total) into
one date-ordered CSV."""
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.campus.models import FeeAdjustment, FeeInvoice, FeePayment
from app.core.csv_export import csv_download
from app.schools.models import School
from app.students.models import Student

MODE_LABELS = {"cash": "Cash", "upi": "UPI", "card": "Card", "bank": "Bank transfer", "cheque": "Cheque", "online": "Online"}
ADJUSTMENT_LABELS = {"cashfree_refund": "Cashfree refund", "offline_refund": "Refund recorded by school", "correction": "Payment correction"}


async def export_collection(db: AsyncSession, payment_ids: list, start: date, end: date):
    receipts = (await db.execute(
        select(FeePayment).where(FeePayment.id.in_(payment_ids), FeePayment.paid_on.between(start, end)).order_by(FeePayment.paid_on, FeePayment.receipt_no)
    )).scalars().all()
    adjustments = (await db.execute(
        select(FeeAdjustment).where(FeeAdjustment.payment_id.in_(payment_ids), FeeAdjustment.effective_date.between(start, end)).order_by(FeeAdjustment.effective_date, FeeAdjustment.id)
    )).scalars().all()

    payments_by_id = {p.id: p for p in receipts}
    receipt_rows = [(payment.paid_on, payment, "Payment", payment.amount, payment.reference) for payment in receipts]
    # Adjustments whose payment isn't in this result set (outside the same
    # date range/payment-id scope the caller already filtered by) are dropped —
    # matches Django's payment__invoice relation lookup implicitly scoping the
    # same way via the `payments` queryset it filters FeeAdjustment against.
    adjustment_rows = [
        (adj.effective_date, payments_by_id[adj.payment_id], ADJUSTMENT_LABELS.get(adj.kind, adj.kind), -adj.amount, adj.reference)
        for adj in adjustments if adj.payment_id in payments_by_id
    ]
    merged = sorted([*receipt_rows, *adjustment_rows], key=lambda row: row[0])

    invoice_ids = {payment.invoice_id for _, payment, *_ in merged if payment}
    invoices = {i.id: i for i in (await db.execute(select(FeeInvoice).where(FeeInvoice.id.in_(invoice_ids)))).scalars().all()}
    student_ids = {inv.student_id for inv in invoices.values()}
    student_rows = (await db.execute(
        select(Student, User).join(User, User.id == Student.user_id).where(Student.id.in_(student_ids))
    )).all()
    students = {s.id: (s, u) for s, u in student_rows}
    school_ids = {payment.school_id for _, payment, *_ in merged if payment}
    schools = {s.id: s for s in (await db.execute(select(School).where(School.id.in_(school_ids)))).scalars().all()}

    def rows():
        for day, payment, entry, amount, reference in merged:
            if payment is None:
                continue
            invoice = invoices.get(payment.invoice_id)
            if invoice is None:
                continue
            student, user = students.get(invoice.student_id, (None, None))
            school = schools.get(payment.school_id)
            yield (
                day.isoformat(), school.name if school else "", invoice.invoice_no, payment.receipt_no,
                student.admission_no if student else "", (f"{user.first_name} {user.last_name}".strip() if user else ""),
                entry, MODE_LABELS.get(payment.mode, payment.mode), str(amount.quantize(Decimal("0.01"))), reference,
            )

    return csv_download(
        f"fee-collection-{start}-{end}.csv",
        ["Date", "School", "Invoice", "Receipt", "Admission no.", "Student", "Entry", "Mode", "Net amount (INR)", "Reference"],
        rows(),
    )
