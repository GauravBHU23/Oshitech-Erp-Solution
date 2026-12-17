import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import { fetchStreSupportTickets, updateStreSupportTicket } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

const STATUS_TONE: Record<string, "good" | "bad" | "neutral"> = {
  open: "bad",
  in_progress: "neutral",
  resolved: "good",
};

async function load() {
  return fetchStreSupportTickets();
}

export default function StreAdminSupportScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [openId, setOpenId] = useState<string | null>(null);
  const [replyDraft, setReplyDraft] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const openCount = state.status === "ready" ? state.data.filter((t) => t.status !== "resolved").length : 0;

  const setStatus = async (id: string, status: "open" | "in_progress" | "resolved") => {
    setBusy(true);
    setError("");
    try {
      await updateStreSupportTicket(id, { status });
      await reload();
    } catch {
      setError("Could not update the status.");
    } finally {
      setBusy(false);
    }
  };

  const sendReply = async (id: string) => {
    const text = (replyDraft[id] ?? "").trim();
    if (!text) return;
    setBusy(true);
    setError("");
    try {
      await updateStreSupportTicket(id, { admin_reply: text, status: "resolved" });
      setReplyDraft((prev) => ({ ...prev, [id]: "" }));
      await reload();
    } catch {
      setError("Could not send that reply.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <ScreenShell title="Support Tickets" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.openCount}>{openCount} open ticket{openCount === 1 ? "" : "s"}</Text>
            {error ? <Text style={styles.threadError}>{error}</Text> : null}
          </View>

          {state.data.length === 0 && (
            <View style={shellStyles.card}>
              <EmptyText>No support tickets yet.</EmptyText>
            </View>
          )}

          {state.data.map((ticket) => (
            <View key={ticket.id} style={shellStyles.card}>
              <Pressable onPress={() => setOpenId(openId === ticket.id ? null : ticket.id)}>
                <View style={shellStyles.listRowStacked}>
                  <View style={shellStyles.listRowHeader}>
                    <Text style={shellStyles.listRowPrimary}>{ticket.subject}</Text>
                    <Pill label={ticket.status_label || ticket.status.replace("_", " ")} tone={STATUS_TONE[ticket.status] ?? "neutral"} />
                  </View>
                  <Text style={shellStyles.listRowSecondary}>
                    {ticket.name} · {ticket.category_label || ticket.category} {ticket.registration_no ? `· ${ticket.registration_no}` : ""}
                  </Text>
                  <Text style={shellStyles.listRowDescription}>{ticket.message}</Text>
                  <Text style={shellStyles.listRowSecondary}>{new Date(ticket.created_at).toLocaleString()}</Text>
                </View>
              </Pressable>

              {openId === ticket.id && (
                <View style={styles.threadWrap}>
                  {ticket.admin_reply ? (
                    <View style={styles.messageRow}>
                      <Text style={styles.messageSender}>Your reply</Text>
                      <Text style={styles.messageBody}>{ticket.admin_reply}</Text>
                    </View>
                  ) : null}

                  <View style={styles.statusRow}>
                    {(["open", "in_progress", "resolved"] as const).map((s) => (
                      <Pressable
                        key={s}
                        style={[styles.statusChip, ticket.status === s && styles.statusChipSelected]}
                        disabled={busy}
                        onPress={() => void setStatus(ticket.id, s)}
                      >
                        <Text style={[styles.statusChipText, ticket.status === s && styles.statusChipTextSelected]}>
                          {s.replace("_", " ")}
                        </Text>
                      </Pressable>
                    ))}
                  </View>

                  <TextInput
                    style={styles.replyInput}
                    placeholder="Write a reply…"
                    placeholderTextColor={colors.textMuted}
                    value={replyDraft[ticket.id] ?? ""}
                    onChangeText={(v) => setReplyDraft((prev) => ({ ...prev, [ticket.id]: v }))}
                    multiline
                  />
                  <Pressable
                    style={[styles.sendButton, busy && styles.sendButtonDisabled]}
                    disabled={busy}
                    onPress={() => void sendReply(ticket.id)}
                  >
                    <Text style={styles.sendButtonText}>{busy ? "Sending…" : "Send reply & resolve"}</Text>
                  </Pressable>
                </View>
              )}
            </View>
          ))}
        </>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  openCount: { fontSize: 13, fontWeight: "700", color: colors.text },
  threadWrap: { marginTop: 10, gap: 10, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 10 },
  threadError: { fontSize: 12, color: colors.danger, marginTop: 6 },
  messageRow: { gap: 2 },
  messageSender: { fontSize: 12, fontWeight: "700", color: colors.text },
  messageBody: { fontSize: 13, color: colors.text },
  statusRow: { flexDirection: "row", gap: 8, flexWrap: "wrap" },
  statusChip: { borderWidth: 1, borderColor: colors.border, borderRadius: 20, paddingVertical: 6, paddingHorizontal: 12, backgroundColor: colors.surface },
  statusChipSelected: { backgroundColor: colors.primary, borderColor: colors.primary },
  statusChipText: { fontSize: 11, color: colors.text, fontWeight: "600", textTransform: "capitalize" },
  statusChipTextSelected: { color: colors.primaryText },
  replyInput: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 13,
    color: colors.text,
    backgroundColor: colors.background,
    minHeight: 50,
    textAlignVertical: "top",
  },
  sendButton: { backgroundColor: colors.primary, borderRadius: 10, paddingVertical: 10, alignItems: "center" },
  sendButtonDisabled: { opacity: 0.6 },
  sendButtonText: { color: colors.primaryText, fontWeight: "600", fontSize: 13 },
});
