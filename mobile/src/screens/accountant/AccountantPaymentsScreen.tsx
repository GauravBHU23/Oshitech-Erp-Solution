import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { canReceivePayment, validAmount } from "../../fees";
import { ApiError, fetchAllFeeInvoices, fetchAllFeePayments, recordFeePayment } from "../../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

const MODES = ["cash", "upi", "card", "cheque", "bank_transfer"];
const MODE_LABELS: Record<string, string> = {
  cash: "Cash",
  upi: "UPI",
  card: "Card",
  cheque: "Cheque",
  bank_transfer: "Bank transfer",
};

async function load() {
  const [payments, ...groups] = await Promise.all([
    fetchAllFeePayments(), fetchAllFeeInvoices("unpaid"), fetchAllFeeInvoices("partial"), fetchAllFeeInvoices("overdue"),
  ]);
  const invoices = new Map(groups.flat().filter(canReceivePayment).map((invoice) => [invoice.id, invoice]));
  return { payments, invoices: Array.from(invoices.values()) };
}

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function AccountantPaymentsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [invoiceId, setInvoiceId] = useState<string | null>(null);
  const [amount, setAmount] = useState("");
  const [mode, setMode] = useState("cash");
  const [reference, setReference] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const submit = async () => {
    setFormError("");
    const invoice = state.status === "ready" && state.data.invoices.find((row) => row.id === invoiceId);
    if (!invoice || !validAmount(amount, invoice)) {
      setFormError("Select an invoice and enter a positive amount within its balance.");
      return;
    }
    setSubmitting(true);
    try {
      await recordFeePayment({ invoice: invoice.id, amount: Number(amount), mode, reference: reference.trim() });
      setInvoiceId(null);
      setAmount("");
      setReference("");
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not record payment. Check the amount against the balance." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title="Fee Payments" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <View style={shellStyles.card}>
          <Text style={styles.formLabel}>Record a payment</Text>
          <Text style={styles.hint}>Outstanding invoices</Text>
          <View style={styles.chipRow}>
            {state.data.invoices.length === 0 ? (
              <EmptyText>No unpaid invoices.</EmptyText>
            ) : (
              state.data.invoices.map((inv) => (
                <Chip key={inv.id} label={`${inv.student_name} · ${inv.invoice_no} · ₹${inv.balance}`} selected={invoiceId === inv.id} onPress={() => {
                  if (submitting || invoiceId === inv.id) return;
                  setInvoiceId(inv.id);
                  setAmount("");
                  setReference("");
                  setFormError("");
                }} />
              ))
            )}
          </View>
          <TextInput style={styles.input} placeholder="Amount" placeholderTextColor={colors.textMuted} value={amount} onChangeText={setAmount} keyboardType="numeric" />
          <View style={styles.chipRow}>
            {MODES.map((m) => (
              <Chip key={m} label={MODE_LABELS[m] ?? m} selected={mode === m} onPress={() => setMode(m)} />
            ))}
          </View>
          <TextInput style={styles.input} placeholder="Reference (optional)" placeholderTextColor={colors.textMuted} value={reference} onChangeText={setReference} />
          {formError ? <Text style={styles.formError}>{formError}</Text> : null}
          <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
            <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Record payment"}</Text>
          </Pressable>
        </View>
      )}

      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.payments.length === 0 && <EmptyText>No payments recorded yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.payments.map((p) => (
            <View key={p.id} style={shellStyles.listRowStacked}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>{p.student_name}</Text>
                <Text style={shellStyles.listRowSecondary}>₹{p.amount}</Text>
              </View>
              <Text style={shellStyles.listRowSecondary}>
                {p.receipt_no} · {MODE_LABELS[p.mode] ?? p.mode} · {p.paid_on}
              </Text>
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 8 },
  hint: { fontSize: 12, color: colors.textMuted, marginBottom: 8 },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
  input: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: colors.text,
    backgroundColor: colors.background,
    marginBottom: 10,
  },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
});
