import { StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { fetchMyTimetable, StudentTimetableRow } from "../../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

function groupByDay(rows: StudentTimetableRow[]): { day_name: string; day: number; rows: StudentTimetableRow[] }[] {
  const byDay = new Map<number, { day_name: string; day: number; rows: StudentTimetableRow[] }>();
  for (const row of rows) {
    const group = byDay.get(row.day) ?? { day_name: row.day_name, day: row.day, rows: [] };
    group.rows.push(row);
    byDay.set(row.day, group);
  }
  return [...byDay.values()].sort((a, b) => a.day - b.day).map((g) => ({ ...g, rows: g.rows.sort((a, b) => a.period - b.period) }));
}

export default function StudentTimetableScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchMyTimetable);
  const groups = state.status === "ready" ? groupByDay(state.data) : [];

  return (
    <ScreenShell title="My Timetable" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && groups.length === 0 && <EmptyText>No timetable entries yet.</EmptyText>}
      {groups.map((group) => (
        <View key={group.day}>
          <Text style={styles.dayLabel}>{group.day_name}</Text>
          <View style={shellStyles.card}>
            {group.rows.map((row) => (
              <View key={row.id} style={shellStyles.listRow}>
                <View>
                  <Text style={shellStyles.listRowPrimary}>{row.subject_name}</Text>
                  <Text style={shellStyles.listRowSecondary}>
                    {row.teacher_name || "—"} {row.room ? `· Room ${row.room}` : ""}
                  </Text>
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  {row.start_time}–{row.end_time}
                </Text>
              </View>
            ))}
          </View>
        </View>
      ))}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  dayLabel: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.textMuted,
    marginBottom: 10,
    marginTop: 4,
    textTransform: "uppercase",
    letterSpacing: 0.5,
  },
});
