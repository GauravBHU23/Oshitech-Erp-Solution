import { Text, View } from "react-native";
import { fetchMyAdmitCards } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

export default function StudentAdmitCardsScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchMyAdmitCards);

  return (
    <ScreenShell title="Admit Cards" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No admit cards issued yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((card) => (
            <View key={card.id} style={shellStyles.listRowStacked}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>{card.exam_name}</Text>
                {card.is_revoked && <Pill label="Revoked" tone="bad" />}
              </View>
              <Text style={shellStyles.listRowSecondary}>
                {card.exam_start_date} – {card.exam_end_date} · Roll {card.roll_no || "—"} · {card.code}
              </Text>
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}
