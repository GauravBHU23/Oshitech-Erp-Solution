import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { validDate } from "../../dates";
import { ApiError, createLeaveRequest, fetchMyLeaveRequests } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

function statusTone(status: string): "good" | "bad" | "neutral" {
  if (status === "approved") return "good";
  if (status === "rejected") return "bad";
  return "neutral";
}

/** YYYY-MM-DD, the shape the backend's date_type fields parse directly. */
const DATE_PLACEHOLDER = "YYYY-MM-DD";

export default function StudentLeaveScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(fetchMyLeaveRequests);
  const [fromDate, setFromDate] = useState("");
  const [toDate, setToDate] = useState("");
  const [reason, setReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const submit = async () => {
    setFormError("");
    if (!fromDate || !toDate || !reason.trim()) {
      setFormError("Fill in both dates and a reason.");
      return;
    }
    if (!validDate(fromDate) || !validDate(toDate) || fromDate > toDate) {
      setFormError("Enter valid dates (YYYY-MM-DD) with the end on or after the start.");
      return;
    }
    setSubmitting(true);
    try {
      await createLeaveRequest({ from_date: fromDate, to_date: toDate, reason: reason.trim() });
      setFromDate("");
      setToDate("");
      setReason("");
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not submit your application. Check the dates and try again." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title="Leave Applications" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        <Text style={styles.formLabel}>New application</Text>
        <TextInput style={styles.input} placeholder={`From (${DATE_PLACEHOLDER})`} placeholderTextColor={colors.textMuted} value={fromDate} onChangeText={setFromDate} />
        <TextInput style={styles.input} placeholder={`To (${DATE_PLACEHOLDER})`} placeholderTextColor={colors.textMuted} value={toDate} onChangeText={setToDate} />
        <TextInput
          style={[styles.input, styles.reasonInput]}
          placeholder="Reason"
          placeholderTextColor={colors.textMuted}
          value={reason}
          onChangeText={setReason}
          multiline
        />
        {formError ? <Text style={styles.formError}>{formError}</Text> : null}
        <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
          <Text style={styles.submitButtonText}>{submitting ? "Submitting…" : "Submit application"}</Text>
        </Pressable>
      </View>

      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No leave applications yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((leave) => (
            <View key={leave.id} style={shellStyles.listRowStacked}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>
                  {leave.from_date} – {leave.to_date}
                </Text>
                <Pill label={leave.status} tone={statusTone(leave.status)} />
              </View>
              {leave.reason ? <Text style={shellStyles.listRowSecondary}>{leave.reason}</Text> : null}
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text },
  input: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: colors.text,
    backgroundColor: colors.background,
  },
  reasonInput: { minHeight: 70, textAlignVertical: "top" },
  formError: { fontSize: 12, color: colors.danger },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
});
