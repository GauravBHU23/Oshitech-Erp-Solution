import { Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { LinearGradient } from "expo-linear-gradient";
import { Ionicons } from "@expo/vector-icons";
import { useNavigation } from "@react-navigation/native";
import { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { useAuth } from "../../auth/AuthContext";
import { colors, gradients } from "../../theme/colors";
import { StreAdminStackParamList } from "../../navigation/types";
import { fetchStreDashboard } from "../../api/client";
import { useScreenData } from "../student/ScreenShell";

type Nav = NativeStackNavigationProp<StreAdminStackParamList>;

const QUICK_LINKS: { label: string; screen: keyof StreAdminStackParamList; icon: keyof typeof Ionicons.glyphMap }[] = [
  { label: "Exams", screen: "StreAdminExams", icon: "ribbon" },
  { label: "Registrations", screen: "StreAdminRegistrations", icon: "people" },
  { label: "Results", screen: "StreAdminResults", icon: "trophy" },
  { label: "Support tickets", screen: "StreAdminSupport", icon: "help-buoy" },
  { label: "Notices", screen: "StreAdminNotices", icon: "megaphone" },
];

async function load() {
  return fetchStreDashboard();
}

export default function StreAdminHomeScreen() {
  const { user, logout } = useAuth();
  const navigation = useNavigation<Nav>();
  const { state, refreshing, onRefresh } = useScreenData(load);

  const name = (user as { first_name?: string } | null)?.first_name || "Exam Admin";
  const stats = state.status === "ready" ? state.data : null;

  return (
    <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
      <ScrollView
        contentContainerStyle={styles.scrollContent}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
      >
        <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.hero}>
          <View style={styles.topRow}>
            <View>
              <Text style={styles.greeting}>Hi, {name}</Text>
              <View style={styles.badgeRow}>
                <Ionicons name="ribbon" size={13} color="#ffffff" />
                <Text style={styles.subtitle}>Upcoming exam admin</Text>
              </View>
            </View>
            <View style={styles.headerActions}>
              <Pressable style={styles.logoutButton} onPress={() => navigation.navigate("Profile")} hitSlop={8}>
                <Ionicons name="person-circle-outline" size={20} color="#ffffff" />
              </Pressable>
              <Pressable style={styles.logoutButton} onPress={() => void logout()} hitSlop={8}>
                <Ionicons name="log-out-outline" size={20} color="#ffffff" />
              </Pressable>
            </View>
          </View>
        </LinearGradient>

        <View style={styles.body}>
          <View style={styles.statGrid}>
            <StatCard icon="ribbon" label="Exams" value={stats?.exams} />
            <StatCard icon="people" label="Registrations" value={stats?.registrations} />
            <StatCard icon="today" label="Today" value={stats?.today} />
            <StatCard icon="time" label="Payment pending" value={stats?.payment_pending} />
            <StatCard icon="hourglass" label="To verify" value={stats?.to_verify} />
            <StatCard icon="card" label="Paid" value={stats?.paid} accent="success" />
            <StatCard icon="document-text" label="Admit cards" value={stats?.admit_cards} accent="success" />
            <StatCard icon="help-buoy" label="Open tickets" value={stats?.support_open} />
          </View>

          {stats?.collected !== undefined && (
            <View style={styles.collectedCard}>
              <Text style={styles.collectedLabel}>Fees collected</Text>
              <Text style={styles.collectedValue}>₹{stats.collected}</Text>
            </View>
          )}

          {stats?.open_exam && (
            <View style={styles.collectedCard}>
              <Text style={styles.collectedLabel}>Open for registration</Text>
              <Text style={styles.openExamTitle}>{stats.open_exam.title} ({stats.open_exam.code})</Text>
              <Text style={styles.openExamMeta}>{stats.open_exam.registration_count} registered · last date {stats.open_exam.last_date}</Text>
            </View>
          )}

          <Text style={styles.sectionLabel}>Quick access</Text>
          <View style={styles.linkGrid}>
            {QUICK_LINKS.map((link) => (
              <View key={link.screen} style={styles.linkTileOuter}>
                <Pressable style={({ pressed }) => [styles.linkTile, pressed && styles.linkTilePressed]} onPress={() => navigation.navigate(link.screen)}>
                  <View style={styles.linkIconWrap}>
                    <Ionicons name={link.icon} size={19} color={colors.primary} />
                  </View>
                  <Text style={styles.linkTileText}>{link.label}</Text>
                </Pressable>
              </View>
            ))}
          </View>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

function StatCard({
  icon,
  label,
  value,
  accent,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  label: string;
  value: number | undefined;
  accent?: "success";
}) {
  return (
    <View style={styles.statCard}>
      <View style={styles.statCardInner}>
        <View style={[styles.statIconWrap, accent === "success" && styles.statIconWrapSuccess]}>
          <Ionicons name={icon} size={16} color={accent === "success" ? colors.success : colors.primary} />
        </View>
        <Text style={styles.statValue}>{value ?? "—"}</Text>
        <Text style={styles.statLabel}>{label}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.background },
  scrollContent: { paddingBottom: 48 },
  hero: { paddingTop: 20, paddingHorizontal: 20, paddingBottom: 36, borderBottomLeftRadius: 28, borderBottomRightRadius: 28 },
  topRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" },
  greeting: { fontSize: 21, fontWeight: "800", color: "#ffffff" },
  badgeRow: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: 6 },
  subtitle: { fontSize: 12, color: "rgba(255,255,255,0.85)", fontWeight: "600" },
  headerActions: { flexDirection: "row", gap: 8 },
  logoutButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: "rgba(255,255,255,0.18)",
    alignItems: "center",
    justifyContent: "center",
  },
  body: { padding: 20, marginTop: -20 },
  statGrid: { flexDirection: "row", flexWrap: "wrap", marginHorizontal: -6, marginBottom: 8 },
  statCard: { width: "50%", padding: 6 },
  statCardInner: {
    backgroundColor: colors.surface,
    borderRadius: 14,
    padding: 14,
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.06,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 1,
  },
  statIconWrap: {
    width: 30,
    height: 30,
    borderRadius: 9,
    backgroundColor: colors.infoBg,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 8,
  },
  statIconWrapSuccess: { backgroundColor: colors.successBg },
  statValue: { fontSize: 20, fontWeight: "800", color: colors.text },
  statLabel: { fontSize: 11, color: colors.textMuted, marginTop: 4, fontWeight: "600" },
  collectedCard: {
    backgroundColor: colors.surface,
    borderRadius: 14,
    padding: 16,
    marginBottom: 8,
    marginTop: 2,
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.06,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 1,
  },
  collectedLabel: { fontSize: 11, color: colors.textMuted, fontWeight: "700", textTransform: "uppercase", letterSpacing: 0.5 },
  collectedValue: { fontSize: 22, fontWeight: "800", color: colors.text, marginTop: 4 },
  openExamTitle: { fontSize: 15, fontWeight: "700", color: colors.text, marginTop: 4 },
  openExamMeta: { fontSize: 12, color: colors.textMuted, marginTop: 2 },
  sectionLabel: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.textMuted,
    marginBottom: 10,
    marginTop: 16,
    textTransform: "uppercase",
    letterSpacing: 0.5,
  },
  linkGrid: { flexDirection: "row", flexWrap: "wrap", marginHorizontal: -6 },
  linkTileOuter: { width: "50%", padding: 6 },
  linkTile: {
    backgroundColor: colors.surface,
    borderRadius: 14,
    padding: 14,
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.06,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 1,
  },
  linkTilePressed: { opacity: 0.85 },
  linkIconWrap: {
    width: 34,
    height: 34,
    borderRadius: 10,
    backgroundColor: colors.infoBg,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 8,
  },
  linkTileText: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.text,
  },
});
