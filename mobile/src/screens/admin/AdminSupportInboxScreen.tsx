import { useState } from "react";
import { Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { colors } from "../../theme/colors";
import {
  ApiError,
  SupportMessageRow,
  SupportRequestRow,
  fetchSupportMessages,
  fetchSupportRequests,
  postSupportMessage,
  updateSupportRequestStatus,
} from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

const STATUS_TONE: Record<string, "good" | "bad" | "neutral"> = {
  open: "bad",
  in_progress: "neutral",
  resolved: "good",
};

export default function AdminSupportInboxScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(fetchSupportRequests);
  const [openId, setOpenId] = useState<string | null>(null);
  const [thread, setThread] = useState<SupportMessageRow[] | null>(null);
  const [threadError, setThreadError] = useState("");
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState(false);

  const openTicket = async (ticket: SupportRequestRow) => {
    setThreadError("");
    setThread(null);
    setOpenId(ticket.id === openId ? null : ticket.id);
    if (ticket.id === openId) return;
    try {
      setThread(await fetchSupportMessages(ticket.id));
    } catch {
      setThreadError("Could not load this conversation.");
    }
  };

  const sendReply = async (id: string) => {
    if (!reply.trim()) return;
    setBusy(true);
    try {
      const msg = await postSupportMessage(id, reply.trim());
      setThread((prev) => (prev ? [...prev, msg] : [msg]));
      setReply("");
      await reload();
    } catch {
      setThreadError("Could not send that reply.");
    } finally {
      setBusy(false);
    }
  };

  const setStatus = async (id: string, status: "open" | "in_progress" | "resolved") => {
    setBusy(true);
    try {
      await updateSupportRequestStatus(id, status);
      await reload();
    } catch {
      setThreadError("Could not update the status.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <ScreenShell title="Support Inbox" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <Text style={styles.openCount}>{state.data.openCount} open ticket{state.data.openCount === 1 ? "" : "s"}</Text>
          </View>

          {state.data.rows.length === 0 && (
            <View style={shellStyles.card}>
              <EmptyText>No support requests yet.</EmptyText>
            </View>
          )}

          {state.data.rows.map((ticket) => (
            <View key={ticket.id} style={shellStyles.card}>
              <Pressable onPress={() => void openTicket(ticket)}>
                <View style={shellStyles.listRowStacked}>
                  <View style={shellStyles.listRowHeader}>
                    <Text style={shellStyles.listRowPrimary}>{ticket.subject}</Text>
                    <Pill label={ticket.status.replace("_", " ")} tone={STATUS_TONE[ticket.status] ?? "neutral"} />
                  </View>
                  <Text style={shellStyles.listRowSecondary}>
                    {ticket.name} ({ticket.role}) · {ticket.category}
                  </Text>
                  <Text style={shellStyles.listRowDescription}>{ticket.message}</Text>
                  <Text style={shellStyles.listRowSecondary}>{new Date(ticket.created_at).toLocaleString()}</Text>
                </View>
              </Pressable>

              {openId === ticket.id && (
                <View style={styles.threadWrap}>
                  {threadError ? <Text style={styles.threadError}>{threadError}</Text> : null}
                  {thread === null && !threadError && <Text style={styles.loadingText}>Loading conversation…</Text>}
                  {thread?.map((msg) => (
                    <View key={msg.id} style={styles.messageRow}>
                      <Text style={styles.messageSender}>{msg.sender_name} ({msg.sender_type})</Text>
                      <Text style={styles.messageBody}>{msg.body}</Text>
                      <Text style={styles.messageTime}>{new Date(msg.created_at).toLocaleString()}</Text>
                    </View>
                  ))}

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
                    value={reply}
                    onChangeText={setReply}
                    multiline
                  />
                  <Pressable
                    style={[styles.sendButton, busy && styles.sendButtonDisabled]}
                    disabled={busy}
                    onPress={() => void sendReply(ticket.id)}
                  >
                    <Text style={styles.sendButtonText}>{busy ? "Sending…" : "Send reply"}</Text>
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
  threadError: { fontSize: 12, color: colors.danger },
  loadingText: { fontSize: 12, color: colors.textMuted },
  messageRow: { gap: 2 },
  messageSender: { fontSize: 12, fontWeight: "700", color: colors.text },
  messageBody: { fontSize: 13, color: colors.text },
  messageTime: { fontSize: 10, color: colors.textMuted },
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
