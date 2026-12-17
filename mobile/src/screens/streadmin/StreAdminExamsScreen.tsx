import { useState } from "react";
import { Pressable, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, createStreExam, fetchStreExams, generateStreAdmitCards, updateStreExam } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  return fetchStreExams();
}

export default function StreAdminExamsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [title, setTitle] = useState("");
  const [code, setCode] = useState("");
  const [examDate, setExamDate] = useState("");
  const [lastDate, setLastDate] = useState("");
  const [fee, setFee] = useState("");
  const [venue, setVenue] = useState("");
  const [registrationOpen, setRegistrationOpen] = useState(true);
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
    <ScreenShell title="STRE Exams" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>New exam</Text>
            <TextInput style={styles.input} placeholder="Title (optional)" placeholderTextColor={colors.textMuted} value={title} onChangeText={setTitle} />
            <TextInput style={styles.input} placeholder="Code, e.g. STRE26" placeholderTextColor={colors.textMuted} value={code} onChangeText={setCode} autoCapitalize="characters" />
            <TextInput style={styles.input} placeholder="Exam date (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={examDate} onChangeText={setExamDate} />
            <TextInput style={styles.input} placeholder="Last date to register (YYYY-MM-DD)" placeholderTextColor={colors.textMuted} value={lastDate} onChangeText={setLastDate} />
            <TextInput style={styles.input} placeholder="Fee (₹)" placeholderTextColor={colors.textMuted} value={fee} onChangeText={setFee} keyboardType="numeric" />
            <TextInput style={styles.input} placeholder="Venue" placeholderTextColor={colors.textMuted} value={venue} onChangeText={setVenue} />
            <View style={styles.switchRow}>
              <Text style={styles.switchLabel}>Registration open</Text>
              <Switch value={registrationOpen} onValueChange={setRegistrationOpen} />
            </View>
            {formError ? <Text style={styles.formError}>{formError}</Text> : null}
            <Pressable
              style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
              disabled={submitting}
              onPress={() =>
                void withAction(async () => {
                  if (!code.trim() || !examDate || !lastDate) throw new ApiError(400, {});
                  await createStreExam({
                    title: title.trim() || undefined,
                    code: code.trim(),
                    exam_date: examDate,
                    last_date: lastDate,
                    fee: fee.trim() || undefined,
                    venue: venue.trim() || undefined,
                    registration_open: registrationOpen,
                  });
                  setTitle("");
                  setCode("");
                  setExamDate("");
                  setLastDate("");
                  setFee("");
                  setVenue("");
                })
              }
            >
              <Text style={styles.submitButtonText}>{submitting ? "Saving…" : "Create exam"}</Text>
            </Pressable>
          </View>

          <View style={shellStyles.card}>
            {actionNote ? <Text style={styles.hint}>{actionNote}</Text> : null}
            {state.data.length === 0 && <EmptyText>No exams yet.</EmptyText>}
            {state.data.map((exam) => (
              <View key={exam.id} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{exam.label}</Text>
                  <Pill label={exam.registration_open ? "Open" : "Closed"} tone={exam.registration_open ? "good" : "neutral"} />
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  Exam {exam.exam_date} · Last date {exam.last_date} · {exam.registration_count} registered
                </Text>
                <View style={styles.actionRow}>
                  <Pressable
                    style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                    onPress={() =>
                      void withAction(async () => {
                        await updateStreExam(exam.id, { registration_open: !exam.registration_open });
                        setActionNote(`${exam.label} registration is now ${!exam.registration_open ? "open" : "closed"}.`);
                      })
                    }
                  >
                    <Text style={styles.linkButtonText}>{exam.registration_open ? "Close registration" : "Open registration"}</Text>
                  </Pressable>
                  <Pressable
                    style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                    onPress={() =>
                      void withAction(async () => {
                        const res = await generateStreAdmitCards(exam.id);
                        setActionNote(res.detail);
                      })
                    }
                  >
                    <Text style={styles.linkButtonText}>Generate admit cards</Text>
                  </Pressable>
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
  switchRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 10 },
  switchLabel: { fontSize: 13, color: colors.text, fontWeight: "600" },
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
  linkButtonText: { fontSize: 12, color: colors.primary, fontWeight: "600" },
});
