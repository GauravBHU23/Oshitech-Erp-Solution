import type { AdminFeeInvoiceRow } from "./api/client";

export function canReceivePayment(invoice: AdminFeeInvoiceRow): boolean {
  return ["unpaid", "partial", "overdue"].includes(invoice.status) && Number(invoice.balance) > 0;
}

export function validAmount(text: string, invoice?: AdminFeeInvoiceRow): boolean {
  const amount = Number(text);
  if (!/^\d+(\.\d{1,2})?$/.test(text.trim()) || !Number.isFinite(amount) || amount <= 0) return false;
  return !invoice || (canReceivePayment(invoice) && amount <= Number(invoice.balance));
}
