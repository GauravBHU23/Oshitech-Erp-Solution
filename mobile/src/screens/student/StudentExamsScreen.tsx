import { StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { fetchMyExams, fetchMyExamSchedule } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

async function load() {
  const [exams, schedule] = await Promise.all([fetchMyExams(), fetchMyExamSchedule()]);
  const examNameById = new Map(exams.map((exam) => [exam.id, exam.name]));
  return { exams, schedule, examNameById };
}

export default function StudentExamsScreen() {
  const { state, refreshing, onRefresh } = useScreenData(load);

  return (
    <ScreenShell title="Exams" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <Text style={styles.sectionLabel}>Exams</Text>
          <View style={shellStyles.card}>
            {state.data.exams.length === 0 ? (
              <EmptyText>No exams scheduled yet.</EmptyText>
            ) : (
              state.data.exams.map((exam) => (
                <View key={exam.id} style={shellStyles.listRow}>
                  <View>
                    <Text style={shellStyles.listRowPrimary}>{exam.name}</Text>
                    <Text style={shellStyles.listRowSecondary}>
                      {exam.start_date} – {exam.end_date}
                    </Text>
                  </View>
                  <Pill
                    label={exam.results_published ? "Results out" : exam.status}
                    tone={exam.results_published ? "good" : "neutral"}
                  />
                </View>
              ))
            )}
          </View>

          <Text style={styles.sectionLabel}>Exam schedule</Text>
          <View style={shellStyles.card}>
            {state.data.schedule.length === 0 ? (
              <EmptyText>No subject-wise schedule published yet.</EmptyText>
            ) : (
              state.data.schedule.map((row) => (
                <View key={row.id} style={shellStyles.listRow}>
                  <View>
                    <Text style={shellStyles.listRowPrimary}>{state.data.examNameById.get(row.exam) ?? "Exam"}</Text>
                    <Text style={shellStyles.listRowSecondary}>
                      {row.date} · {row.start_time}–{row.end_time}
                    </Text>
                  </View>
                  <Text style={shellStyles.listRowSecondary}>{row.venue || "—"}</Text>
                </View>
              ))
            )}
          </View>
        </>
      )}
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
