import { Text, View } from "react-native";
import { fetchMyResults } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

export default function StudentResultsScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchMyResults);

  return (
    <ScreenShell title="My Results" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No results published yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((result) => (
            <View key={result.id} style={shellStyles.listRow}>
              <View>
                <Text style={shellStyles.listRowPrimary}>{result.subject_name}</Text>
                <Text style={shellStyles.listRowSecondary}>{result.exam_name}</Text>
                {result.remarks ? <Text style={shellStyles.listRowDescription}>{result.remarks}</Text> : null}
              </View>
              {result.is_absent ? (
                <Pill label="Absent" tone="bad" />
              ) : (
                <Text style={shellStyles.listRowPrimary}>
                  {result.marks_obtained ?? "—"} / {result.max_marks ?? "—"}
                </Text>
              )}
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}
