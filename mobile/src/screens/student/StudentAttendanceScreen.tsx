import { StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { fetchMyAttendance, fetchMyAttendanceSummary } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

async function load() {
  const [summaryRows, history] = await Promise.all([fetchMyAttendanceSummary(), fetchMyAttendance()]);
  return { summary: summaryRows[0] ?? null, history };
}

function statusTone(status: string): "good" | "bad" | "neutral" {
  const code = status.toLowerCase();
  if (code === "present") return "good";
  if (code === "absent") return "bad";
  return "neutral";
}

export default function StudentAttendanceScreen() {
  const { state, refreshing, onRefresh } = useScreenData(load);

  return (
    <ScreenShell title="My Attendance" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          {state.data.summary && (
            <View style={styles.statGrid}>
              <Stat label="Present" value={state.data.summary.present} />
              <Stat label="Absent" value={state.data.summary.absent} />
              <Stat label="Late" value={state.data.summary.late} />
              <Stat label="Attendance %" value={state.data.summary.percentage != null ? `${state.data.summary.percentage}%` : "—"} />
            </View>
          )}

          <Text style={styles.sectionLabel}>History</Text>
          <View style={shellStyles.card}>
            {state.data.history.length === 0 ? (
              <EmptyText>No attendance records yet.</EmptyText>
            ) : (
              state.data.history.map((row) => (
                <View key={row.id} style={shellStyles.listRow}>
                  <View>
                    <Text style={shellStyles.listRowPrimary}>{row.date}</Text>
                    {row.remarks ? <Text style={shellStyles.listRowSecondary}>{row.remarks}</Text> : null}
                  </View>
                  <Pill label={row.status} tone={statusTone(row.status)} />
                </View>
              ))
            )}
          </View>
        </>
      )}
    </ScreenShell>
  );
}

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <View style={styles.statCard}>
      <View style={styles.statCardInner}>
        <Text style={styles.statValue}>{value}</Text>
        <Text style={styles.statLabel}>{label}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  statGrid: { flexDirection: "row", flexWrap: "wrap", marginHorizontal: -6, marginBottom: 8 },
  statCard: { width: "50%", padding: 6 },
  statCardInner: { borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, borderRadius: 12, padding: 14 },
  statValue: { fontSize: 18, fontWeight: "700", color: colors.text },
  statLabel: { fontSize: 11, color: colors.textMuted, marginTop: 4 },
  sectionLabel: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.textMuted,
    marginBottom: 10,
    marginTop: 12,
    textTransform: "uppercase",
    letterSpacing: 0.5,
  },
});
