import { useCallback, useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { localDate, validDate } from "../../dates";
import { ApiError, fetchClassAttendance, fetchAllClassrooms, fetchAllStudents, markAttendanceForClassroom } from "../../api/client";
import { ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

type Status = "present" | "absent" | "late" | "leave";
const STATUSES: Status[] = ["present", "absent", "late", "leave"];

async function load() {
  const [classrooms, students] = await Promise.all([fetchAllClassrooms(), fetchAllStudents()]);
  return { classrooms, students };
}

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function AdminAttendanceScreen() {
  const { state, refreshing, onRefresh } = useScreenData(load);
  const [classroomId, setClassroomId] = useState<string | null>(null);
  const [date, setDate] = useState(localDate);
  const [statuses, setStatuses] = useState<Record<string, Status>>({});
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [savedCount, setSavedCount] = useState<number | null>(null);

  const classroomStudents = useMemo(() => {
    if (state.status !== "ready" || !classroomId) return [];
    return state.data.students.filter((s) => s.classroom === classroomId);
  }, [state, classroomId]);

  const loadAttendance = useCallback(
    () => classroomId && validDate(date) ? fetchClassAttendance(classroomId, date) : Promise.resolve([]),
    [classroomId, date],
  );
  const { state: attendance, reload } = useScreenData(loadAttendance);
  const saved = useMemo(() => new Map(
    attendance.status === "ready" ? attendance.data.map(row => [row.student, row]) : [],
  ), [attendance]);

  const setStatus = (studentId: string, status: Status) => {
    if (submitting || attendance.status !== "ready") return;
    setSavedCount(null);
    setStatuses((prev) => ({ ...prev, [studentId]: status }));
  };

  const resetDraft = () => {
    setStatuses({});
    setSavedCount(null);
    setFormError("");
  };

  const submit = async () => {
    setFormError("");
    setSavedCount(null);
    if (!classroomId || classroomStudents.length === 0) {
      setFormError("Pick a classroom with students first.");
      return;
    }
    if (!validDate(date)) {
      setFormError("Enter a valid attendance date (YYYY-MM-DD).");
      return;
    }
    if (attendance.status !== "ready") return;
    const entries = classroomStudents.flatMap(student => {
      const previous = saved.get(student.id);
      const status = statuses[student.id] ?? (previous?.status as Status | undefined) ?? "present";
      if (previous?.status === status) return [];
      return [{ student: student.id, status, ...(previous && { remarks: previous.remarks }) }];
    });
    if (!entries.length) {
      setFormError("No attendance changes to save.");
      return;
    }
    setSubmitting(true);
    try {
      const result = await markAttendanceForClassroom({
        classroom: classroomId,
        date,
        entries,
      });
      setStatuses({});
      await reload();
      setSavedCount(result.saved);
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not save attendance. Check the date and try again." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title="Attendance" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>Classroom</Text>
            <View style={styles.chipRow}>
              {state.data.classrooms.map((c) => (
                <Chip key={c.id} label={c.label} selected={classroomId === c.id} onPress={() => {
                  if (submitting || classroomId === c.id) return;
                  resetDraft();
                  setClassroomId(c.id);
                }} />
              ))}
            </View>

            <Text style={styles.formLabel}>Date</Text>
            <TextInput style={styles.input} placeholder="YYYY-MM-DD" placeholderTextColor={colors.textMuted}
              value={date} editable={!submitting} onChangeText={(next) => {
                if (date !== next) resetDraft();
                setDate(next);
              }} />
          </View>

          {classroomId && (
            <View style={shellStyles.card}>
              <Text style={styles.formLabel}>Students ({classroomStudents.length})</Text>
              {classroomStudents.map((student) => (
                <View key={student.id} style={styles.studentRow}>
                  <Text style={shellStyles.listRowPrimary}>
                    {student.user.first_name} {student.user.last_name}
                  </Text>
                  <View style={styles.chipRow}>
                    {STATUSES.map((status) => (
                      <Chip
                        key={status}
                        label={status}
                        selected={attendance.status === "ready" && (statuses[student.id] ?? saved.get(student.id)?.status ?? "present") === status}
                        onPress={() => setStatus(student.id, status)}
                      />
                    ))}
                  </View>
                </View>
              ))}

              {attendance.status === "loading" && <Text>Loading attendance...</Text>}
              {attendance.status === "error" && (
                <Pressable onPress={reload}><Text style={styles.formError}>Attendance unavailable. Tap to retry.</Text></Pressable>
              )}
              {formError ? <Text style={styles.formError}>{formError}</Text> : null}
              {savedCount !== null ? <Text style={styles.formSuccess}>Saved attendance for {savedCount} student(s).</Text> : null}
              <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting || attendance.status !== "ready"}>
                <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Save attendance"}</Text>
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
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600", textTransform: "capitalize" },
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
    marginBottom: 14,
  },
  studentRow: { marginBottom: 12 },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  formSuccess: { fontSize: 12, color: colors.text, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
});
