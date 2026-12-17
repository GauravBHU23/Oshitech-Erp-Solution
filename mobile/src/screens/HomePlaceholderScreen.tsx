import { Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { LinearGradient } from "expo-linear-gradient";
import { Ionicons } from "@expo/vector-icons";
import { useNavigation } from "@react-navigation/native";
import { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { useAuth } from "../auth/AuthContext";
import { colors, gradients } from "../theme/colors";
import { HomeStackParamList } from "../navigation/types";

type Nav = NativeStackNavigationProp<HomeStackParamList>;

/** Stands in for the role-based dashboards (Student/Parent, Teacher, Admin)
 * that come after the auth foundation — confirms login/session/logout work
 * end-to-end before any role screen is built. Stats/notices below are sample
 * data, not fetched from the backend; no dashboard API exists yet. */

const SAMPLE_STATS: { label: string; value: string; icon: keyof typeof Ionicons.glyphMap }[] = [
  { label: "Attendance", value: "96%", icon: "checkmark-done-circle" },
  { label: "Pending fees", value: "₹0", icon: "cash" },
  { label: "Notices", value: "3", icon: "megaphone" },
  { label: "Upcoming exams", value: "1", icon: "document-text" },
];

const SAMPLE_ACTIONS: { label: string; icon: keyof typeof Ionicons.glyphMap }[] = [
  { label: "Timetable", icon: "calendar" },
  { label: "Attendance", icon: "checkmark-done-circle" },
  { label: "Fee payments", icon: "cash" },
  { label: "Notices", icon: "megaphone" },
  { label: "Results", icon: "trophy" },
  { label: "Profile", icon: "person" },
];

export default function HomePlaceholderScreen() {
  const { user, logout } = useAuth();
  const navigation = useNavigation<Nav>();
  const { width } = useWindowDimensions();
  const contentMaxWidth = Math.min(width, 640);
  const statColumns = contentMaxWidth >= 480 ? 4 : 2;
  const actionColumns = contentMaxWidth >= 480 ? 3 : 2;
  const initials = user ? `${user.first_name?.[0] ?? ""}${user.last_name?.[0] ?? ""}`.toUpperCase() : "";

  return (
    <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
      <ScrollView contentContainerStyle={styles.scrollContent}>
        <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.hero}>
          <View style={[styles.profileRow, { maxWidth: contentMaxWidth, width: "100%", alignSelf: "center" }]}>
            <View style={styles.avatar}>
              <Text style={styles.avatarText}>{initials || "?"}</Text>
            </View>
            <View style={styles.profileInfo}>
              <Text style={styles.greeting}>
                {user ? `Welcome, ${user.first_name}` : "Welcome"}
              </Text>
              {user?.school ? <Text style={styles.schoolName}>{user.school}</Text> : null}
              {user?.role ? <Text style={styles.roleBadgeText}>{user.role.replace(/_/g, " ")}</Text> : null}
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

        <View style={[styles.content, { maxWidth: contentMaxWidth, width: "100%" }]}>
          <Text style={styles.sectionLabel}>Overview (sample data)</Text>
          <View style={styles.statGrid}>
            {SAMPLE_STATS.map((stat) => (
              <View
                key={stat.label}
                style={[styles.statCard, { width: `${100 / statColumns}%` }]}
              >
                <View style={styles.statCardInner}>
                  <View style={styles.statIconWrap}>
                    <Ionicons name={stat.icon} size={16} color={colors.primary} />
                  </View>
                  <Text style={styles.statValue}>{stat.value}</Text>
                  <Text style={styles.statLabel}>{stat.label}</Text>
                </View>
              </View>
            ))}
          </View>

          <Text style={styles.sectionLabel}>Quick actions</Text>
          <View style={styles.actionGrid}>
            {SAMPLE_ACTIONS.map((action) => {
              const isProfile = action.label === "Profile";
              return (
                <View key={action.label} style={[styles.actionCard, { width: `${100 / actionColumns}%` }]}>
                  <Pressable
                    style={styles.actionCardInner}
                    disabled={!isProfile}
                    onPress={isProfile ? () => navigation.navigate("Profile") : undefined}
                  >
                    <View style={styles.actionIconWrap}>
                      <Ionicons name={action.icon} size={18} color={colors.primary} />
                    </View>
                    <Text style={styles.actionText}>{action.label}</Text>
                    {!isProfile ? <Text style={styles.actionComingSoon}>Coming soon</Text> : null}
                  </Pressable>
                </View>
              );
            })}
          </View>

          {user && (
            <>
              <Text style={styles.sectionLabel}>Account details</Text>
              <View style={styles.card}>
                <Text style={styles.label}>Name</Text>
                <Text style={styles.value}>{user.first_name} {user.last_name}</Text>
                <Text style={styles.label}>Email</Text>
                <Text style={styles.value}>{user.email}</Text>
                {user.phone ? (
                  <>
                    <Text style={styles.label}>Phone</Text>
                    <Text style={styles.value}>{user.phone}</Text>
                  </>
                ) : null}
                <Text style={styles.label}>Role</Text>
                <Text style={styles.value}>{user.role}</Text>
              </View>
            </>
          )}

          <Pressable style={styles.button} onPress={() => void logout()}>
            <Text style={styles.buttonText}>Log out</Text>
          </Pressable>
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.background },
  scrollContent: { flexGrow: 1, paddingBottom: 48 },
  hero: { paddingTop: 20, paddingHorizontal: 20, paddingBottom: 28, borderBottomLeftRadius: 28, borderBottomRightRadius: 28 },
  content: { alignSelf: "center", width: "100%", padding: 20, marginTop: -8 },
  profileRow: { flexDirection: "row", alignItems: "center", gap: 14 },
  avatar: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: "rgba(255,255,255,0.2)",
    alignItems: "center",
    justifyContent: "center",
  },
  avatarText: { color: "#ffffff", fontSize: 20, fontWeight: "800" },
  profileInfo: { flex: 1 },
  greeting: { fontSize: 19, fontWeight: "800", color: "#ffffff" },
  schoolName: { fontSize: 13, color: "rgba(255,255,255,0.85)", marginTop: 2 },
  roleBadgeText: { fontSize: 11, color: "#ffffff", marginTop: 4, textTransform: "capitalize", fontWeight: "700" },
  headerActions: { flexDirection: "row", gap: 8 },
  logoutButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: "rgba(255,255,255,0.18)",
    alignItems: "center",
    justifyContent: "center",
  },
  sectionLabel: { fontSize: 13, fontWeight: "700", color: colors.textMuted, marginBottom: 10, marginTop: 16, textTransform: "uppercase", letterSpacing: 0.5 },
  statGrid: { flexDirection: "row", flexWrap: "wrap", marginHorizontal: -6, marginBottom: 12 },
  statCard: { padding: 6 },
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
  statValue: { fontSize: 20, fontWeight: "800", color: colors.text },
  statLabel: { fontSize: 11, color: colors.textMuted, marginTop: 4, fontWeight: "600" },
  actionGrid: { flexDirection: "row", flexWrap: "wrap", marginHorizontal: -6, marginBottom: 12 },
  actionCard: { padding: 6 },
  actionCardInner: {
    backgroundColor: colors.surface,
    borderRadius: 14,
    padding: 14,
    alignItems: "center",
    justifyContent: "center",
    minHeight: 84,
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.06,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 1,
  },
  actionIconWrap: {
    width: 32,
    height: 32,
    borderRadius: 10,
    backgroundColor: colors.infoBg,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 6,
  },
  actionText: { fontSize: 13, fontWeight: "700", color: colors.text, textAlign: "center" },
  actionComingSoon: { fontSize: 10, color: colors.textMuted, marginTop: 4 },
  card: {
    backgroundColor: colors.surface,
    borderRadius: 16,
    padding: 16,
    marginBottom: 20,
    gap: 2,
    width: "100%",
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.06,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 3 },
    elevation: 1,
  },
  label: { fontSize: 11, color: colors.textMuted, marginTop: 8 },
  value: { fontSize: 15, color: colors.text, fontWeight: "700" },
  button: {
    backgroundColor: colors.primary,
    borderRadius: 12,
    paddingVertical: 14,
    alignItems: "center",
    width: "100%",
    shadowColor: colors.primary,
    shadowOpacity: 0.3,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  buttonText: { color: colors.primaryText, fontSize: 15, fontWeight: "700" },
});
