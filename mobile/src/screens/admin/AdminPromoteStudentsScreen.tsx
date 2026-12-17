import { useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import {
  ApiError,
  fetchAcademicYears,
  fetchAllStudents,
  fetchPromotionBatches,
  promoteStudents,
  undoPromotion,
} from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

const CLASS_LEVELS = Array.from({ length: 12 }, (_, i) => String(i + 1));
type Decision = "promote" | "detain" | "pass_out";

async function load() {
  const [students, years, batches] = await Promise.all([fetchAllStudents(), fetchAcademicYears(), fetchPromotionBatches()]);
  return { students, years, batches };
}

export default function AdminPromoteStudentsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [classLevel, setClassLevel] = useState<string | null>(null);
  const [targetYear, setTargetYear] = useState<string | null>(null);
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [result, setResult] = useState<string | null>(null);
  const [undoingBatch, setUndoingBatch] = useState<string | null>(null);

  const classStudents = useMemo(() => {
    if (state.status !== "ready" || !classLevel) return [];
    return state.data.students.filter((s) => s.class_level === classLevel && s.is_active);
  }, [state, classLevel]);

  const pickClassLevel = (level: string) => {
    setClassLevel(level);
    setResult(null);
    setFormError("");
    if (state.status === "ready") {
      const initial: Record<string, Decision> = {};
      for (const s of state.data.students) {
        if (s.class_level === level && s.is_active) initial[s.id] = "promote";
      }
      setDecisions(initial);
    }
  };

  const setDecision = (studentId: string, action: Decision) => {
    setDecisions((prev) => ({ ...prev, [studentId]: action }));
  };

  const submit = async () => {
    setFormError("");
    setResult(null);
    if (!classLevel || !targetYear || classStudents.length === 0) {
      setFormError("Choose a class level with active students and a target year.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await promoteStudents({
        from_class_level: classLevel,
        target_year: targetYear,
        decisions: classStudents.map((s) => ({ student: s.id, action: decisions[s.id] ?? "promote" })),
      });
      setResult(`Promoted ${res.promoted}, detained ${res.detained}, passed out ${res.passed_out}.`);
      setClassLevel(null);
      setDecisions({});
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not run promotion. Check the selections." : "Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const undo = async (batch: string) => {
    setUndoingBatch(batch);
    try {
      await undoPromotion(batch);
      await reload();
    } catch {
      // best-effort — batch list simply still shows it as not-undone on next refresh
    } finally {
      setUndoingBatch(null);
    }
  };

  return (
    <ScreenShell title="Promote Students" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>Promote a class</Text>
            <Text style={styles.subLabel}>From class level</Text>
            <View style={styles.chipRow}>
              {CLASS_LEVELS.map((level) => (
                <Pressable key={level} style={[styles.chip, classLevel === level && styles.chipSelected]} onPress={() => pickClassLevel(level)}>
                  <Text style={[styles.chipText, classLevel === level && styles.chipTextSelected]}>Class {level}</Text>
                </Pressable>
              ))}
            </View>

            <Text style={styles.subLabel}>Target academic year</Text>
            <View style={styles.chipRow}>
              {state.data.years.map((y) => (
                <Pressable key={y.id} style={[styles.chip, targetYear === y.id && styles.chipSelected]} onPress={() => setTargetYear(y.id)}>
                  <Text style={[styles.chipText, targetYear === y.id && styles.chipTextSelected]}>{y.label}</Text>
                </Pressable>
              ))}
            </View>

            {classLevel && (
              <View style={styles.studentList}>
                {classStudents.length === 0 && <Text style={styles.hint}>No active students in class {classLevel}.</Text>}
                {classStudents.map((s) => (
                  <View key={s.id} style={styles.studentRow}>
                    <Text style={styles.studentName}>
                      {s.user.first_name} {s.user.last_name} · Roll {s.roll_no || "—"}
                    </Text>
                    <View style={styles.decisionRow}>
                      {(["promote", "detain", "pass_out"] as const).map((action) => (
                        <Pressable
                          key={action}
                          style={[styles.decisionChip, decisions[s.id] === action && styles.decisionChipSelected]}
                          onPress={() => setDecision(s.id, action)}
                        >
                          <Text style={[styles.decisionChipText, decisions[s.id] === action && styles.decisionChipTextSelected]}>
                            {action.replace("_", " ")}
                          </Text>
                        </Pressable>
                      ))}
                    </View>
                  </View>
                ))}
              </View>
            )}

            {formError ? <Text style={styles.formError}>{formError}</Text> : null}
            {result ? <Text style={styles.resultText}>{result}</Text> : null}
            <Pressable style={[styles.submitButton, submitting && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={submitting}>
              <Text style={styles.submitButtonText}>{submitting ? "Running…" : "Run promotion"}</Text>
            </Pressable>
          </View>

          <View style={shellStyles.card}>
            <Text style={styles.formLabel}>Recent batches</Text>
            {state.data.batches.length === 0 && <EmptyText>No promotion batches yet.</EmptyText>}
            {state.data.batches.map((batch) => (
              <View key={batch.batch} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>
                    Class {batch.from_class_level} → {batch.year}
                  </Text>
                  <Pill label={batch.undone ? "undone" : "applied"} tone={batch.undone ? "bad" : "good"} />
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  {batch.promoted} promoted · {batch.detained} detained · {batch.passed_out} passed out
                </Text>
                <Text style={shellStyles.listRowSecondary}>
                  {new Date(batch.at).toLocaleString()} · {batch.by}
                </Text>
                {!batch.undone && (
                  <Pressable
                    style={({ pressed }) => [styles.undoChip, pressed && styles.undoChipPressed]}
                    disabled={undoingBatch === batch.batch}
                    onPress={() => void undo(batch.batch)}
                  >
                    <Text style={styles.undoChipText}>{undoingBatch === batch.batch ? "Undoing…" : "Undo batch"}</Text>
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
  subLabel: { fontSize: 12, fontWeight: "600", color: colors.textMuted, marginBottom: 6 },
  hint: { fontSize: 12, color: colors.textMuted },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8, marginBottom: 14 },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14, backgroundColor: colors.surface },
  chipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { fontSize: 12, color: colors.text, fontWeight: "600" },
  chipTextSelected: { color: colors.primaryText },
  studentList: { gap: 10, marginBottom: 14 },
  studentRow: { borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 10, gap: 6 },
  studentName: { fontSize: 13, fontWeight: "600", color: colors.text },
  decisionRow: { flexDirection: "row", gap: 6, flexWrap: "wrap" },
  decisionChip: { borderWidth: 1, borderColor: colors.border, borderRadius: 16, paddingVertical: 5, paddingHorizontal: 10, backgroundColor: colors.background },
  decisionChipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  decisionChipText: { fontSize: 11, color: colors.text, fontWeight: "600", textTransform: "capitalize" },
  decisionChipTextSelected: { color: colors.primaryText },
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  resultText: { fontSize: 12, color: colors.success, marginBottom: 8 },
  submitButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 12, alignItems: "center" },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 14 },
  undoChip: { marginTop: 4, alignSelf: "flex-start", backgroundColor: colors.dangerBg, borderRadius: 8, paddingVertical: 7, paddingHorizontal: 12 },
  undoChipPressed: { opacity: 0.7 },
  undoChipText: { fontSize: 12, color: colors.danger, fontWeight: "600" },
});
