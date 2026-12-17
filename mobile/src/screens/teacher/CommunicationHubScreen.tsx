import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, fetchCommunicationHub, markCommunicationRead, sendCommunication } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

/** Shared by Teacher, School Admin and Parent navigators — teachers are
 * server-side restricted to audience="parents" (403 otherwise), so this
 * component always offers "parents" and lets admin additionally pick
 * teachers/all. Parents can only read (backend 403s a parent's POST), so the
 * send form is hidden entirely when readOnly is set. */
export default function CommunicationHubScreen({ canTargetAll = false, readOnly = false }: { canTargetAll?: boolean; readOnly?: boolean }) {
  const { state, refreshing, onRefresh, reload } = useScreenData(fetchCommunicationHub);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [audience, setAudience] = useState<"parents" | "teachers" | "all">("parents");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const submit = async () => {
    setFormError("");
    if (!title.trim() || !body.trim()) {
      setFormError("Title and message are required.");
      return;
    }
    setSubmitting(true);
    try {
      await sendCommunication({ title: title.trim(), body: body.trim(), audience });
      setTitle("");
      setBody("");
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not send. Check the fields." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const markRead = async (id: string) => {
    try {
      await markCommunicationRead(id);
      await reload();
    } catch {
      // best-effort — not worth surfacing a form error for a read-receipt
    }
  };

  return (
    <ScreenShell title="Communication Hub" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {!readOnly && (
      <View style={shellStyles.card}>
        <Text style={styles.formLabel}>Send a message</Text>
        <TextInput style={styles.input} placeholder="Title" placeholderTextColor={colors.textMuted} value={title} onChangeText={setTitle} />
        <TextInput style={[styles.input, styles.multiline]} placeholder="Message" placeholderTextColor={colors.textMuted} value={body} onChangeText={setBody} multiline />
        {canTargetAll && (
          <View style={styles.chipRow}>
            {(["parents", "teachers", "all"] as const).map((a) => (
              <Pressable key={a} style={[styles.chip, audience === a && styles.chipSelected]} onPress={() => setAudience(a)}>
                <Text style={[styles.chipText, audience === a && styles.chipTextSelected]}>{a}</Text>
              </Pressable>
            ))}
          </View>
        )}
        {formError ? <Text style={styles.formError}>{formError}</Text> : null}
        <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
          <Text style={styles.submitButtonText}>{submitting ? "Sending…" : `Send to ${audience === "all" ? "everyone" : audience}`}</Text>
        </Pressable>
      </View>
      )}

      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.items.length === 0 && <EmptyText>No messages yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.items.map((msg) => (
            <Pressable key={msg.id} onPress={() => !msg.is_read && void markRead(msg.id)}>
              <View style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{msg.title}</Text>
                  {!msg.is_read && <Pill label="New" tone="neutral" />}
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  {msg.sender_name} · {msg.publish_at}
                </Text>
                <Text style={shellStyles.listRowDescription}>{msg.body}</Text>
              </View>
            </Pressable>
          ))}
      </View>
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 8 },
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
  multiline: { minHeight: 70, textAlignVertical: "top" },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
});
