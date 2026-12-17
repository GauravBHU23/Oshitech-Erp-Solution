import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, createHomework, fetchMyClassrooms, fetchMyHomework, fetchMyTeachingAssignments, fetchSubjects } from "../../api/client";
import { localDate, validDate } from "../../dates";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  const [homework, classrooms, assignments, subjects] = await Promise.all([
    fetchMyHomework(),
    fetchMyClassrooms(),
    fetchMyTeachingAssignments(),
    fetchSubjects(),
  ]);
  return { homework, classrooms, assignments, subjects };
}

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function TeacherHomeworkScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [classroomId, setClassroomId] = useState<string | null>(null);
  const [subjectId, setSubjectId] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const subjectsForClassroom =
    state.status === "ready" && classroomId
      ? state.data.assignments.filter((a) => a.classroom === classroomId).map((a) => a.subject)
      : [];

  const submit = async () => {
    setFormError("");
    if (!classroomId || !subjectId || !title.trim() || !dueDate) {
      setFormError("Pick a classroom, subject, title and due date.");
      return;
    }
    const today = localDate();
    if (!validDate(dueDate) || dueDate < today) {
      setFormError("Enter a valid due date (YYYY-MM-DD) on or after today.");
      return;
    }
    setSubmitting(true);
    try {
      await createHomework({
        classroom: classroomId,
        subject: subjectId,
        title: title.trim(),
        description: description.trim(),
        assigned_on: today,
        due_date: dueDate,
      });
      setTitle("");
      setDescription("");
      setDueDate("");
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not create homework. Check the fields and try again." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title="Homework" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <View style={shellStyles.card}>
          <Text style={styles.formLabel}>Classroom</Text>
          <View style={styles.chipRow}>
            {state.data.classrooms.map((c) => (
              <Chip
                key={c.id}
                label={c.label}
                selected={classroomId === c.id}
                onPress={() => {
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
                  .filter((s) => subjectsForClassroom.includes(s.id))
                  .map((s) => (
                    <Chip key={s.id} label={s.name} selected={subjectId === s.id} onPress={() => setSubjectId(s.id)} />
                  ))}
              </View>
            </>
          )}

          <Text style={styles.formLabel}>Title</Text>
          <TextInput style={styles.input} placeholder="Homework title" placeholderTextColor={colors.textMuted} value={title} onChangeText={setTitle} />

          <Text style={styles.formLabel}>Description</Text>
          <TextInput
            style={[styles.input, styles.multiline]}
            placeholder="Instructions (optional)"
            placeholderTextColor={colors.textMuted}
            value={description}
            onChangeText={setDescription}
            multiline
          />

          <Text style={styles.formLabel}>Due date</Text>
          <TextInput style={styles.input} placeholder="YYYY-MM-DD" placeholderTextColor={colors.textMuted} value={dueDate} onChangeText={setDueDate} />

          {formError ? <Text style={styles.formError}>{formError}</Text> : null}
          <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
            <Text style={styles.submitButtonText}>{submitting ? "Creating…" : "Assign homework"}</Text>
          </Pressable>
        </View>
      )}

      <View style={shellStyles.card}>
        <Text style={styles.formLabel}>Recently assigned</Text>
        {state.status === "ready" && state.data.homework.length === 0 && <EmptyText>No homework assigned yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.homework.map((hw) => (
            <View key={hw.id} style={shellStyles.listRowStacked}>
              <Text style={shellStyles.listRowPrimary}>{hw.title}</Text>
              <Text style={shellStyles.listRowSecondary}>
                {hw.subject_name} · Due {hw.due_date}
              </Text>
            </View>
          ))}
      </View>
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
    marginBottom: 14,
  },
  multiline: { minHeight: 70, textAlignVertical: "top" },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
});
