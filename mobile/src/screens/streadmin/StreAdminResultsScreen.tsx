import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, fetchStreExams, fetchStreResults, publishStreResults, saveStreResults, StreResultRow } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  const exams = await fetchStreExams();
  return { exams };
}

export default function StreAdminResultsScreen() {
  const { state, refreshing, onRefresh } = useScreenData(load);
  const [examId, setExamId] = useState<string | null>(null);
  const [results, setResults] = useState<{ title: string; total_marks: number; results_published: boolean; rows: StreResultRow[] } | null>(null);
  const [marksDraft, setMarksDraft] = useState<Record<string, string>>({});
  const [absentDraft, setAbsentDraft] = useState<Record<string, boolean>>({});
  const [loadingResults, setLoadingResults] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");

  const openExam = async (id: string) => {
    setExamId(id);
    setLoadingResults(true);
    setError("");
    setNote("");
    try {
      const res = await fetchStreResults(id);
      setResults({ title: res.exam.title, total_marks: res.exam.total_marks, results_published: res.exam.results_published, rows: res.rows });
      const marks: Record<string, string> = {};
      const absent: Record<string, boolean> = {};
      for (const row of res.rows) {
        marks[row.roll_no] = row.marks != null ? String(row.marks) : "";
        absent[row.roll_no] = row.is_absent;
      }
      setMarksDraft(marks);
      setAbsentDraft(absent);
    } catch (err) {
      setError(err instanceof ApiError ? "Could not load results for this exam." : "Check your connection and try again.");
    } finally {
      setLoadingResults(false);
    }
  };

  const saveMarks = async () => {
    if (!examId || !results) return;
    setSubmitting(true);
    setError("");
    setNote("");
    try {
      const rows = results.rows.map((row) => ({
        roll_no: row.roll_no,
        marks: absentDraft[row.roll_no] ? null : (marksDraft[row.roll_no] ?? ""),
        absent: absentDraft[row.roll_no] ? "AB" : "",
      }));
      const res = await saveStreResults(examId, rows);
      setNote(res.detail);
      await openExam(examId);
    } catch (err) {
      setError(err instanceof ApiError ? "Could not save marks. Check the values entered." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const togglePublish = async () => {
    if (!examId || !results) return;
    setSubmitting(true);
    setError("");
    setNote("");
    try {
      const res = await publishStreResults(examId, !results.results_published);
      setNote(res.detail);
      await openExam(examId);
    } catch (err) {
      setError(err instanceof ApiError ? "Could not publish results. Enter marks first." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenShell title="Results" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>Choose exam</Text>
            <View style={styles.chipRow}>
              {state.data.exams.map((exam) => (
                <Pressable
                  key={exam.id}
                  style={[styles.chip, examId === exam.id && styles.chipSelected]}
                  onPress={() => void openExam(exam.id)}
                >
                  <Text style={[styles.chipText, examId === exam.id && styles.chipTextSelected]}>{exam.label}</Text>
                </Pressable>
              ))}
            </View>
            {state.data.exams.length === 0 && <EmptyText>No exams yet. Create one in the Exams screen.</EmptyText>}
          </View>

          {error ? (
            <View style={shellStyles.card}>
              <Text style={styles.formError}>{error}</Text>
            </View>
          ) : null}

          {loadingResults && (
            <View style={shellStyles.card}>
              <Text style={styles.hint}>Loading results…</Text>
            </View>
          )}

          {!loadingResults && results && (
            <>
              <View style={shellStyles.card}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{results.title}</Text>
                  <Pill label={results.results_published ? "Published" : "Not published"} tone={results.results_published ? "good" : "neutral"} />
                </View>
                {note ? <Text style={styles.hint}>{note}</Text> : null}
                <View style={styles.actionRow}>
                  <Pressable
                    style={({ pressed }) => [styles.actionChip, styles.actionChipPrimary, pressed && styles.actionChipPressed]}
                    disabled={submitting}
                    onPress={() => void saveMarks()}
                  >
                    <Text style={styles.linkButtonTextPrimary}>{submitting ? "Saving…" : "Save marks"}</Text>
                  </Pressable>
                  <Pressable
                    style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                    disabled={submitting}
                    onPress={() => void togglePublish()}
                  >
                    <Text style={styles.linkButtonText}>{results.results_published ? "Unpublish" : "Publish results"}</Text>
                  </Pressable>
                </View>
              </View>

              <View style={shellStyles.card}>
                {results.rows.length === 0 && <EmptyText>No candidates for this exam yet.</EmptyText>}
                {results.rows.map((row) => (
                  <View key={row.roll_no || row.full_name} style={shellStyles.listRowStacked}>
                    <View style={shellStyles.listRowHeader}>
                      <Text style={shellStyles.listRowPrimary}>{row.full_name}</Text>
                      {row.rank ? <Pill label={`Rank ${row.rank}`} tone="good" /> : null}
                    </View>
                    <Text style={shellStyles.listRowSecondary}>Roll {row.roll_no} · {row.school_name}</Text>
                    <View style={styles.marksRow}>
                      <TextInput
                        style={[styles.marksInput, absentDraft[row.roll_no] && styles.marksInputDisabled]}
                        placeholder={`Marks / ${results.total_marks}`}
                        placeholderTextColor={colors.textMuted}
                        keyboardType="numeric"
                        editable={!absentDraft[row.roll_no]}
                        value={marksDraft[row.roll_no] ?? ""}
                        onChangeText={(v) => setMarksDraft((prev) => ({ ...prev, [row.roll_no]: v }))}
                      />
                      <Pressable
                        style={[styles.absentChip, absentDraft[row.roll_no] && styles.absentChipActive]}
                        onPress={() => setAbsentDraft((prev) => ({ ...prev, [row.roll_no]: !prev[row.roll_no] }))}
                      >
                        <Text style={[styles.absentChipText, absentDraft[row.roll_no] && styles.absentChipTextActive]}>Absent</Text>
                      </Pressable>
                    </View>
                  </View>
                ))}
              </View>
            </>
          )}
        </>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formLabel: { fontSize: 13, fontWeight: "700", color: colors.text, marginBottom: 8 },
  hint: { fontSize: 12, color: colors.textMuted, marginTop: 6 },
  formError: { fontSize: 12, color: colors.danger },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
  actionRow: { flexDirection: "row", flexWrap: "wrap", gap: 10, marginTop: 10 },
  actionChip: { backgroundColor: colors.infoBg, borderRadius: 8, paddingVertical: 7, paddingHorizontal: 12 },
  actionChipPressed: { opacity: 0.7 },
  actionChipPrimary: { backgroundColor: colors.primary },
  linkButtonText: { fontSize: 12, color: colors.primary, fontWeight: "600" },
  linkButtonTextPrimary: { fontSize: 12, color: colors.primaryText, fontWeight: "700" },
  marksRow: { flexDirection: "row", gap: 8, alignItems: "center", marginTop: 6 },
  marksInput: {
    flex: 1,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 8,
    fontSize: 14,
    color: colors.text,
    backgroundColor: colors.background,
  },
  marksInputDisabled: { opacity: 0.5 },
  absentChip: { borderWidth: 1, borderColor: colors.border, borderRadius: 8, paddingVertical: 8, paddingHorizontal: 12 },
  absentChipActive: { backgroundColor: colors.danger, borderColor: colors.danger },
  absentChipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  absentChipTextActive: { color: "#ffffff" },
});
