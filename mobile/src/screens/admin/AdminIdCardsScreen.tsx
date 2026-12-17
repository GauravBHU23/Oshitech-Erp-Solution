import { useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, fetchAllIdCards, reissueIdCard, revokeIdCard } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

export default function AdminIdCardsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(fetchAllIdCards);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState("");

  const cards = useMemo(() => (state.status === "ready" ? state.data : []), [state]);

  const act = async (id: string, fn: (id: string) => Promise<unknown>) => {
    setError("");
    setBusyId(id);
    try {
      await fn(id);
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? "Could not complete that action." : "Check your connection and try again.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <ScreenShell title="ID Cards" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        {error ? <Text style={styles.formError}>{error}</Text> : null}
        {cards.length === 0 && <EmptyText>No ID cards issued yet.</EmptyText>}
        {cards.map((card) => (
          <View key={card.id} style={shellStyles.listRowStacked}>
            <View style={shellStyles.listRowHeader}>
              <Text style={shellStyles.listRowPrimary}>{card.holder_name}</Text>
              <Pill label={card.is_revoked ? "Revoked" : card.is_valid ? "Valid" : "Expired"} tone={card.is_revoked ? "bad" : card.is_valid ? "good" : "neutral"} />
            </View>
            <Text style={shellStyles.listRowSecondary}>
              {card.holder_type} · {card.code} · Valid until {card.valid_until}
            </Text>
            <View style={styles.actionRow}>
              <Pressable
                style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                disabled={busyId === card.id}
                onPress={() => void act(card.id, reissueIdCard)}
              >
                <Text style={styles.linkButtonText}>Reissue</Text>
              </Pressable>
              {!card.is_revoked && (
                <Pressable
                  style={({ pressed }) => [styles.actionChip, styles.dangerChip, pressed && styles.actionChipPressed]}
                  disabled={busyId === card.id}
                  onPress={() => void act(card.id, revokeIdCard)}
                >
                  <Text style={[styles.linkButtonText, styles.dangerText]}>Revoke</Text>
                </Pressable>
              )}
            </View>
          </View>
        ))}
      </View>
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  formError: { fontSize: 12, color: colors.danger, marginBottom: 8 },
  actionRow: { flexDirection: "row", gap: 10, marginTop: 8 },
  actionChip: {
    backgroundColor: colors.infoBg,
    borderRadius: 8,
    paddingVertical: 7,
    paddingHorizontal: 12,
  },
  actionChipPressed: { opacity: 0.7 },
  dangerChip: { backgroundColor: colors.dangerBg },
  linkButtonText: { fontSize: 12, color: colors.primary, fontWeight: "600" },
  dangerText: { color: colors.danger },
});
