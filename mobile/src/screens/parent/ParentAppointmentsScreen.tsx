import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import {
  ApiError,
  AppointmentRow,
  cancelAppointment,
  createAppointment,
  fetchMyAppointments,
  fetchMyChildrenTeachers,
} from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

function statusTone(status: string): "good" | "bad" | "neutral" {
  if (status === "approved") return "good";
  if (status === "cancelled" || status === "rejected") return "bad";
  return "neutral";
}

async function load() {
  const [appointments, teachers] = await Promise.all([fetchMyAppointments(), fetchMyChildrenTeachers()]);
  return { appointments, teachers };
}

export default function ParentAppointmentsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [teacherId, setTeacherId] = useState<string | null>(null);
  const [mode, setMode] = useState<"offline" | "online">("offline");
  const [starts, setStarts] = useState("");
  const [ends, setEnds] = useState("");
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const submit = async () => {
    setFormError("");
    if (!teacherId || !starts || !ends) {
      setFormError("Choose a teacher and both times.");
      return;
    }
    const startsIso = new Date(starts).toISOString();
    const endsIso = new Date(ends).toISOString();
    if (isNaN(new Date(starts).getTime()) || isNaN(new Date(ends).getTime())) {
      setFormError("Use the format YYYY-MM-DD HH:MM for both times.");
      return;
    }
    setSubmitting(true);
    try {
      await createAppointment({ teacher: teacherId, starts_at: startsIso, ends_at: endsIso, mode, note: note.trim() });
      setTeacherId(null);
      setStarts("");
      setEnds("");
      setNote("");
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not send that request. Check the fields." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const cancel = async (id: string) => {
    try {
      await cancelAppointment(id);
      await reload();
    } catch {
      // best-effort — list will simply still show it as requested/approved on next pull-to-refresh
    }
  };

  return (
    <ScreenShell title="Parent-Teacher Meetings" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>Request a meeting</Text>
            {state.data.teachers.length === 0 ? (
              <EmptyText>No teachers are assigned to your children&apos;s classes yet.</EmptyText>
            ) : (
              <View style={styles.chipRow}>
                {state.data.teachers.map((teacher) => (
                  <Pressable
                    key={teacher.id}
                    style={[styles.chip, teacherId === teacher.id && styles.chipSelected]}
                    onPress={() => setTeacherId(teacher.id)}
                  >
                    <Text style={[styles.chipText, teacherId === teacher.id && styles.chipTextSelected]}>{teacher.name}</Text>
                  </Pressable>
                ))}
              </View>
            )}
            <View style={styles.chipRow}>
              {(["offline", "online"] as const).map((m) => (
                <Pressable key={m} style={[styles.chip, mode === m && styles.chipSelected]} onPress={() => setMode(m)}>
                  <Text style={[styles.chipText, mode === m && styles.chipTextSelected]}>{m === "offline" ? "In school" : "Online"}</Text>
                </Pressable>
              ))}
            </View>
            <TextInput
              style={styles.input}
              placeholder="Starts (YYYY-MM-DD HH:MM)"
              placeholderTextColor={colors.textMuted}
              value={starts}
              onChangeText={setStarts}
            />
            <TextInput
              style={styles.input}
              placeholder="Ends (YYYY-MM-DD HH:MM)"
              placeholderTextColor={colors.textMuted}
              value={ends}
              onChangeText={setEnds}
            />
            <TextInput
              style={[styles.input, styles.multiline]}
              placeholder="Note (optional)"
              placeholderTextColor={colors.textMuted}
              value={note}
              onChangeText={setNote}
              multiline
            />
            {formError ? <Text style={styles.formError}>{formError}</Text> : null}
            <Pressable
              style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
              disabled={submitting}
              onPress={() => void submit()}
            >
              <Text style={styles.submitButtonText}>{submitting ? "Sending…" : "Send request"}</Text>
            </Pressable>
          </View>

          <View style={shellStyles.card}>
            {state.data.appointments.length === 0 && <EmptyText>No appointment history yet.</EmptyText>}
            {state.data.appointments.map((item: AppointmentRow) => (
              <View key={item.id} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{item.teacher_name || "Teacher"}</Text>
                  <Pill label={item.status} tone={statusTone(item.status)} />
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  {new Date(item.starts_at).toLocaleString()} – {new Date(item.ends_at).toLocaleTimeString()} · {item.mode === "online" ? "Online" : "In school"}
                </Text>
                {item.note ? <Text style={shellStyles.listRowSecondary}>{item.note}</Text> : null}
                {item.response_note ? <Text style={shellStyles.listRowSecondary}>Response: {item.response_note}</Text> : null}
                {!["cancelled", "rejected"].includes(item.status) && (
                  <Pressable style={({ pressed }) => [styles.cancelChip, pressed && styles.cancelChipPressed]} onPress={() => void cancel(item.id)}>
                    <Text style={styles.cancelChipText}>Cancel</Text>
                  </Pressable>
                )}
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
  multiline: { minHeight: 60, textAlignVertical: "top" },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
  cancelChip: { marginTop: 8, alignSelf: "flex-start", backgroundColor: colors.dangerBg, borderRadius: 8, paddingVertical: 7, paddingHorizontal: 12 },
  cancelChipPressed: { opacity: 0.7 },
  cancelChipText: { fontSize: 12, color: colors.danger, fontWeight: "600" },
});
