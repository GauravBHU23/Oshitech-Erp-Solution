import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, fetchAllAdmitCards, revokeAdmitCard } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

export default function ExamControllerAdmitCardsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(fetchAllAdmitCards);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState("");

  const revoke = async (id: string) => {
    setError("");
    setBusyId(id);
    try {
      await revokeAdmitCard(id);
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? "Could not revoke this admit card." : "Check your connection and try again.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <ScreenShell title="Admit Cards" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        {error ? <Text style={styles.formError}>{error}</Text> : null}
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No admit cards generated yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((card) => (
            <View key={card.id} style={shellStyles.listRowStacked}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>{card.student_name}</Text>
                <Pill label={card.is_revoked ? "Revoked" : "Valid"} tone={card.is_revoked ? "bad" : "good"} />
              </View>
              <Text style={shellStyles.listRowSecondary}>
                {card.exam_name} · Roll {card.roll_no} · {card.code}
              </Text>
              {!card.is_revoked && (
                <Pressable
                  style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                  disabled={busyId === card.id}
                  onPress={() => void revoke(card.id)}
                >
                  <Text style={styles.dangerLink}>Revoke</Text>
                </Pressable>
              )}
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  actionChip: {
    alignSelf: "flex-start",
    backgroundColor: colors.dangerBg,
    borderRadius: 8,
    paddingVertical: 7,
    paddingHorizontal: 12,
    marginTop: 8,
  },
  actionChipPressed: { opacity: 0.7 },
  dangerLink: { fontSize: 12, color: colors.danger, fontWeight: "600" },
});
