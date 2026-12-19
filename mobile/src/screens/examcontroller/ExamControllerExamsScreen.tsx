import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import {
  ApiError,
  createExam,
  fetchAcademicYears,
  fetchAllExams,
  fetchCourses,
  generateAdmitCards,
  publishExamResults,
  updateExamStatus,
} from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  const [exams, courses, years] = await Promise.all([fetchAllExams(), fetchCourses(), fetchAcademicYears()]);
  return { exams, courses, years };
}

const NEXT_STATUS: Record<string, { label: string; next: string } | undefined> = {
  draft: { label: "Publish to scheduled", next: "scheduled" },
  scheduled: { label: "Mark ongoing", next: "ongoing" },
  ongoing: { label: "Mark completed", next: "completed" },
};

const STATUS_LABELS: Record<string, string> = {
  draft: "Draft",
  scheduled: "Scheduled",
  ongoing: "Ongoing",
  completed: "Completed",
};

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function ExamControllerExamsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [examName, setExamName] = useState("");
  const [courseId, setCourseId] = useState<string | null>(null);
  const [yearId, setYearId] = useState<string | null>(null);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [actionNote, setActionNote] = useState("");

  const withAction = async (fn: () => Promise<void>) => {
    setFormError("");
    setActionNote("");
    setSubmitting(true);
    try {
      await fn();
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not complete that action." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title="Exams" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>New exam</Text>
            <TextInput style={styles.input} placeholder="Exam name" placeholderTextColor={colors.textMuted} value={examName} onChangeText={setExamName} />
            <View style={styles.chipRow}>
              {state.data.courses.map((c) => (
                <Chip key={c.id} label={c.name} selected={courseId === c.id} onPress={() => setCourseId(c.id)} />
              ))}
            </View>
            <View style={styles.chipRow}>
              {state.data.years.map((y) => (
                <Chip key={y.id} label={y.label} selected={yearId === y.id} onPress={() => setYearId(y.id)} />
              ))}
            </View>
            <TextInput style={styles.input} placeholder="Start date (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={startDate} onChangeText={setStartDate} />
            <TextInput style={styles.input} placeholder="End date (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={endDate} onChangeText={setEndDate} />
            {formError ? <Text style={styles.formError}>{formError}</Text> : null}
            <Pressable
              style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
              disabled={submitting}
              onPress={() =>
                void withAction(async () => {
                  if (!examName.trim() || !courseId || !yearId || !startDate || !endDate) throw new ApiError(400, {});
                  await createExam({ name: examName.trim(), course: courseId, academic_year: yearId, start_date: startDate, end_date: endDate });
                  setExamName("");
                  setStartDate("");
                  setEndDate("");
                })
              }
            >
              <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Create exam"}</Text>
            </Pressable>
          </View>

          <View style={shellStyles.card}>
            {actionNote ? <Text style={styles.hint}>{actionNote}</Text> : null}
            {state.data.exams.length === 0 && <EmptyText>No exams yet.</EmptyText>}
            {state.data.exams.map((exam) => (
              <View key={exam.id} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{exam.name}</Text>
                  <Pill label={exam.results_published ? "Published" : STATUS_LABELS[exam.status] ?? exam.status} tone={exam.results_published ? "good" : "neutral"} />
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  {exam.start_date} – {exam.end_date} {exam.results_locked ? "· Locked" : ""}
                </Text>
                <View style={styles.actionRow}>
                  {NEXT_STATUS[exam.status] && (
                    <Pressable
                      style={({ pressed }) => [styles.actionChip, styles.actionChipPrimary, pressed && styles.actionChipPressed]}
                      onPress={() =>
                        void withAction(async () => {
                          const transition = NEXT_STATUS[exam.status];
                          if (!transition) return;
                          await updateExamStatus(exam.id, transition.next);
                          setActionNote(`${exam.name} is now "${STATUS_LABELS[transition.next] ?? transition.next}".`);
                        })
                      }
                    >
                      <Text style={styles.linkButtonTextPrimary}>{NEXT_STATUS[exam.status]?.label}</Text>
                    </Pressable>
                  )}
                  <Pressable
                    style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                    onPress={() =>
                      void withAction(async () => {
                        const res = await generateAdmitCards(exam.id);
                        setActionNote(`Generated ${res.created} admit card(s) of ${res.total_students} student(s).`);
                      })
                    }
                  >
                    <Text style={styles.linkButtonText}>Generate admit cards</Text>
                  </Pressable>
                  {!exam.results_published && (
                    <Pressable
                      style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                      onPress={() =>
                        void withAction(async () => {
                          await publishExamResults(exam.id);
                        })
                      }
                    >
                      <Text style={styles.linkButtonText}>Publish results</Text>
                    </Pressable>
                  )}
                </View>
              </View>
            ))}
          </View>
        </>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 8 },
  hint: { fontSize: 12, color: colors.textMuted, marginBottom: 8 },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
  input: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: colors.text,
    backgroundColor: colors.background,
    marginBottom: 10,
  },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
  actionRow: { flexDirection: "row", flexWrap: "wrap", gap: 10, marginTop: 8 },
  actionChip: {
    backgroundColor: colors.infoBg,
    borderRadius: 8,
    paddingVertical: 7,
    paddingHorizontal: 12,
  },
  actionChipPressed: { opacity: 0.7 },
  actionChipPrimary: { backgroundColor: colors.primary },
  linkButtonText: { fontSize: 12, color: colors.primary, fontWeight: "600" },
  linkButtonTextPrimary: { fontSize: 12, color: colors.primaryText, fontWeight: "700" },
});
