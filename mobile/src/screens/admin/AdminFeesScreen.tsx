import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { canReceivePayment, validAmount } from "../../fees";
import { validDate } from "../../dates";
import {
  ApiError,
  createFeeStructure,
  fetchAllFeeInvoices,
  fetchAllFeePayments,
  fetchCollectionSummary,
  fetchFeeInvoiceSummary,
  fetchFeeStructures,
  generateInvoicesForStructure,
  recordFeePayment,
} from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

type Tab = "structures" | "invoices" | "payments";

async function load() {
  const [structures, invoices, payments, summary, collection] = await Promise.all([
    fetchFeeStructures(),
    fetchAllFeeInvoices(),
    fetchAllFeePayments(),
    fetchFeeInvoiceSummary(),
    fetchCollectionSummary(),
  ]);
  return { structures, invoices, payments, summary, collection };
}

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

function statusTone(status: string): "good" | "bad" | "neutral" {
  if (status === "paid") return "good";
  if (status === "overdue") return "bad";
  return "neutral";
}

export default function AdminFeesScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [tab, setTab] = useState<Tab>("structures");
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [structureName, setStructureName] = useState("");
  const [structureAmount, setStructureAmount] = useState("");
  const [structureDueDate, setStructureDueDate] = useState("");
  const [structureClassLevel, setStructureClassLevel] = useState("");

  const [paymentInvoiceId, setPaymentInvoiceId] = useState<string | null>(null);
  const [paymentAmount, setPaymentAmount] = useState("");
  const [paymentMode, setPaymentMode] = useState("cash");
  const [paymentReference, setPaymentReference] = useState("");

  const withSubmit = async (fn: () => Promise<void>) => {
    setFormError("");
    setSubmitting(true);
    try {
      await fn();
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not save. Check the fields." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title="Fees" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <View style={styles.summaryRow}>
              <View style={styles.summaryItem}>
                <Text style={styles.summaryValue}>₹{Math.round(Number(state.data.collection.today))}</Text>
                <Text style={styles.summaryLabel}>Collected today</Text>
              </View>
              <View style={styles.summaryItem}>
                <Text style={styles.summaryValue}>₹{Math.round(Number(state.data.collection.this_month))}</Text>
                <Text style={styles.summaryLabel}>This month</Text>
              </View>
              <View style={styles.summaryItem}>
                <Text style={styles.summaryValue}>₹{Math.round(Number(state.data.summary.due))}</Text>
                <Text style={styles.summaryLabel}>Outstanding</Text>
              </View>
            </View>
          </View>

          <View style={styles.chipRow}>
            {(["structures", "invoices", "payments"] as Tab[]).map((t) => (
              <Chip key={t} label={t} selected={tab === t} onPress={() => setTab(t)} />
            ))}
          </View>

          {tab === "structures" && (
            <View style={shellStyles.card}>
              <Text style={styles.formLabel}>New fee structure</Text>
              <TextInput style={styles.input} placeholder="Name (e.g. Tuition Fee Term 1)" placeholderTextColor={colors.textMuted} value={structureName} onChangeText={setStructureName} />
              <TextInput style={styles.input} placeholder="Amount" placeholderTextColor={colors.textMuted} value={structureAmount} onChangeText={setStructureAmount} keyboardType="numeric" />
              <TextInput style={styles.input} placeholder="Due date (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={structureDueDate} onChangeText={setStructureDueDate} />
              <TextInput style={styles.input} placeholder="Class level (blank = all)" placeholderTextColor={colors.textMuted} value={structureClassLevel} onChangeText={setStructureClassLevel} />
              {formError ? <Text style={styles.formError}>{formError}</Text> : null}
              <Pressable
                style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
                disabled={submitting}
                onPress={() =>
                  void withSubmit(async () => {
                    if (!structureName.trim() || !validAmount(structureAmount) || !validDate(structureDueDate)) throw new ApiError(400, {});
                    await createFeeStructure({
                      name: structureName.trim(),
                      amount: Number(structureAmount),
                      due_date: structureDueDate,
                      class_level: structureClassLevel.trim(),
                    });
                    setStructureName("");
                    setStructureAmount("");
                    setStructureDueDate("");
                    setStructureClassLevel("");
                  })
                }
              >
                <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Add fee structure"}</Text>
              </Pressable>

              <Text style={[styles.formLabel, styles.listHeading]}>Existing</Text>
              {state.data.structures.length === 0 && <EmptyText>No fee structures yet.</EmptyText>}
              {state.data.structures.map((s) => (
                <View key={s.id} style={shellStyles.listRowStacked}>
                  <View style={shellStyles.listRowHeader}>
                    <Text style={shellStyles.listRowPrimary}>{s.name}</Text>
                    <Text style={shellStyles.listRowSecondary}>₹{s.amount}</Text>
                  </View>
                  <Text style={shellStyles.listRowSecondary}>
                    Due {s.due_date} · {s.invoice_count} invoice(s) generated
                  </Text>
                  <Pressable
                    style={styles.linkButton}
                    onPress={() =>
                      void withSubmit(async () => {
                        await generateInvoicesForStructure(s.id);
                      })
                    }
                  >
                    <Text style={styles.linkButtonText}>Generate invoices for all students</Text>
                  </Pressable>
                </View>
              ))}
            </View>
          )}

          {tab === "invoices" && (
            <View style={shellStyles.card}>
              {state.data.invoices.length === 0 && <EmptyText>No invoices yet.</EmptyText>}
              {state.data.invoices.map((inv) => (
                <View key={inv.id} style={shellStyles.listRowStacked}>
                  <View style={shellStyles.listRowHeader}>
                    <Text style={shellStyles.listRowPrimary}>{inv.student_name}</Text>
                    <Pill label={inv.status} tone={statusTone(inv.status)} />
                  </View>
                  <Text style={shellStyles.listRowSecondary}>
                    {inv.title} · {inv.invoice_no} · Due {inv.due_date}
                  </Text>
                  <Text style={shellStyles.listRowSecondary}>
                    Total ₹{inv.total} · Paid ₹{inv.paid} · Balance ₹{inv.balance}
                  </Text>
                  {canReceivePayment(inv) && (
                    <Pressable style={styles.submitButton} disabled={submitting} onPress={() => {
                      setPaymentInvoiceId(inv.id);
                      setPaymentAmount("");
                      setPaymentReference("");
                      setFormError("");
                      setTab("payments");
                    }}>
                      <Text style={styles.submitButtonText}>Select invoice for payment</Text>
                    </Pressable>
                  )}
                </View>
              ))}
            </View>
          )}

          {tab === "payments" && (
            <>
              <View style={shellStyles.card}>
                <Text style={styles.formLabel}>Record a payment</Text>
                <Text style={styles.hint}>Pick an unpaid invoice from the Invoices tab first, or paste its invoice ID below.</Text>
                <TextInput
                  style={styles.input}
                  placeholder="Invoice ID"
                  placeholderTextColor={colors.textMuted}
                  value={paymentInvoiceId ?? ""}
                  onChangeText={setPaymentInvoiceId}
                  autoCapitalize="none"
                />
                <TextInput style={styles.input} placeholder="Amount" placeholderTextColor={colors.textMuted} value={paymentAmount} onChangeText={setPaymentAmount} keyboardType="numeric" />
                <View style={styles.chipRow}>
                  {["cash", "upi", "card", "cheque", "bank_transfer"].map((m) => (
                    <Chip key={m} label={m} selected={paymentMode === m} onPress={() => setPaymentMode(m)} />
                  ))}
                </View>
                <TextInput style={styles.input} placeholder="Reference (optional)" placeholderTextColor={colors.textMuted} value={paymentReference} onChangeText={setPaymentReference} />
                {formError ? <Text style={styles.formError}>{formError}</Text> : null}
                <Pressable
                  style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
                  disabled={submitting}
                  onPress={() =>
                    void withSubmit(async () => {
                      const invoice = state.data.invoices.find((inv) => inv.id === paymentInvoiceId?.trim());
                      if (!paymentInvoiceId?.trim() || !validAmount(paymentAmount, invoice)) throw new ApiError(400, {});
                      await recordFeePayment({
                        invoice: paymentInvoiceId.trim(),
                        amount: Number(paymentAmount),
                        mode: paymentMode,
                        reference: paymentReference.trim(),
                      });
                      setPaymentInvoiceId(null);
                      setPaymentAmount("");
                      setPaymentReference("");
                    })
                  }
                >
                  <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Record payment"}</Text>
                </Pressable>
              </View>

              <View style={shellStyles.card}>
                {state.data.payments.length === 0 && <EmptyText>No payments recorded yet.</EmptyText>}
                {state.data.payments.map((p) => (
                  <View key={p.id} style={shellStyles.listRowStacked}>
                    <View style={shellStyles.listRowHeader}>
                      <Text style={shellStyles.listRowPrimary}>{p.student_name}</Text>
                      <Text style={shellStyles.listRowSecondary}>₹{p.amount}</Text>
                    </View>
                    <Text style={shellStyles.listRowSecondary}>
                      {p.receipt_no} · {p.mode} · {p.paid_on}
                    </Text>
                  </View>
                ))}
              </View>
            </>
          )}
        </>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  summaryRow: { flexDirection: "row", justifyContent: "space-between" },
  summaryItem: { alignItems: "center", flex: 1 },
  summaryValue: { fontSize: 16, fontWeight: "700", color: colors.text },
  summaryLabel: { fontSize: 11, color: colors.textMuted, marginTop: 2 },
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 8 },
  listHeading: { marginTop: 16 },
  hint: { fontSize: 12, color: colors.textMuted, marginBottom: 8 },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600", textTransform: "capitalize" },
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
  linkButton: { marginTop: 6 },
  linkButtonText: { fontSize: 12, color: colors.primary, fontWeight: "600" },
});
