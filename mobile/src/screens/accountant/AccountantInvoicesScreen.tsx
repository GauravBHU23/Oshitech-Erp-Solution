import { useCallback, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { fetchAllFeeInvoices } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

const FILTERS = ["all", "unpaid", "partial", "paid", "overdue"];

function statusTone(status: string): "good" | "bad" | "neutral" {
  if (status === "paid") return "good";
  if (status === "overdue") return "bad";
  return "neutral";
}

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function AccountantInvoicesScreen() {
  const [filter, setFilter] = useState("all");
  const loadInvoices = useCallback(
    () => fetchAllFeeInvoices(filter === "all" ? undefined : filter),
    [filter],
  );
  const { state, refreshing, onRefresh } = useScreenData(loadInvoices);

  return (
    <ScreenShell title="Fee Invoices" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={styles.chipRow}>
        {FILTERS.map((f) => (
          <Chip key={f} label={f} selected={filter === f} onPress={() => setFilter(f)} />
        ))}
      </View>

      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No invoices match this filter.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((inv) => (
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
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
});
