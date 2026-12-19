import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import {
  ApiError,
  createScheduledReport,
  deleteScheduledReport,
  fetchScheduledReports,
  updateScheduledReport,
} from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

const REPORT_TYPES = ["attendance", "fees", "results"] as const;
const FREQUENCIES = ["daily", "weekly", "monthly"] as const;

export default function AdminScheduledReportsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(fetchScheduledReports);
  const [reportType, setReportType] = useState<(typeof REPORT_TYPES)[number]>("attendance");
  const [frequency, setFrequency] = useState<(typeof FREQUENCIES)[number]>("weekly");
  const [email, setEmail] = useState("");
  const [nextRunAt, setNextRunAt] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const submit = async () => {
    setFormError("");
    if (!email.trim() || !nextRunAt.trim()) {
      setFormError("Enter the recipient email and next run time.");
      return;
    }
    const iso = new Date(nextRunAt).toISOString();
    if (isNaN(new Date(nextRunAt).getTime())) {
      setFormError("Enter the next run time as YYYY-MM-DD HH:MM, e.g. 2026-12-25 09:00.");
      return;
    }
    setSubmitting(true);
    try {
      await createScheduledReport({ report_type: reportType, frequency, recipient_email: email.trim(), next_run_at: iso });
      setEmail("");
      setNextRunAt("");
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not schedule that report. Check the fields." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const toggleActive = async (id: string, isActive: boolean) => {
    setBusyId(id);
    try {
      await updateScheduledReport(id, { is_active: !isActive });
      await reload();
    } catch {
      // best-effort — list still reflects the previous state on next refresh
    } finally {
      setBusyId(null);
    }
  };

  const remove = async (id: string) => {
    setBusyId(id);
    try {
      await deleteScheduledReport(id);
      await reload();
    } catch {
      // best-effort
    } finally {
      setBusyId(null);
    }
  };

  return (
    <ScreenShell title="Scheduled Reports" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>New scheduled report</Text>

            <Text style={styles.subLabel}>Report type</Text>
            <View style={styles.chipRow}>
              {REPORT_TYPES.map((t) => (
                <Pressable key={t} style={[styles.chip, reportType === t && styles.chipSelected]} onPress={() => setReportType(t)}>
                  <Text style={[styles.chipText, reportType === t && styles.chipTextSelected]}>{t}</Text>
                </Pressable>
              ))}
            </View>

            <Text style={styles.subLabel}>Frequency</Text>
            <View style={styles.chipRow}>
              {FREQUENCIES.map((f) => (
                <Pressable key={f} style={[styles.chip, frequency === f && styles.chipSelected]} onPress={() => setFrequency(f)}>
                  <Text style={[styles.chipText, frequency === f && styles.chipTextSelected]}>{f}</Text>
                </Pressable>
              ))}
            </View>

            <TextInput style={styles.input} placeholder="Recipient email" placeholderTextColor={colors.textMuted} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" />
            <TextInput style={styles.input} placeholder="Next run date and time, e.g. 2026-12-25 09:00" placeholderTextColor={colors.textMuted} value={nextRunAt} onChangeText={setNextRunAt} />
            {nextRunAt.trim() ? (
              <Text style={isNaN(new Date(nextRunAt).getTime()) ? styles.formError : styles.datePreview}>
                {isNaN(new Date(nextRunAt).getTime())
                  ? "Not a valid date and time yet — keep typing in the format shown above."
                  : `Will run: ${new Date(nextRunAt).toLocaleString()}`}
              </Text>
            ) : null}

            {formError ? <Text style={styles.formError}>{formError}</Text> : null}
            <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
              <Text style={styles.submitButtonText}>{submitting ? "Scheduling…" : "Schedule report"}</Text>
            </Pressable>
          </View>

          <View style={shellStyles.card}>
            {state.data.length === 0 && <EmptyText>No scheduled reports yet.</EmptyText>}
            {state.data.map((report) => (
              <View key={report.id} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>
                    {report.report_type} · {report.frequency}
                  </Text>
                  <Pill label={report.is_active ? "active" : "paused"} tone={report.is_active ? "good" : "neutral"} />
                </View>
                <Text style={shellStyles.listRowSecondary}>{report.recipient_email}</Text>
                <Text style={shellStyles.listRowSecondary}>Next run: {new Date(report.next_run_at).toLocaleString()}</Text>
                {report.last_run_at && (
                  <Text style={shellStyles.listRowSecondary}>
                    Last run: {new Date(report.last_run_at).toLocaleString()} ({report.last_status})
                  </Text>
                )}
                {report.last_error ? <Text style={styles.errorText}>{report.last_error}</Text> : null}
                <View style={styles.actionRow}>
                  <Pressable
                    style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                    disabled={busyId === report.id}
                    onPress={() => void toggleActive(report.id, report.is_active)}
                  >
                    <Text style={styles.actionChipText}>{report.is_active ? "Pause" : "Resume"}</Text>
                  </Pressable>
                  <Pressable
                    style={({ pressed }) => [styles.removeChip, pressed && styles.removeChipPressed]}
                    disabled={busyId === report.id}
                    onPress={() => void remove(report.id)}
                  >
                    <Text style={styles.removeChipText}>Delete</Text>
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
  subLabel: { fontSize: 12, fontWeight: "600", color: colors.textMuted, marginBottom: 6 },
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
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600", textTransform: "capitalize" },
  chipTextSelected: { color: colors.primaryText },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  datePreview: { fontSize: 12, color: colors.textMuted, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
  errorText: { fontSize: 11, color: colors.danger },
  actionRow: { flexDirection: "row", gap: 8, marginTop: 4 },
  actionChip: { backgroundColor: colors.infoBg, borderRadius: 8, paddingVertical: 7, paddingHorizontal: 12 },
  actionChipPressed: { opacity: 0.7 },
  actionChipText: { fontSize: 12, color: colors.primary, fontWeight: "600" },
  removeChip: { backgroundColor: colors.dangerBg, borderRadius: 8, paddingVertical: 7, paddingHorizontal: 12 },
  removeChipPressed: { opacity: 0.7 },
  removeChipText: { fontSize: 12, color: colors.danger, fontWeight: "600" },
});
