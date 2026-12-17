import { StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { fetchMyTimetable } from "../../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

const DAY_ORDER = [1, 2, 3, 4, 5, 6, 7];

export default function TeacherTimetableScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchMyTimetable);

  const grouped =
    state.status === "ready"
      ? DAY_ORDER.map((day) => ({
          day,
          entries: state.data.filter((e) => e.day === day).sort((a, b) => a.period - b.period),
        })).filter((group) => group.entries.length > 0)
      : [];

  return (
    <ScreenShell title="My Timetable" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && grouped.length === 0 && (
        <View style={shellStyles.card}>
          <EmptyText>No timetable entries yet.</EmptyText>
        </View>
      )}
      {grouped.map((group) => (
        <View key={group.day}>
          <Text style={styles.sectionLabel}>{group.entries[0]?.day_name ?? `Day ${group.day}`}</Text>
          <View style={shellStyles.card}>
            {group.entries.map((entry) => (
              <View key={entry.id} style={shellStyles.listRow}>
                <View>
                  <Text style={shellStyles.listRowPrimary}>{entry.subject_name}</Text>
                  <Text style={shellStyles.listRowSecondary}>
                    Period {entry.period} · {entry.start_time}–{entry.end_time}
                  </Text>
                </View>
                <Text style={shellStyles.listRowSecondary}>{entry.room || "—"}</Text>
              </View>
            ))}
          </View>
        </View>
      ))}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  sectionLabel: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.textMuted,
    marginBottom: 10,
    marginTop: 4,
    textTransform: "uppercase",
    letterSpacing: 0.5,
  },
});
