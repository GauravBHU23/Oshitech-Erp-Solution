import { StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { fetchSubscriptionCatalog, fetchSubscriptionUsage } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

async function load() {
  const [catalog, usage] = await Promise.all([fetchSubscriptionCatalog(), fetchSubscriptionUsage()]);
  return { catalog, usage };
}

const STATUS_TONE: Record<string, "good" | "bad" | "neutral"> = {
  active: "good",
  grace: "neutral",
  expired: "bad",
};

export default function AdminSubscriptionPlansScreen() {
  const { state, refreshing, onRefresh } = useScreenData(load);

  return (
    <ScreenShell title="Subscription Plans" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <>
          <View style={shellStyles.card}>
            <View style={shellStyles.listRowHeader}>
              <Text style={shellStyles.listRowPrimary}>Schools on a plan</Text>
              <Pill label={`${state.data.usage.activeSchools}/${state.data.usage.totalSchools} active`} tone="good" />
            </View>
          </View>

          <Text style={styles.sectionLabel}>Plan catalog</Text>
          <View style={shellStyles.card}>
            {state.data.catalog.length === 0 && <EmptyText>No plans configured.</EmptyText>}
            {state.data.catalog.map((plan) => (
              <View key={plan.code} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{plan.name}</Text>
                  <Text style={styles.amount}>₹{plan.amount} / {plan.term}</Text>
                </View>
                <Text style={shellStyles.listRowSecondary}>{plan.modules.join(", ")}</Text>
              </View>
            ))}
          </View>

          <Text style={styles.sectionLabel}>Schools</Text>
          <View style={shellStyles.card}>
            {state.data.usage.schools.length === 0 && <EmptyText>No schools found.</EmptyText>}
            {state.data.usage.schools.map((row) => (
              <View key={row.school_id} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{row.school}</Text>
                  <Pill label={row.status} tone={STATUS_TONE[row.status] ?? "neutral"} />
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  {row.plan} plan · {row.active_users} active user{row.active_users === 1 ? "" : "s"}
                </Text>
                {row.expires_at ? <Text style={shellStyles.listRowSecondary}>Expires {new Date(row.expires_at).toLocaleDateString()}</Text> : null}
                {row.grace_until ? <Text style={styles.graceText}>Grace until {new Date(row.grace_until).toLocaleDateString()}</Text> : null}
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
  amount: { fontSize: 12, fontWeight: "700", color: colors.primary },
  graceText: { fontSize: 11, color: colors.danger },
});
