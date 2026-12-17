import { Text, View } from "react-native";
import { fetchMyFeeInvoices } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

function statusTone(status: string): "good" | "bad" | "neutral" {
  if (status === "paid") return "good";
  if (status === "overdue") return "bad";
  return "neutral";
}

export default function StudentFeesScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchMyFeeInvoices);

  return (
    <ScreenShell title="My Fees" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No fee invoices yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((invoice) => (
            <View key={invoice.id} style={shellStyles.listRowStacked}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>{invoice.title}</Text>
                <Pill label={invoice.status} tone={statusTone(invoice.status)} />
              </View>
              <Text style={shellStyles.listRowSecondary}>
                {invoice.invoice_no} · ₹{invoice.amount} · Balance ₹{invoice.balance} · Due {invoice.due_date}
              </Text>
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}
