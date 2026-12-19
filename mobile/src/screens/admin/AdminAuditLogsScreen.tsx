import { StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { fetchAuditLogs } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

/** Backend model class names (e.g. "FeeInvoice", "StreRegistration") shown as readable words. */
function modelLabel(model: string): string {
  return model
    .replace(/^Stre/, "STRE ")
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .replace(/\s+/g, " ")
    .trim();
}

export default function AdminAuditLogsScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchAuditLogs);

  return (
    <ScreenShell title="Audit Logs" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No audit log entries yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((log) => (
            <View key={log.id} style={shellStyles.listRowStacked}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>
                  {log.action} · {modelLabel(log.model)}
                </Text>
                <Pill label={log.action} tone={log.action === "delete" ? "bad" : log.action === "create" ? "good" : "neutral"} />
              </View>
              <Text style={shellStyles.listRowSecondary}>
                {new Date(log.created_at).toLocaleString()} · {log.user_name || log.user_email || "Unknown"} ({log.user_role})
              </Text>
              {log.school_name ? <Text style={shellStyles.listRowSecondary}>{log.school_name}</Text> : null}
              {log.ip_address ? <Text style={styles.ip}>IP: {log.ip_address}</Text> : null}
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  ip: { fontSize: 11, color: colors.textMuted },
});
