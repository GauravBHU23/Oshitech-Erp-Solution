import { useState } from "react";
import { Pressable, StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, createStreNotice, deleteStreNotice, fetchStreNotices } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  return fetchStreNotices();
}

export default function StreAdminNoticesScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [isPinned, setIsPinned] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [formError, setFormError] = useState("");

  return (
    <ScreenShell title="Notices" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>New notice</Text>
            <TextInput style={styles.input} placeholder="Title" placeholderTextColor={colors.textMuted} value={title} onChangeText={setTitle} />
            <TextInput
              style={[styles.input, styles.textArea]}
              placeholder="Notice body"
              placeholderTextColor={colors.textMuted}
              value={body}
              onChangeText={setBody}
              multiline
            />
            <View style={styles.switchRow}>
              <Text style={styles.switchLabel}>Pin to top</Text>
              <Switch value={isPinned} onValueChange={setIsPinned} />
            </View>
            {formError ? <Text style={styles.formError}>{formError}</Text> : null}
            <Pressable
              style={[styles.submitButton, submitting && styles.submitButtonDisabled]}
              disabled={submitting}
              onPress={() =>
                void (async () => {
                  setFormError("");
                  if (!title.trim()) {
                    setFormError("Enter a title.");
                    return;
                  }
                  setSubmitting(true);
                  try {
                    await createStreNotice({ title: title.trim(), body: body.trim(), is_pinned: isPinned });
                    setTitle("");
                    setBody("");
                    setIsPinned(false);
                    await reload();
                  } catch (err) {
                    setFormError(err instanceof ApiError ? "Could not create the notice." : "Check your connection and try again.");
                  } finally {
                    setSubmitting(false);
                  }
                })()
              }
            >
              <Text style={styles.submitButtonText}>{submitting ? "Posting…" : "Post notice"}</Text>
            </Pressable>
          </View>

          <View style={shellStyles.card}>
            {state.data.length === 0 && <EmptyText>No notices yet.</EmptyText>}
            {state.data.map((notice) => (
              <View key={notice.id} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{notice.title}</Text>
                  {notice.is_pinned ? <Pill label="Pinned" tone="good" /> : null}
                </View>
                {notice.body ? <Text style={shellStyles.listRowDescription}>{notice.body}</Text> : null}
                <Text style={shellStyles.listRowSecondary}>Published {notice.publish_on}{notice.expires_on ? ` – ${notice.expires_on}` : ""}</Text>
                <View style={styles.actionRow}>
                  <Pressable
                    style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                    disabled={deletingId === notice.id}
                    onPress={() =>
                      void (async () => {
                        setDeletingId(notice.id);
                        try {
                          await deleteStreNotice(notice.id);
                          await reload();
                        } catch {
                          setFormError("Could not delete the notice.");
                        } finally {
                          setDeletingId(null);
                        }
                      })()
                    }
                  >
                    <Text style={styles.linkButtonText}>{deletingId === notice.id ? "Deleting…" : "Delete"}</Text>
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
  textArea: { minHeight: 70, textAlignVertical: "top" },
  switchRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 10 },
  switchLabel: { fontSize: 13, color: colors.text, fontWeight: "600" },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
  actionRow: { flexDirection: "row", flexWrap: "wrap", gap: 10, marginTop: 8 },
  actionChip: { backgroundColor: colors.infoBg, borderRadius: 8, paddingVertical: 7, paddingHorizontal: 12 },
  actionChipPressed: { opacity: 0.7 },
  linkButtonText: { fontSize: 12, color: colors.primary, fontWeight: "600" },
});
