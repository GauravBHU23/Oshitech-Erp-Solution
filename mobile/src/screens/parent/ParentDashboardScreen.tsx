import { useState } from "react";
import {
  ActivityIndicator,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  Text,
  useWindowDimensions,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { LinearGradient } from "expo-linear-gradient";
import { Ionicons } from "@expo/vector-icons";
import { useNavigation } from "@react-navigation/native";
import { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { useAuth } from "../../auth/AuthContext";
import { ChildPortal, fetchParentPortal } from "../../api/client";
import { useScreenData } from "../student/ScreenShell";
import { colors, gradients } from "../../theme/colors";
import { ParentStackParamList } from "../../navigation/types";

type Nav = NativeStackNavigationProp<ParentStackParamList>;

const CHILD_STAT_ICONS: (keyof typeof Ionicons.glyphMap)[] = ["checkmark-done-circle", "cash", "hourglass", "school"];

const QUICK_LINKS: { label: string; screen: keyof ParentStackParamList; icon: keyof typeof Ionicons.glyphMap }[] = [
  { label: "ID Cards", screen: "ParentIdCards", icon: "card" },
  { label: "Admit Cards", screen: "ParentAdmitCards", icon: "document-text" },
  { label: "Communication Hub", screen: "ParentCommunication", icon: "chatbubbles" },
  { label: "Teacher Appointments", screen: "ParentAppointments", icon: "calendar" },
];

function StatusPill({ label, tone }: { label: string; tone: "good" | "bad" | "neutral" }) {
  const toneStyle = tone === "good" ? styles.pillGood : tone === "bad" ? styles.pillBad : styles.pillNeutral;
  return (
    <View style={[styles.pill, toneStyle]}>
      <Text style={styles.pillText}>{label}</Text>
    </View>
  );
}

function feeStatusTone(status: string): "good" | "bad" | "neutral" {
  if (status === "paid") return "good";
  if (status === "overdue") return "bad";
  return "neutral";
}

function leaveStatusTone(statusCode: string): "good" | "bad" | "neutral" {
  if (statusCode === "approved") return "good";
  if (statusCode === "rejected") return "bad";
  return "neutral";
}

function ChildSection({ child, columns }: { child: ChildPortal; columns: number }) {
  return (
    <View>
      <View style={styles.headerCard}>
        <Text style={styles.childName}>{child.name}</Text>
        <Text style={styles.childMeta}>{child.school_name}</Text>
        <Text style={styles.childMeta}>
          Class {child.class_level} {child.classroom ? `· ${child.classroom}` : ""} · Roll {child.roll_no || "—"} · Admission {child.admission_no}
        </Text>
      </View>

      <View style={styles.statGrid}>
        <View style={[styles.statCard, { width: `${100 / columns}%` }]}>
          <View style={styles.statCardInner}>
            <View style={styles.statIconWrap}>
              <Ionicons name={CHILD_STAT_ICONS[0]} size={16} color={colors.primary} />
            </View>
            <Text style={styles.statValue}>{child.attendance.percentage != null ? `${child.attendance.percentage}%` : "—"}</Text>
            <Text style={styles.statLabel}>Attendance (30d)</Text>
          </View>
        </View>
        <View style={[styles.statCard, { width: `${100 / columns}%` }]}>
          <View style={styles.statCardInner}>
            <View style={[styles.statIconWrap, styles.statIconWrapSuccess]}>
              <Ionicons name={CHILD_STAT_ICONS[1]} size={16} color={colors.success} />
            </View>
            <Text style={styles.statValue}>₹{child.fees.paid}</Text>
            <Text style={styles.statLabel}>Fees paid</Text>
          </View>
        </View>
        <View style={[styles.statCard, { width: `${100 / columns}%` }]}>
          <View style={styles.statCardInner}>
            <View style={styles.statIconWrap}>
              <Ionicons name={CHILD_STAT_ICONS[2]} size={16} color={colors.primary} />
            </View>
            <Text style={styles.statValue}>₹{child.fees.balance}</Text>
            <Text style={styles.statLabel}>Fee balance</Text>
          </View>
        </View>
        <View style={[styles.statCard, { width: `${100 / columns}%` }]}>
          <View style={styles.statCardInner}>
            <View style={styles.statIconWrap}>
              <Ionicons name={CHILD_STAT_ICONS[3]} size={16} color={colors.primary} />
            </View>
            <Text style={styles.statValue}>{child.profile.course || child.class_level}</Text>
            <Text style={styles.statLabel}>Course / Year</Text>
          </View>
        </View>
      </View>

      <Text style={styles.sectionLabel}>Recent attendance</Text>
      <View style={styles.card}>
        {child.attendance_history.length === 0 ? (
          <Text style={styles.emptyText}>No attendance records yet.</Text>
        ) : (
          child.attendance_history.slice(0, 7).map((row, index) => (
            <View key={`${row.date}-${index}`} style={styles.listRow}>
              <Text style={styles.listRowPrimary}>{row.date}</Text>
              <StatusPill
                label={row.status}
                tone={row.status_code === "present" ? "good" : row.status_code === "absent" ? "bad" : "neutral"}
              />
            </View>
          ))
        )}
      </View>

      <Text style={styles.sectionLabel}>Homework & assignments</Text>
      <View style={styles.card}>
        {child.homework.length === 0 ? (
          <Text style={styles.emptyText}>No homework assigned recently.</Text>
        ) : (
          child.homework.map((hw, index) => (
            <View key={`${hw.title}-${index}`} style={styles.listRowStacked}>
              <Text style={styles.listRowPrimary}>{hw.title}</Text>
              <Text style={styles.listRowSecondary}>{hw.subject} · Due {hw.due_date}</Text>
              {hw.description ? <Text style={styles.listRowDescription}>{hw.description}</Text> : null}
            </View>
          ))
        )}
      </View>

      <Text style={styles.sectionLabel}>Fees & payments</Text>
      <View style={styles.card}>
        {child.fees.invoices.length === 0 ? (
          <Text style={styles.emptyText}>No fee invoices yet.</Text>
        ) : (
          child.fees.invoices.map((invoice) => (
            <View key={invoice.id} style={styles.listRowStacked}>
              <View style={styles.listRowHeader}>
                <Text style={styles.listRowPrimary}>{invoice.title}</Text>
                <StatusPill label={invoice.status} tone={feeStatusTone(invoice.status)} />
              </View>
              <Text style={styles.listRowSecondary}>
                ₹{invoice.paid} of ₹{invoice.amount} paid · Due {invoice.due_date}
              </Text>
            </View>
          ))
        )}
      </View>

      <Text style={styles.sectionLabel}>Leave applications</Text>
      <View style={styles.card}>
        {child.leave_requests.length === 0 ? (
          <Text style={styles.emptyText}>No leave applications.</Text>
        ) : (
          child.leave_requests.map((leave, index) => (
            <View key={`${leave.from_date}-${index}`} style={styles.listRowStacked}>
              <View style={styles.listRowHeader}>
                <Text style={styles.listRowPrimary}>{leave.from_date} – {leave.to_date}</Text>
                <StatusPill label={leave.status} tone={leaveStatusTone(leave.status_code)} />
              </View>
              {leave.reason ? <Text style={styles.listRowSecondary}>{leave.reason}</Text> : null}
            </View>
          ))
        )}
      </View>

      <Text style={styles.sectionLabel}>Exam schedule</Text>
      <View style={styles.card}>
        {child.exam_schedule.length === 0 ? (
          <Text style={styles.emptyText}>No upcoming exams scheduled.</Text>
        ) : (
          child.exam_schedule.map((exam, index) => (
            <View key={`${exam.exam}-${exam.subject}-${index}`} style={styles.listRow}>
              <View>
                <Text style={styles.listRowPrimary}>{exam.subject}</Text>
                <Text style={styles.listRowSecondary}>{exam.exam} · {exam.date}</Text>
              </View>
              <Text style={styles.listRowSecondary}>{exam.venue}</Text>
            </View>
          ))
        )}
      </View>

      <Text style={styles.sectionLabel}>Notices</Text>
      <View style={styles.card}>
        {child.notices.length === 0 ? (
          <Text style={styles.emptyText}>No notices right now.</Text>
        ) : (
          child.notices.map((notice, index) => (
            <View key={`${notice.title}-${index}`} style={styles.listRowStacked}>
              <View style={styles.listRowHeader}>
                <Text style={styles.listRowPrimary}>{notice.title}</Text>
                <StatusPill label={notice.category} tone="neutral" />
              </View>
              <Text style={styles.listRowDescription}>{notice.body}</Text>
            </View>
          ))
        )}
      </View>
    </View>
  );
}

export default function ParentDashboardScreen() {
  const { logout } = useAuth();
  const navigation = useNavigation<Nav>();
  const { width } = useWindowDimensions();
  const contentMaxWidth = Math.min(width, 640);
  const statColumns = contentMaxWidth >= 480 ? 4 : 2;

  const { state: portal, refreshing, onRefresh, reload: load } = useScreenData(fetchParentPortal);
  const [activeChildIndex, setActiveChildIndex] = useState(0);

  if (portal.status === "loading") {
    return (
      <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
        <View style={styles.centered}>
          <ActivityIndicator color={colors.primary} />
        </View>
      </SafeAreaView>
    );
  }

  if (portal.status === "error") {
    return (
      <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
        <View style={styles.centered}>
          <Text style={styles.errorText}>{portal.message}</Text>
          <Pressable style={styles.retryButton} onPress={() => void load()}>
            <Text style={styles.retryButtonText}>Retry</Text>
          </Pressable>
          <Pressable style={styles.retryButton} onPress={() => void logout()}>
            <Text style={styles.retryButtonText}>Log out</Text>
          </Pressable>
        </View>
      </SafeAreaView>
    );
  }

  const children = portal.data.children;
  if (children.length === 0) {
    return (
      <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
        <View style={styles.centered}>
          <Text style={styles.errorText}>No children are linked to this account yet.</Text>
          <Pressable style={styles.retryButton} onPress={() => void logout()}>
            <Text style={styles.retryButtonText}>Log out</Text>
          </Pressable>
        </View>
      </SafeAreaView>
    );
  }

  const activeChild = children[Math.min(activeChildIndex, children.length - 1)];

  return (
    <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
      <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.hero}>
        <View style={[styles.topRow, { maxWidth: contentMaxWidth, width: "100%", alignSelf: "center" }]}>
          <View>
            <Text style={styles.title}>Family Overview</Text>
            <View style={styles.badgeRow}>
              <Ionicons name="people" size={13} color="#ffffff" />
              <Text style={styles.subtitle}>Track your children&apos;s progress</Text>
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
      <ScrollView
        contentContainerStyle={styles.scrollContent}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => void onRefresh()} />}
      >
        <View style={[styles.content, { maxWidth: contentMaxWidth, width: "100%" }]}>
          {children.length > 1 && (
            <View style={styles.childTabs}>
              {children.map((child, index) => (
                <Pressable
                  key={child.id}
                  style={[styles.childTab, index === activeChildIndex && styles.childTabActive]}
                  onPress={() => setActiveChildIndex(index)}
                >
                  <Text style={[styles.childTabText, index === activeChildIndex && styles.childTabTextActive]}>
                    {child.name}
                  </Text>
                </Pressable>
              ))}
            </View>
          )}

          <Text style={styles.sectionLabel}>Quick access</Text>
          <View style={styles.linkGrid}>
            {QUICK_LINKS.map((link) => (
              <View key={link.screen} style={styles.linkTileOuter}>
                <Pressable
                  style={({ pressed }) => [styles.linkTile, pressed && styles.linkTilePressed]}
                  onPress={() => navigation.navigate(link.screen)}
                >
                  <View style={styles.linkIconWrap}>
                    <Ionicons name={link.icon} size={19} color={colors.primary} />
                  </View>
                  <Text style={styles.linkTileText}>{link.label}</Text>
                </Pressable>
              </View>
            ))}
          </View>

          <ChildSection child={activeChild} columns={statColumns} />
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.background },
  centered: { flex: 1, alignItems: "center", justifyContent: "center", padding: 24, gap: 16 },
  errorText: { fontSize: 14, color: colors.textMuted, textAlign: "center" },
  retryButton: {
    backgroundColor: colors.primary,
    borderRadius: 12,
    paddingVertical: 12,
    paddingHorizontal: 24,
    shadowColor: colors.primary,
    shadowOpacity: 0.3,
    shadowRadius: 8,
    shadowOffset: { width: 0, height: 3 },
    elevation: 2,
  },
  retryButtonText: { color: colors.primaryText, fontWeight: "700" },
  hero: { paddingTop: 20, paddingHorizontal: 20, paddingBottom: 28, borderBottomLeftRadius: 28, borderBottomRightRadius: 28 },
  topRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start" },
  title: { fontSize: 21, fontWeight: "800", color: "#ffffff" },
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
  scrollContent: { flexGrow: 1, alignItems: "center", padding: 20, paddingBottom: 48 },
  content: { alignSelf: "center", marginTop: -16 },
  childTabs: { flexDirection: "row", gap: 8, marginBottom: 16, flexWrap: "wrap" },
  childTab: { borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, borderRadius: 20, paddingVertical: 8, paddingHorizontal: 14 },
  childTabActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  childTabText: { fontSize: 13, color: colors.text, fontWeight: "600" },
  childTabTextActive: { color: colors.primaryText },
  headerCard: {
    backgroundColor: colors.surface,
    borderRadius: 16,
    padding: 16,
    marginBottom: 16,
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.08,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  childName: { fontSize: 18, fontWeight: "800", color: colors.text },
  childMeta: { fontSize: 12, color: colors.textMuted, marginTop: 4 },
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
  statIconWrapSuccess: { backgroundColor: colors.successBg },
  statValue: { fontSize: 18, fontWeight: "800", color: colors.text },
  statLabel: { fontSize: 11, color: colors.textMuted, marginTop: 4, fontWeight: "600" },
  sectionLabel: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.textMuted,
    marginBottom: 10,
    marginTop: 8,
    textTransform: "uppercase",
    letterSpacing: 0.5,
  },
  card: {
    backgroundColor: colors.surface,
    borderRadius: 16,
    padding: 16,
    marginBottom: 16,
    gap: 10,
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.06,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 3 },
    elevation: 1,
  },
  emptyText: { fontSize: 13, color: colors.textMuted },
  listRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  listRowStacked: { gap: 4 },
  listRowHeader: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  listRowPrimary: { fontSize: 14, fontWeight: "700", color: colors.text },
  listRowSecondary: { fontSize: 12, color: colors.textMuted },
  listRowDescription: { fontSize: 12, color: colors.textMuted, marginTop: 2 },
  pill: { borderRadius: 20, paddingVertical: 4, paddingHorizontal: 11 },
  pillGood: { backgroundColor: "#dcfce7" },
  pillBad: { backgroundColor: colors.dangerBg },
  pillNeutral: { backgroundColor: colors.infoBg },
  pillText: { fontSize: 11, fontWeight: "700", color: colors.text, textTransform: "capitalize" },
  linkGrid: { flexDirection: "row", flexWrap: "wrap", marginHorizontal: -6, marginBottom: 4 },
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
