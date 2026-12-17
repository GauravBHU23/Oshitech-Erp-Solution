import { useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { fetchMyExams, fetchMyExamSchedule, fetchMyResults, fetchSubjects } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

/** Grade bands match the website's report-cards/page.tsx gradeFor() exactly. */
function gradeFor(percentage: number) {
  if (percentage >= 91) return "A1";
  if (percentage >= 81) return "A2";
  if (percentage >= 71) return "B1";
  if (percentage >= 61) return "B2";
  if (percentage >= 51) return "C1";
  if (percentage >= 41) return "C2";
  if (percentage >= 33) return "D";
  return "E";
}

async function load() {
  const [exams, results, schedule, subjects] = await Promise.all([fetchMyExams(), fetchMyResults(), fetchMyExamSchedule(), fetchSubjects()]);
  return { exams: exams.filter((e) => e.results_published), results, schedule, subjectNameById: new Map(subjects.map((s) => [s.id, s.name])) };
}

export default function StudentReportCardScreen() {
  const { state, refreshing, onRefresh } = useScreenData(load);
  const [examId, setExamId] = useState<string | null>(null);

  const sheet = useMemo(() => {
    if (state.status !== "ready" || !examId) return null;
    const schedule = state.data.schedule.filter((s) => s.exam === examId);
    const results = state.data.results.filter((r) => r.exam === examId);
    const lines = schedule.map((s) => {
      const r = results.find((x) => x.subject === s.subject);
      return {
        subjectName: state.data.subjectNameById.get(s.subject) ?? "Subject",
        max: s.max_marks,
        pass: s.pass_marks,
        marks: r && !r.is_absent && r.marks_obtained !== null ? Number(r.marks_obtained) : null,
        absent: !!r?.is_absent,
        remarks: r?.remarks ?? "",
      };
    });
    const total = lines.reduce((sum, l) => sum + (l.marks ?? 0), 0);
    const maxTotal = lines.reduce((sum, l) => sum + l.max, 0);
    const complete = lines.length > 0 && lines.every((l) => l.absent || (l.marks !== null && Number.isFinite(l.marks)));
    const passed = complete && lines.every((l) => !l.absent && l.marks !== null && l.marks >= l.pass);
    const percentage = maxTotal ? Math.round((total * 10000) / maxTotal) / 100 : 0;
    return { lines, total, maxTotal, percentage, passed, complete };
  }, [state, examId]);

  return (
    <ScreenShell title="My Report Card" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={styles.chipRow}>
            {state.data.exams.length === 0 ? (
              <EmptyText>No published results yet.</EmptyText>
            ) : (
              state.data.exams.map((exam) => (
                <Pressable key={exam.id} style={[styles.chip, examId === exam.id && styles.chipSelected]} onPress={() => setExamId(exam.id)}>
                  <Text style={[styles.chipText, examId === exam.id && styles.chipTextSelected]}>{exam.name}</Text>
                </Pressable>
              ))
            )}
          </View>

          {sheet && !sheet.lines.length && <EmptyText>No subjects scheduled for this exam.</EmptyText>}
          {sheet && sheet.lines.length > 0 && (
            <>
              <View style={shellStyles.card}>
                {sheet.lines.map((line, idx) => (
                  <View key={idx} style={shellStyles.listRowStacked}>
                    <View style={shellStyles.listRowHeader}>
                      <Text style={shellStyles.listRowPrimary}>{line.subjectName}</Text>
                      <Text style={shellStyles.listRowSecondary}>
                        {line.absent ? "Absent" : line.marks === null ? "—" : `${line.marks}/${line.max}`}
                      </Text>
                    </View>
                    {!line.absent && line.marks !== null && line.max > 0 && (
                      <Text style={shellStyles.listRowSecondary}>Grade {gradeFor((line.marks * 100) / line.max)}</Text>
                    )}
                  </View>
                ))}
              </View>

              {!sheet.complete ? <EmptyText>Results pending for one or more subjects.</EmptyText> : (
              <View style={shellStyles.card}>
                <View style={styles.summaryRow}>
                  <View style={styles.summaryItem}>
                    <Text style={styles.summaryValue}>
                      {sheet.total}/{sheet.maxTotal}
                    </Text>
                    <Text style={styles.summaryLabel}>Total</Text>
                  </View>
                  <View style={styles.summaryItem}>
                    <Text style={styles.summaryValue}>{sheet.percentage}%</Text>
                    <Text style={styles.summaryLabel}>Percentage</Text>
                  </View>
                  <View style={styles.summaryItem}>
                    <Text style={styles.summaryValue}>{gradeFor(sheet.percentage)}</Text>
                    <Text style={styles.summaryLabel}>Grade</Text>
                  </View>
                </View>
                <Pill label={sheet.passed ? "Passed" : "Not passed"} tone={sheet.passed ? "good" : "bad"} />
              </View>
              )}
            </>
          )}
        </>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
  summaryRow: { flexDirection: "row", justifyContent: "space-between", marginBottom: 10 },
  summaryItem: { alignItems: "center", flex: 1 },
  summaryValue: { fontSize: 16, fontWeight: "700", color: colors.text },
  summaryLabel: { fontSize: 11, color: colors.textMuted, marginTop: 2 },
});
