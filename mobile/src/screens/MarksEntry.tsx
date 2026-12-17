import { useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../theme/colors";
import {
  ApiError,
  fetchAllClassrooms,
  fetchAllExams,
  fetchAllStudents,
  fetchMyClassrooms,
  fetchMyExams,
  fetchMyExamSchedule,
  fetchMyStudents,
  fetchMyTeachingAssignments,
  fetchSubjects,
  submitBulkResults,
} from "../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "./student/ScreenShell";

async function loadAll() {
  const [classrooms, subjects, exams, schedule, students] = await Promise.all([
    fetchAllClassrooms(),
    fetchSubjects(),
    fetchAllExams(),
    fetchMyExamSchedule(),
    fetchAllStudents(),
  ]);
  return { classrooms, assignments: null, subjects, exams, schedule, students };
}

async function loadAssigned() {
  const [classrooms, assignments, subjects, exams, schedule, students] = await Promise.all([
    fetchMyClassrooms(),
    fetchMyTeachingAssignments(),
    fetchSubjects(),
    fetchMyExams(),
    fetchMyExamSchedule(),
    fetchMyStudents(),
  ]);
  return { classrooms, assignments, subjects, exams, schedule, students };
}

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

type MarksData = Awaited<ReturnType<typeof loadAll | typeof loadAssigned>>;

export default function MarksEntry({ allClasses = false }: { allClasses?: boolean }) {
  const { state, refreshing, onRefresh } = useScreenData<MarksData>(allClasses ? loadAll : loadAssigned);
  const [classroomId, setClassroomId] = useState<string | null>(null);
  const [subjectId, setSubjectId] = useState<string | null>(null);
  const [examId, setExamId] = useState<string | null>(null);
  const [marks, setMarks] = useState<Record<string, string>>({});
  const [absent, setAbsent] = useState<Record<string, boolean>>({});
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [savedCount, setSavedCount] = useState<number | null>(null);

  const subjectsForClassroom =
    state.status === "ready" && classroomId
      ? state.data.assignments?.filter((a) => a.classroom === classroomId).map((a) => a.subject) ?? null
      : [];

  const scheduleEntry = useMemo(() => {
    if (state.status !== "ready" || !examId || !subjectId) return null;
    return state.data.schedule.find((s) => s.exam === examId && s.subject === subjectId) ?? null;
  }, [state, examId, subjectId]);

  const classroomStudents = useMemo(() => {
    if (state.status !== "ready" || !classroomId) return [];
    return state.data.students.filter((s) => s.classroom === classroomId);
  }, [state, classroomId]);

  const resetDraft = () => {
    setMarks({});
    setAbsent({});
    setSavedCount(null);
    setFormError("");
  };

  const submit = async () => {
    setFormError("");
    setSavedCount(null);
    if (!examId || !subjectId || classroomStudents.length === 0) {
      setFormError("Pick an exam, subject and classroom with students first.");
      return;
    }
    const invalid = classroomStudents.some(({ id }) => {
      if (absent[id]) return false;
      const value = marks[id]?.trim() ?? "";
      return !/^\d+(\.\d+)?$/.test(value) || !Number.isFinite(Number(value))
        || (scheduleEntry && Number(value) > Number(scheduleEntry.max_marks));
    });
    if (invalid) {
      setFormError("Enter marks within the allowed range for each student or mark them absent.");
      return;
    }
    setSubmitting(true);
    try {
      const result = await submitBulkResults({
        exam: examId,
        subject: subjectId,
        entries: classroomStudents.map((s) => ({
          student: s.id,
          marks_obtained: absent[s.id] ? null : Number(marks[s.id]),
          is_absent: !!absent[s.id],
        })),
      });
      setSavedCount(result.saved);
    } catch (err) {
      setFormError(
        err instanceof ApiError ? "Could not save marks. Check the exam schedule and marks entered." : "Check your connection and try again."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title={allClasses ? "Bulk Marks Entry" : "Marks Entry"} state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>Exam</Text>
            <View style={styles.chipRow}>
              {state.data.exams.length === 0 ? (
                <EmptyText>No exams available.</EmptyText>
              ) : (
                state.data.exams.map((exam) => (
                  <Chip key={exam.id} label={exam.name} selected={examId === exam.id} onPress={() => {
                    if (submitting || exam.id === examId) return;
                    resetDraft();
                    setExamId(exam.id);
                  }} />
                ))
              )}
            </View>

            <Text style={styles.formLabel}>Classroom</Text>
            <View style={styles.chipRow}>
              {state.data.classrooms.map((c) => (
                <Chip
                  key={c.id}
                  label={c.label}
                  selected={classroomId === c.id}
                  onPress={() => {
                    if (submitting || c.id === classroomId) return;
                    resetDraft();
                    setClassroomId(c.id);
                    setSubjectId(null);
                  }}
                />
              ))}
            </View>

            {classroomId && (
              <>
                <Text style={styles.formLabel}>Subject</Text>
                <View style={styles.chipRow}>
                  {state.data.subjects
                    .filter((s) => subjectsForClassroom === null || subjectsForClassroom.includes(s.id))
                    .map((s) => (
                      <Chip key={s.id} label={s.name} selected={subjectId === s.id} onPress={() => {
                        if (submitting || subjectId === s.id) return;
                        resetDraft();
                        setSubjectId(s.id);
                      }} />
                    ))}
                </View>
              </>
            )}

            {examId && subjectId && !scheduleEntry && (
              <Text style={styles.formError}>No exam schedule found for this exam/subject yet — marks may be rejected until one is set.</Text>
            )}
            {scheduleEntry && <Text style={styles.hint}>Max marks: {scheduleEntry.max_marks} · Pass marks: {scheduleEntry.pass_marks}</Text>}
          </View>

          {classroomId && subjectId && examId && (
            <View style={shellStyles.card}>
              <Text style={styles.formLabel}>Students ({classroomStudents.length})</Text>
              {classroomStudents.map((student) => (
                <View key={student.id} style={styles.studentRow}>
                  <Text style={shellStyles.listRowPrimary}>
                    {student.user.first_name} {student.user.last_name}
                  </Text>
                  <View style={styles.marksRow}>
                    <TextInput
                      style={[styles.input, styles.marksInput, absent[student.id] && styles.inputDisabled]}
                      placeholder="Marks"
                      placeholderTextColor={colors.textMuted}
                      keyboardType="numeric"
                      value={marks[student.id] ?? ""}
                      editable={!submitting && !absent[student.id]}
                      onChangeText={(v) => {
                        setSavedCount(null);
                        setMarks((prev) => ({ ...prev, [student.id]: v }));
                      }}
                    />
                    <Chip
                      label="Absent"
                      selected={!!absent[student.id]}
                      onPress={() => {
                        if (submitting) return;
                        setSavedCount(null);
                        setAbsent((prev) => ({ ...prev, [student.id]: !prev[student.id] }));
                      }}
                    />
                  </View>
                </View>
              ))}

              {formError ? <Text style={styles.formError}>{formError}</Text> : null}
              {savedCount !== null ? <Text style={styles.formSuccess}>Saved marks for {savedCount} student(s).</Text> : null}
              <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
                <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Save marks"}</Text>
              </Pressable>
            </View>
          )}
        </>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 8 },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
  hint: { fontSize: 12, color: colors.textMuted },
  input: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 8,
    fontSize: 14,
    color: colors.text,
    backgroundColor: colors.background,
  },
  inputDisabled: { opacity: 0.5 },
  marksInput: { flex: 1 },
  marksRow: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: 6 },
  studentRow: { marginBottom: 12 },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  formSuccess: { fontSize: 12, color: colors.text, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
});
