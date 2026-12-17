import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, fetchMyTeacherRatings, MyTeacherRatingRow, submitTeacherRating } from "../../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

async function load() {
  return await fetchMyTeacherRatings();
}

function Stars({ value, onChange }: { value: number; onChange: (next: number) => void }) {
  return (
    <View style={styles.starsRow}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Pressable key={n} onPress={() => onChange(n)} hitSlop={6}>
          <Text style={[styles.star, n <= value && styles.starFilled]}>★</Text>
        </Pressable>
      ))}
    </View>
  );
}

function TeacherRatingCard({ teacher, onSaved }: { teacher: MyTeacherRatingRow; onSaved: (updated: MyTeacherRatingRow) => void }) {
  const [rating, setRating] = useState(teacher.rating ?? 0);
  const [feedback, setFeedback] = useState(teacher.feedback);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const submit = async () => {
    if (rating < 1) {
      setError("Pick a star rating first.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await submitTeacherRating({ teacher_id: teacher.id, rating, feedback });
      setSaved(true);
      onSaved({ ...teacher, rating, feedback });
    } catch (err) {
      setError(err instanceof ApiError ? "Could not save your rating. Please try again." : "Check your connection and try again.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <View style={shellStyles.card}>
      <Text style={shellStyles.listRowPrimary}>{teacher.name}</Text>
      {teacher.subjects.length > 0 && (
        <Text style={shellStyles.listRowSecondary}>{teacher.subjects.map((s) => `${s.subject} (${s.course})`).join(", ")}</Text>
      )}
      <Stars
        value={rating}
        onChange={(next) => {
          setRating(next);
          setSaved(false);
        }}
      />
      <TextInput
        style={styles.feedbackInput}
        placeholder="Optional feedback"
        placeholderTextColor={colors.textMuted}
        multiline
        value={feedback}
        onChangeText={(text) => {
          setFeedback(text);
          setSaved(false);
        }}
      />
      {error && <Text style={styles.errorText}>{error}</Text>}
      <Pressable style={[styles.saveButton, saving && styles.saveButtonDisabled]} onPress={submit} disabled={saving}>
        <Text style={styles.saveButtonText}>{saving ? "Saving..." : saved ? "Saved ✓" : teacher.rating ? "Update rating" : "Submit rating"}</Text>
      </Pressable>
    </View>
  );
}

export default function StudentRateTeachersScreen() {
  const { state, refreshing, onRefresh } = useScreenData(load);
  const [overrides, setOverrides] = useState<Record<string, MyTeacherRatingRow>>({});

  return (
    <ScreenShell title="Rate Teachers" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        state.data.length === 0 ? (
          <EmptyText>No teachers are assigned to your class yet.</EmptyText>
        ) : (
          state.data.map((teacher) => (
            <TeacherRatingCard
              key={teacher.id}
              teacher={overrides[teacher.id] ?? teacher}
              onSaved={(updated) => setOverrides((prev) => ({ ...prev, [updated.id]: updated }))}
            />
          ))
        )
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  starsRow: { flexDirection: "row", gap: 6 },
  star: { fontSize: 26, color: colors.border },
  starFilled: { color: "#f59e0b" },
  feedbackInput: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    padding: 10,
    fontSize: 13,
    color: colors.text,
    minHeight: 60,
    textAlignVertical: "top",
  },
  errorText: { fontSize: 12, color: colors.danger },
  saveButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 10, alignItems: "center" },
  saveButtonDisabled: { opacity: 0.6 },
  saveButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 13 },
});
