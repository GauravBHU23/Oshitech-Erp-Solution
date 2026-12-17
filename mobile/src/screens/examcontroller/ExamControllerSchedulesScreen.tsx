import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, createExamSchedule, fetchAllExams, fetchMyExamSchedule, fetchSubjects } from "../../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  const [exams, subjects, schedule] = await Promise.all([fetchAllExams(), fetchSubjects(), fetchMyExamSchedule()]);
  return { exams, subjects, schedule };
}

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function ExamControllerSchedulesScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [examId, setExamId] = useState<string | null>(null);
  const [subjectId, setSubjectId] = useState<string | null>(null);
  const [date, setDate] = useState("");
  const [startTime, setStartTime] = useState("");
  const [endTime, setEndTime] = useState("");
  const [maxMarks, setMaxMarks] = useState("100");
  const [passMarks, setPassMarks] = useState("33");
  const [venue, setVenue] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const submit = async () => {
    setFormError("");
    if (!examId || !subjectId || !date || !startTime || !endTime) {
      setFormError("Exam, subject, date and time are required.");
      return;
    }
    setSubmitting(true);
    try {
      await createExamSchedule({
        exam: examId,
        subject: subjectId,
        date,
        start_time: startTime,
        end_time: endTime,
        max_marks: Number(maxMarks) || 100,
        pass_marks: Number(passMarks) || 33,
        venue: venue.trim(),
      });
      setDate("");
      setStartTime("");
      setEndTime("");
      setVenue("");
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not save. Check the exam isn't locked and the times are valid." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const examNameById = state.status === "ready" ? new Map(state.data.exams.map((e) => [e.id, e.name])) : new Map<string, string>();
  const subjectNameById = state.status === "ready" ? new Map(state.data.subjects.map((s) => [s.id, s.name])) : new Map<string, string>();

  return (
    <ScreenShell title="Exam Schedules" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>Add schedule</Text>
            <View style={styles.chipRow}>
              {state.data.exams.map((e) => (
                <Chip key={e.id} label={e.name} selected={examId === e.id} onPress={() => setExamId(e.id)} />
              ))}
            </View>
            <View style={styles.chipRow}>
              {state.data.subjects.map((s) => (
                <Chip key={s.id} label={s.name} selected={subjectId === s.id} onPress={() => setSubjectId(s.id)} />
              ))}
            </View>
            <TextInput style={styles.input} placeholder="Date (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={date} onChangeText={setDate} />
            <TextInput style={styles.input} placeholder="Start time (HH:MM)" placeholderTextColor={colors.textMuted} value={startTime} onChangeText={setStartTime} />
            <TextInput style={styles.input} placeholder="End time (HH:MM)" placeholderTextColor={colors.textMuted} value={endTime} onChangeText={setEndTime} />
            <TextInput style={styles.input} placeholder="Max marks" placeholderTextColor={colors.textMuted} value={maxMarks} onChangeText={setMaxMarks} keyboardType="numeric" />
            <TextInput style={styles.input} placeholder="Pass marks" placeholderTextColor={colors.textMuted} value={passMarks} onChangeText={setPassMarks} keyboardType="numeric" />
            <TextInput style={styles.input} placeholder="Venue (optional)" placeholderTextColor={colors.textMuted} value={venue} onChangeText={setVenue} />
            {formError ? <Text style={styles.formError}>{formError}</Text> : null}
            <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
              <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Add schedule"}</Text>
            </Pressable>
          </View>

          <View style={shellStyles.card}>
            {state.data.schedule.length === 0 && <EmptyText>No schedules yet.</EmptyText>}
            {state.data.schedule.map((row) => (
              <View key={row.id} style={shellStyles.listRowStacked}>
                <Text style={shellStyles.listRowPrimary}>
                  {examNameById.get(row.exam) ?? "Exam"} — {subjectNameById.get(row.subject) ?? "Subject"}
                </Text>
                <Text style={shellStyles.listRowSecondary}>
                  {row.date} · {row.start_time}–{row.end_time} · Max {row.max_marks} / Pass {row.pass_marks}
                </Text>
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
});
