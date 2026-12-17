import { Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { LinearGradient } from "expo-linear-gradient";
import { Ionicons } from "@expo/vector-icons";
import { useNavigation } from "@react-navigation/native";
import { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { useAuth } from "../../auth/AuthContext";
import { colors, gradients } from "../../theme/colors";
import { AdminStackParamList } from "../../navigation/types";
import { fetchAdminOverview } from "../../api/client";
import { useScreenData } from "../student/ScreenShell";

type Nav = NativeStackNavigationProp<AdminStackParamList>;

const QUICK_LINKS: { label: string; screen: keyof AdminStackParamList; icon: keyof typeof Ionicons.glyphMap }[] = [
  { label: "Teachers", screen: "AdminTeachers", icon: "easel" },
  { label: "Students", screen: "AdminStudents", icon: "school" },
  { label: "Academics Setup", screen: "AdminAcademics", icon: "library" },
  { label: "Attendance", screen: "AdminAttendance", icon: "checkmark-done-circle" },
  { label: "Fees", screen: "AdminFees", icon: "cash" },
  { label: "Exams", screen: "AdminExams", icon: "document-text" },
  { label: "Notices", screen: "AdminNotices", icon: "megaphone" },
  { label: "ID Cards", screen: "AdminIdCards", icon: "card" },
  { label: "Library", screen: "AdminLibrary", icon: "book" },
  { label: "Communication Hub", screen: "AdminCommunication", icon: "chatbubbles" },
  { label: "Teacher Ratings", screen: "AdminTeacherRatings", icon: "star" },
  { label: "Audit Logs", screen: "AdminAuditLogs", icon: "time" },
  { label: "Support Inbox", screen: "AdminSupportInbox", icon: "help-buoy" },
  { label: "Scheduled Reports", screen: "AdminScheduledReports", icon: "mail-unread" },
  { label: "Promote Students", screen: "AdminPromoteStudents", icon: "arrow-up-circle" },
  { label: "Student Documents", screen: "AdminStudentDocuments", icon: "folder-open" },
  { label: "Import Students", screen: "AdminImportStudents", icon: "cloud-upload" },
];

const SUPER_ADMIN_QUICK_LINKS: { label: string; screen: keyof AdminStackParamList; icon: keyof typeof Ionicons.glyphMap }[] = [
  { label: "Security", screen: "AdminSecurity", icon: "shield-checkmark" },
  { label: "Accounts Staff", screen: "AdminAccountsStaff", icon: "person-add" },
  { label: "Subscription Plans", screen: "AdminSubscriptionPlans", icon: "pricetag" },
];

const SCHOOL_ADMIN_QUICK_LINKS: { label: string; screen: keyof AdminStackParamList; icon: keyof typeof Ionicons.glyphMap }[] = [
  { label: "Parent Access", screen: "AdminParentAccess", icon: "people-circle" },
];

export default function AdminHomeScreen() {
  const { user, logout } = useAuth();
  const navigation = useNavigation<Nav>();
  const { state, refreshing, onRefresh } = useScreenData(fetchAdminOverview);

  const name = (user as { first_name?: string } | null)?.first_name || "Admin";
  const isSuperAdmin = (user as { role?: string } | null)?.role === "super_admin";
  const overview = state.status === "ready" ? state.data : null;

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
                <Ionicons name={isSuperAdmin ? "shield-checkmark" : "business"} size={13} color="#ffffff" />
                <Text style={styles.subtitle}>{isSuperAdmin ? "Super admin dashboard" : "School admin dashboard"}</Text>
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
            <StatCard icon="people" label="Students" value={overview?.students.total} sub={overview ? `${overview.students.active} active` : undefined} />
            <StatCard icon="easel" label="Teachers" value={overview?.teachers.total} sub={overview ? `${overview.teachers.active} active` : undefined} />
            <StatCard icon="library" label="Classrooms" value={overview?.academics.classrooms} />
            <StatCard icon="document-text" label="Exams" value={overview?.academics.exams} />
            <StatCard icon="hourglass" label="Pending Registrations" value={overview?.pending_registrations.total} />
            <StatCard icon="checkmark-done-circle" label="Attendance Rate (30d)" value={overview ? Math.round(overview.analytics.attendance_last_30_days.rate) : undefined} suffix="%" />
            <StatCard icon="cash" label="Fees Collected" value={overview ? Math.round(Number(overview.analytics.fees.collected)) : undefined} prefix="₹" accent="success" />
            <StatCard icon="receipt" label="Fees Invoiced" value={overview ? Math.round(Number(overview.analytics.fees.invoiced)) : undefined} prefix="₹" />
          </View>

          <Text style={styles.sectionLabel}>Quick access</Text>
          <View style={styles.linkGrid}>
            {[
              ...QUICK_LINKS,
              ...(isSuperAdmin ? SUPER_ADMIN_QUICK_LINKS : SCHOOL_ADMIN_QUICK_LINKS),
            ].map((link) => (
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
  sub,
  prefix,
  suffix,
  accent,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  label: string;
  value: number | undefined;
  sub?: string;
  prefix?: string;
  suffix?: string;
  accent?: "success";
}) {
  return (
    <View style={styles.statCard}>
      <View style={styles.statCardInner}>
        <View style={[styles.statIconWrap, accent === "success" && styles.statIconWrapSuccess]}>
          <Ionicons name={icon} size={16} color={accent === "success" ? colors.success : colors.primary} />
        </View>
        <Text style={styles.statValue}>{value === undefined ? "—" : `${prefix ?? ""}${value}${suffix ?? ""}`}</Text>
        <Text style={styles.statLabel}>{label}</Text>
        {sub ? <Text style={styles.statSub}>{sub}</Text> : null}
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
  statSub: { fontSize: 10, color: colors.textMuted, marginTop: 2 },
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
