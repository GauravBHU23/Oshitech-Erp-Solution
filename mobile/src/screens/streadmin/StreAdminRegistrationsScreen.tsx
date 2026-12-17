import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import {
  ApiError,
  cancelStreRegistration,
  fetchStreRegistrations,
  issueStreAdmitCard,
  markStreRegistrationPaid,
  sendStreAdmitCard,
  StreRegistrationRow,
} from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  return fetchStreRegistrations();
}

function pillTone(status: string): "good" | "bad" | "neutral" {
  if (status === "paid" || status === "admit_card_issued") return "good";
  if (status === "cancelled") return "bad";
  return "neutral";
}

export default function StreAdminRegistrationsScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [search, setSearch] = useState("");
  const [submittingId, setSubmittingId] = useState<string | null>(null);
  const [formError, setFormError] = useState("");
  const [actionNote, setActionNote] = useState("");

  const withAction = async (id: string, fn: () => Promise<void>) => {
    setFormError("");
    setActionNote("");
    setSubmittingId(id);
    try {
      await fn();
      await reload();
    } catch (err) {
      setFormError(err instanceof ApiError ? "Could not complete that action." : "Check your connection and try again.");
    } finally {
      setSubmittingId(null);
    }
  };

  const rows: StreRegistrationRow[] = state.status === "ready"
    ? state.data.filter((r) => {
        if (!search.trim()) return true;
        const q = search.trim().toLowerCase();
        return (
          r.registration_no.toLowerCase().includes(q) ||
          r.roll_no.toLowerCase().includes(q) ||
          r.full_name.toLowerCase().includes(q) ||
          r.email.toLowerCase().includes(q) ||
          r.mobile.includes(q)
        );
      })
    : [];

  return (
    <ScreenShell title="Registrations" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <TextInput
              style={styles.input}
              placeholder="Search by name, roll no, email, mobile"
              placeholderTextColor={colors.textMuted}
              value={search}
              onChangeText={setSearch}
            />
            {formError ? <Text style={styles.formError}>{formError}</Text> : null}
            {actionNote ? <Text style={styles.hint}>{actionNote}</Text> : null}
          </View>

          <View style={shellStyles.card}>
            {rows.length === 0 && <EmptyText>No registrations found.</EmptyText>}
            {rows.map((reg) => (
              <View key={reg.id} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{reg.full_name}</Text>
                  <Pill label={reg.status_label} tone={pillTone(reg.status)} />
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  {reg.registration_no} {reg.roll_no ? `· Roll ${reg.roll_no}` : ""} · {reg.exam_title}
                </Text>
                <Text style={shellStyles.listRowSecondary}>{reg.email} · {reg.mobile} · ₹{reg.amount}</Text>
                <View style={styles.actionRow}>
                  {reg.status === "payment_submitted" && (
                    <Pressable
                      style={({ pressed }) => [styles.actionChip, styles.actionChipPrimary, pressed && styles.actionChipPressed]}
                      disabled={submittingId === reg.id}
                      onPress={() =>
                        void withAction(reg.id, async () => {
                          await markStreRegistrationPaid(reg.id);
                          setActionNote(`${reg.registration_no} marked as paid.`);
                        })
                      }
                    >
                      <Text style={styles.linkButtonTextPrimary}>Mark paid</Text>
                    </Pressable>
                  )}
                  {reg.status === "paid" && (
                    <Pressable
                      style={({ pressed }) => [styles.actionChip, styles.actionChipPrimary, pressed && styles.actionChipPressed]}
                      disabled={submittingId === reg.id}
                      onPress={() =>
                        void withAction(reg.id, async () => {
                          const res = await issueStreAdmitCard(reg.id);
                          setActionNote(`Admit card issued for ${reg.registration_no}${res.email_sent ? " and emailed." : "."}`);
                        })
                      }
                    >
                      <Text style={styles.linkButtonTextPrimary}>Issue admit card</Text>
                    </Pressable>
                  )}
                  {reg.status === "admit_card_issued" && (
                    <Pressable
                      style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                      disabled={submittingId === reg.id}
                      onPress={() =>
                        void withAction(reg.id, async () => {
                          const res = await sendStreAdmitCard(reg.id);
                          setActionNote(res.detail);
                        })
                      }
                    >
                      <Text style={styles.linkButtonText}>Resend admit card</Text>
                    </Pressable>
                  )}
                  {reg.status !== "cancelled" && (
                    <Pressable
                      style={({ pressed }) => [styles.actionChip, pressed && styles.actionChipPressed]}
                      disabled={submittingId === reg.id}
                      onPress={() =>
                        void withAction(reg.id, async () => {
                          await cancelStreRegistration(reg.id);
                          setActionNote(`${reg.registration_no} cancelled.`);
                        })
                      }
                    >
                      <Text style={styles.linkButtonText}>Cancel</Text>
                    </Pressable>
                  )}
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
  hint: { fontSize: 12, color: colors.textMuted },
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
  formError: { fontSize: 12, color: colors.danger, marginTop: 8 },
  actionRow: { flexDirection: "row", flexWrap: "wrap", gap: 10, marginTop: 8 },
  actionChip: {
    backgroundColor: colors.infoBg,
    borderRadius: 8,
    paddingVertical: 7,
    paddingHorizontal: 12,
  },
  actionChipPressed: { opacity: 0.7 },
  actionChipPrimary: { backgroundColor: colors.primary },
  linkButtonText: { fontSize: 12, color: colors.primary, fontWeight: "600" },
  linkButtonTextPrimary: { fontSize: 12, color: colors.primaryText, fontWeight: "700" },
});
