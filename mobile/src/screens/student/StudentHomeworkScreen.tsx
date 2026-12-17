import { Text, View } from "react-native";
import { fetchMyHomework } from "../../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

export default function StudentHomeworkScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchMyHomework);

  return (
    <ScreenShell title="Homework" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No homework assigned yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((hw) => (
            <View key={hw.id} style={shellStyles.listRowStacked}>
              <Text style={shellStyles.listRowPrimary}>{hw.title}</Text>
              <Text style={shellStyles.listRowSecondary}>
                {hw.subject_name} · Assigned {hw.assigned_on} · Due {hw.due_date}
              </Text>
              {hw.description ? <Text style={shellStyles.listRowDescription}>{hw.description}</Text> : null}
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}
