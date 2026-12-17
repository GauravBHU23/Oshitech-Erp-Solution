import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, createNotice, fetchAllNotices } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

const AUDIENCES = ["all", "students", "teachers", "staff"];
const CATEGORIES = ["notice", "holiday", "exam", "event", "circular"];

function Chip({ label, selected, onPress }: { label: string; selected: boolean; onPress: () => void }) {
  return (
    <Pressable style={[styles.chip, selected && styles.chipSelected]} onPress={onPress}>
      <Text style={[styles.chipText, selected && styles.chipTextSelected]}>{label}</Text>
    </Pressable>
  );
}

export default function AdminNoticesScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(fetchAllNotices);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [category, setCategory] = useState("notice");
  const [audience, setAudience] = useState("all");
  const [isPinned, setIsPinned] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");

  const submit = async () => {
    setFormError("");
    if (!title.trim()) {
      setFormError("Title is required.");
      return;
    }
    setSubmitting(true);
    try {
      await createNotice({ title: title.trim(), body: body.trim(), category, audience, is_pinned: isPinned });
      setTitle("");
      setBody("");
      setIsPinned(false);
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not publish notice." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title="Notices" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        <Text style={styles.formLabel}>New notice</Text>
        <TextInput style={styles.input} placeholder="Title" placeholderTextColor={colors.textMuted} value={title} onChangeText={setTitle} />
        <TextInput style={[styles.input, styles.multiline]} placeholder="Body" placeholderTextColor={colors.textMuted} value={body} onChangeText={setBody} multiline />

        <Text style={styles.subLabel}>Category</Text>
        <View style={styles.chipRow}>
          {CATEGORIES.map((c) => (
            <Chip key={c} label={c} selected={category === c} onPress={() => setCategory(c)} />
          ))}
        </View>

        <Text style={styles.subLabel}>Audience</Text>
        <View style={styles.chipRow}>
          {AUDIENCES.map((a) => (
            <Chip key={a} label={a} selected={audience === a} onPress={() => setAudience(a)} />
          ))}
        </View>

        <Pressable style={styles.pinRow} onPress={() => setIsPinned((v) => !v)}>
          <View style={[styles.checkbox, isPinned && styles.checkboxChecked]} />
          <Text style={styles.subLabel}>Pin this notice</Text>
        </Pressable>

        {formError ? <Text style={styles.formError}>{formError}</Text> : null}
        <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
          <Text style={styles.submitButtonText}>{submitting ? "Publishing…" : "Publish notice"}</Text>
        </Pressable>
      </View>

      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No notices yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((notice) => (
            <View key={notice.id} style={shellStyles.listRowStacked}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>
                  {notice.is_pinned ? "📌 " : ""}
                  {notice.title}
                </Text>
                <Pill label={notice.category} tone="neutral" />
              </View>
              <Text style={shellStyles.listRowSecondary}>{notice.publish_on}</Text>
              {notice.body ? <Text style={shellStyles.listRowDescription}>{notice.body}</Text> : null}
            </View>
          ))}
      </View>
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
  multiline: { minHeight: 70, textAlignVertical: "top" },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
  pinRow: { flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 14 },
  checkbox: { width: 18, height: 18, borderRadius: 4, borderWidth: 1, borderColor: colors.border },
  checkboxChecked: { backgroundColor: colors.primary, borderColor: colors.primary },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
});
