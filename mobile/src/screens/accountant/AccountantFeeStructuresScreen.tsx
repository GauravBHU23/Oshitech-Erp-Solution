import { Text, View } from "react-native";
import { fetchFeeStructures } from "../../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

export default function AccountantFeeStructuresScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchFeeStructures);

  return (
    <ScreenShell title="Fee Structures" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && (
          <EmptyText>No fee structures yet. Your school admin sets these up from the web portal.</EmptyText>
        )}
        {state.status === "ready" &&
          state.data.map((s) => (
            <View key={s.id} style={shellStyles.listRowStacked}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>{s.name}</Text>
                <Text style={shellStyles.listRowSecondary}>₹{s.amount}</Text>
              </View>
              <Text style={shellStyles.listRowSecondary}>
                Due {s.due_date} · {s.invoice_count} invoice(s) · {s.class_level || "All classes"}
              </Text>
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}
