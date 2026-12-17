import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import {
  ApiError,
  createExam,
  createExamSchedule,
  fetchAcademicYears,
  fetchAllExams,
  fetchCourses,
  fetchSubjects,
  generateAdmitCards,
  publishExamResults,
  unlockExamResults,
} from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  const [exams, courses, years, subjects] = await Promise.all([
    fetchAllExams(),
    fetchCourses(),
    fetchAcademicYears(),
    fetchSubjects(),
  ]);
  return { exams, courses, years, subjects };
}

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function AdminExamsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [actionNote, setActionNote] = useState("");

  const [examName, setExamName] = useState("");
  const [examCourseId, setExamCourseId] = useState<string | null>(null);
  const [examYearId, setExamYearId] = useState<string | null>(null);
  const [examStart, setExamStart] = useState("");
  const [examEnd, setExamEnd] = useState("");

  const [scheduleExamId, setScheduleExamId] = useState<string | null>(null);
  const [scheduleSubjectId, setScheduleSubjectId] = useState<string | null>(null);
  const [scheduleDate, setScheduleDate] = useState("");
  const [scheduleStart, setScheduleStart] = useState("");
  const [scheduleEnd, setScheduleEnd] = useState("");
  const [scheduleMaxMarks, setScheduleMaxMarks] = useState("100");
  const [schedulePassMarks, setSchedulePassMarks] = useState("33");

  const withSubmit = async (fn: () => Promise<void>) => {
    setFormError("");
    setActionNote("");
    setSubmitting(true);
    try {
      await fn();
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not save. Check the fields." : "Check your connection and try again.");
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
                <Chip key={c.id} label={c.name} selected={examCourseId === c.id} onPress={() => setExamCourseId(c.id)} />
              ))}
            </View>
            <View style={styles.chipRow}>
              {state.data.years.map((y) => (
                <Chip key={y.id} label={y.label} selected={examYearId === y.id} onPress={() => setExamYearId(y.id)} />
              ))}
            </View>
            <TextInput style={styles.input} placeholder="Start date (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={examStart} onChangeText={setExamStart} />
            <TextInput style={styles.input} placeholder="End date (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={examEnd} onChangeText={setExamEnd} />
            {formError ? <Text style={styles.formError}>{formError}</Text> : null}
            <Pressable
              style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
              disabled={submitting}
              onPress={() =>
                void withSubmit(async () => {
                  if (!examName.trim() || !examCourseId || !examYearId || !examStart || !examEnd) throw new ApiError(400, {});
                  await createExam({ name: examName.trim(), course: examCourseId, academic_year: examYearId, start_date: examStart, end_date: examEnd });
                  setExamName("");
                  setExamStart("");
                  setExamEnd("");
                })
              }
            >
              <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Create exam"}</Text>
            </Pressable>
          </View>

          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>Add exam schedule</Text>
            <View style={styles.chipRow}>
              {state.data.exams.map((e) => (
                <Chip key={e.id} label={e.name} selected={scheduleExamId === e.id} onPress={() => setScheduleExamId(e.id)} />
              ))}
            </View>
            <View style={styles.chipRow}>
              {state.data.subjects.map((s) => (
                <Chip key={s.id} label={s.name} selected={scheduleSubjectId === s.id} onPress={() => setScheduleSubjectId(s.id)} />
              ))}
            </View>
            <TextInput style={styles.input} placeholder="Date (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={scheduleDate} onChangeText={setScheduleDate} />
            <TextInput style={styles.input} placeholder="Start time (HH:MM)" placeholderTextColor={colors.textMuted} value={scheduleStart} onChangeText={setScheduleStart} />
            <TextInput style={styles.input} placeholder="End time (HH:MM)" placeholderTextColor={colors.textMuted} value={scheduleEnd} onChangeText={setScheduleEnd} />
            <TextInput style={styles.input} placeholder="Max marks" placeholderTextColor={colors.textMuted} value={scheduleMaxMarks} onChangeText={setScheduleMaxMarks} keyboardType="numeric" />
            <TextInput style={styles.input} placeholder="Pass marks" placeholderTextColor={colors.textMuted} value={schedulePassMarks} onChangeText={setSchedulePassMarks} keyboardType="numeric" />
            <Pressable
              style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
              disabled={submitting}
              onPress={() =>
                void withSubmit(async () => {
                  if (!scheduleExamId || !scheduleSubjectId || !scheduleDate || !scheduleStart || !scheduleEnd) throw new ApiError(400, {});
                  await createExamSchedule({
                    exam: scheduleExamId,
                    subject: scheduleSubjectId,
                    date: scheduleDate,
                    start_time: scheduleStart,
                    end_time: scheduleEnd,
                    max_marks: Number(scheduleMaxMarks) || 100,
                    pass_marks: Number(schedulePassMarks) || 33,
                  });
                  setScheduleDate("");
                  setScheduleStart("");
                  setScheduleEnd("");
                })
              }
            >
              <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Add schedule"}</Text>
            </Pressable>
          </View>

          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>Exams</Text>
            {actionNote ? <Text style={styles.hint}>{actionNote}</Text> : null}
            {state.data.exams.length === 0 && <EmptyText>No exams yet.</EmptyText>}
            {state.data.exams.map((exam) => (
              <View key={exam.id} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{exam.name}</Text>
                  <Pill label={exam.results_published ? "Published" : exam.status} tone={exam.results_published ? "good" : "neutral"} />
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  {exam.start_date} – {exam.end_date} {exam.results_locked ? "· Locked" : ""}
                </Text>
                <View style={styles.actionRow}>
                  <Pressable
                    style={styles.linkButton}
                    onPress={() =>
                      void withSubmit(async () => {
                        const res = await generateAdmitCards(exam.id);
                        setActionNote(`Generated ${res.created} admit card(s) of ${res.total_students} student(s).`);
                      })
                    }
                  >
                    <Text style={styles.linkButtonText}>Generate admit cards</Text>
                  </Pressable>
                  {!exam.results_published && (
                    <Pressable
                      style={styles.linkButton}
                      onPress={() =>
                        void withSubmit(async () => {
                          await publishExamResults(exam.id);
                        })
                      }
                    >
                      <Text style={styles.linkButtonText}>Publish results</Text>
                    </Pressable>
                  )}
                  {exam.results_locked && (
                    <Pressable
                      style={styles.linkButton}
                      onPress={() =>
                        void withSubmit(async () => {
                          await unlockExamResults(exam.id);
                        })
                      }
                    >
                      <Text style={[styles.linkButtonText, styles.dangerText]}>Unlock results</Text>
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
  actionRow: { flexDirection: "row", flexWrap: "wrap", gap: 14, marginTop: 6 },
  linkButton: {},
  linkButtonText: { fontSize: 12, color: colors.primary, fontWeight: "600" },
  dangerText: { color: colors.danger },
});
