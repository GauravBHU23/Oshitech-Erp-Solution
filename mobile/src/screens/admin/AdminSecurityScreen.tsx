import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { ApiError, acknowledgeSecurityAlert, fetchSecurityAlerts, fetchSecurityEvents } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  const [events, alerts] = await Promise.all([fetchSecurityEvents(), fetchSecurityAlerts()]);
  return { events, alerts };
}

export default function AdminSecurityScreen() {
  const { state, refreshing, onRefresh, reload } = useScreenData(load);
  const [ackingFingerprint, setAckingFingerprint] = useState<string | null>(null);
  const [ackError, setAckError] = useState("");

  const acknowledge = async (fingerprint: string) => {
    setAckError("");
    setAckingFingerprint(fingerprint);
    try {
      await acknowledgeSecurityAlert(fingerprint);
      await reload();
    } catch (err) {
      setAckError(err instanceof ApiError ? "Could not acknowledge that alert." : "Check your connection and try again.");
    } finally {
      setAckingFingerprint(null);
    }
  };

  return (
    <ScreenShell title="Security" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <Text style={styles.sectionLabel}>Active alerts</Text>
          <View style={shellStyles.card}>
            {state.data.alerts.length === 0 && <EmptyText>No active alerts.</EmptyText>}
            {state.data.alerts.map((alert) => (
              <View key={alert.fingerprint} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{alert.email}</Text>
                  <Pill label={alert.severity} tone={alert.severity === "critical" ? "bad" : "neutral"} />
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  {alert.attempts} attempts in {alert.window_minutes}m{alert.ip_address ? ` · ${alert.ip_address}` : ""}
                </Text>
                {alert.acknowledged ? (
                  <Pill label="acknowledged" tone="good" />
                ) : (
                  <Pressable
                    style={({ pressed }) => [styles.ackButton, pressed && styles.ackButtonPressed]}
                    disabled={ackingFingerprint === alert.fingerprint}
                    onPress={() => void acknowledge(alert.fingerprint)}
                  >
                    <Text style={styles.ackButtonText}>
                      {ackingFingerprint === alert.fingerprint ? "Acknowledging…" : "Acknowledge"}
                    </Text>
                  </Pressable>
                )}
              </View>
            ))}
            {ackError ? <Text style={styles.ackError}>{ackError}</Text> : null}
          </View>

          <Text style={styles.sectionLabel}>Recent events</Text>
          <View style={shellStyles.card}>
            {state.data.events.length === 0 && <EmptyText>No security events recorded.</EmptyText>}
            {state.data.events.map((event) => (
              <View key={event.id} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{event.email || "Unknown"}</Text>
                  <Pill label={event.kind.replace(/_/g, " ")} tone={event.kind === "account_locked" ? "bad" : "neutral"} />
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  {new Date(event.created_at).toLocaleString()}
                  {event.ip_address ? ` · ${event.ip_address}` : ""}
                </Text>
              </View>
            ))}
          </View>
        </>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  sectionLabel: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.textMuted,
    marginBottom: 10,
    marginTop: 4,
    textTransform: "uppercase",
    letterSpacing: 0.5,
  },
  ackButton: { alignSelf: "flex-start", backgroundColor: colors.primary, borderRadius: 8, paddingVertical: 7, paddingHorizontal: 12, marginTop: 4 },
  ackButtonPressed: { opacity: 0.8 },
  ackButtonText: { fontSize: 12, color: colors.primaryText, fontWeight: "600" },
  ackError: { fontSize: 12, color: colors.danger },
});
