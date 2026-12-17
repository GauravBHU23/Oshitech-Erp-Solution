import { useEffect, useState } from "react";
import { NavigationContainer } from "@react-navigation/native";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import * as SplashScreen from "expo-splash-screen";
import { ActivityIndicator, Animated, Easing, StyleSheet, View } from "react-native";
import { useAuth } from "../auth/AuthContext";
import PortalSelectScreen from "../screens/auth/PortalSelectScreen";
import LoginScreenRoute from "../screens/auth/LoginScreenRoute";
import RegistrationScreen from "../screens/auth/RegistrationScreen";
import HomePlaceholderScreen from "../screens/HomePlaceholderScreen";
import ParentDashboardScreen from "../screens/parent/ParentDashboardScreen";
import ParentCommunicationScreen from "../screens/parent/ParentCommunicationScreen";
import ParentAppointmentsScreen from "../screens/parent/ParentAppointmentsScreen";
import StudentHomeScreen from "../screens/student/StudentHomeScreen";
import StudentAttendanceScreen from "../screens/student/StudentAttendanceScreen";
import StudentHomeworkScreen from "../screens/student/StudentHomeworkScreen";
import StudentTimetableScreen from "../screens/student/StudentTimetableScreen";
import StudentFeesScreen from "../screens/student/StudentFeesScreen";
import StudentExamsScreen from "../screens/student/StudentExamsScreen";
import StudentResultsScreen from "../screens/student/StudentResultsScreen";
import StudentAdmitCardsScreen from "../screens/student/StudentAdmitCardsScreen";
import StudentIdCardScreen from "../screens/student/StudentIdCardScreen";
import StudentLeaveScreen from "../screens/student/StudentLeaveScreen";
import StudentNoticesScreen from "../screens/student/StudentNoticesScreen";
import StudentLibraryScreen from "../screens/student/StudentLibraryScreen";
import StudentReportCardScreen from "../screens/student/StudentReportCardScreen";
import StudentRateTeachersScreen from "../screens/student/StudentRateTeachersScreen";
import TeacherHomeScreen from "../screens/teacher/TeacherHomeScreen";
import TeacherClassesScreen from "../screens/teacher/TeacherClassesScreen";
import TeacherStudentsScreen from "../screens/teacher/TeacherStudentsScreen";
import TeacherAttendanceScreen from "../screens/teacher/TeacherAttendanceScreen";
import TeacherHomeworkScreen from "../screens/teacher/TeacherHomeworkScreen";
import TeacherMarksEntryScreen from "../screens/teacher/TeacherMarksEntryScreen";
import TeacherTimetableScreen from "../screens/teacher/TeacherTimetableScreen";
import TeacherLibraryScreen from "../screens/teacher/TeacherLibraryScreen";
import CommunicationHubScreen from "../screens/teacher/CommunicationHubScreen";
import AdminHomeScreen from "../screens/admin/AdminHomeScreen";
import AdminTeachersScreen from "../screens/admin/AdminTeachersScreen";
import AdminStudentsScreen from "../screens/admin/AdminStudentsScreen";
import AdminAcademicsScreen from "../screens/admin/AdminAcademicsScreen";
import AdminAttendanceScreen from "../screens/admin/AdminAttendanceScreen";
import AdminFeesScreen from "../screens/admin/AdminFeesScreen";
import AdminExamsScreen from "../screens/admin/AdminExamsScreen";
import AdminNoticesScreen from "../screens/admin/AdminNoticesScreen";
import AdminIdCardsScreen from "../screens/admin/AdminIdCardsScreen";
import AdminLibraryScreen from "../screens/admin/AdminLibraryScreen";
import AdminCommunicationScreen from "../screens/admin/AdminCommunicationScreen";
import AdminTeacherRatingsScreen from "../screens/admin/AdminTeacherRatingsScreen";
import AdminAuditLogsScreen from "../screens/admin/AdminAuditLogsScreen";
import AdminSecurityScreen from "../screens/admin/AdminSecurityScreen";
import AdminSupportInboxScreen from "../screens/admin/AdminSupportInboxScreen";
import AdminParentAccessScreen from "../screens/admin/AdminParentAccessScreen";
import AdminScheduledReportsScreen from "../screens/admin/AdminScheduledReportsScreen";
import AdminPromoteStudentsScreen from "../screens/admin/AdminPromoteStudentsScreen";
import AdminStudentDocumentsScreen from "../screens/admin/AdminStudentDocumentsScreen";
import AdminAccountsStaffScreen from "../screens/admin/AdminAccountsStaffScreen";
import AdminImportStudentsScreen from "../screens/admin/AdminImportStudentsScreen";
import AdminSubscriptionPlansScreen from "../screens/admin/AdminSubscriptionPlansScreen";
import AccountantHomeScreen from "../screens/accountant/AccountantHomeScreen";
import AccountantFeeStructuresScreen from "../screens/accountant/AccountantFeeStructuresScreen";
import AccountantInvoicesScreen from "../screens/accountant/AccountantInvoicesScreen";
import AccountantPaymentsScreen from "../screens/accountant/AccountantPaymentsScreen";
import ExamControllerHomeScreen from "../screens/examcontroller/ExamControllerHomeScreen";
import ExamControllerExamsScreen from "../screens/examcontroller/ExamControllerExamsScreen";
import ExamControllerSchedulesScreen from "../screens/examcontroller/ExamControllerSchedulesScreen";
import ExamControllerResultsScreen from "../screens/examcontroller/ExamControllerResultsScreen";
import ExamControllerAdmitCardsScreen from "../screens/examcontroller/ExamControllerAdmitCardsScreen";
import StreAdminHomeScreen from "../screens/streadmin/StreAdminHomeScreen";
import StreAdminExamsScreen from "../screens/streadmin/StreAdminExamsScreen";
import StreAdminRegistrationsScreen from "../screens/streadmin/StreAdminRegistrationsScreen";
import StreAdminResultsScreen from "../screens/streadmin/StreAdminResultsScreen";
import StreAdminSupportScreen from "../screens/streadmin/StreAdminSupportScreen";
import StreAdminNoticesScreen from "../screens/streadmin/StreAdminNoticesScreen";
import ProfileScreen from "../screens/account/ProfileScreen";
import ChangePasswordScreen from "../screens/account/ChangePasswordScreen";
import { colors } from "../theme/colors";
import {
  AccountantStackParamList,
  AdminStackParamList,
  AuthStackParamList,
  ExamControllerStackParamList,
  HomeStackParamList,
  ParentStackParamList,
  StreAdminStackParamList,
  StudentStackParamList,
  TeacherStackParamList,
} from "./types";

const AuthStack = createNativeStackNavigator<AuthStackParamList>();
const HomeStack = createNativeStackNavigator<HomeStackParamList>();
const StudentStack = createNativeStackNavigator<StudentStackParamList>();
const TeacherStack = createNativeStackNavigator<TeacherStackParamList>();
const AdminStack = createNativeStackNavigator<AdminStackParamList>();
const AccountantStack = createNativeStackNavigator<AccountantStackParamList>();
const ExamControllerStack = createNativeStackNavigator<ExamControllerStackParamList>();
const ParentStack = createNativeStackNavigator<ParentStackParamList>();
const StreAdminStack = createNativeStackNavigator<StreAdminStackParamList>();

function AuthNavigator() {
  return (
    <AuthStack.Navigator screenOptions={{ headerShown: false }}>
      <AuthStack.Screen name="PortalSelect" component={PortalSelectScreen} />
      <AuthStack.Screen name="Login" component={LoginScreenRoute} />
      <AuthStack.Screen name="Register" component={RegistrationScreen} />
    </AuthStack.Navigator>
  );
}

function StudentNavigator() {
  return (
    <StudentStack.Navigator screenOptions={{ headerShown: false }}>
      <StudentStack.Screen name="StudentHome" component={StudentHomeScreen} />
      <StudentStack.Screen name="StudentAttendance" component={StudentAttendanceScreen} />
      <StudentStack.Screen name="StudentHomework" component={StudentHomeworkScreen} />
      <StudentStack.Screen name="StudentTimetable" component={StudentTimetableScreen} />
      <StudentStack.Screen name="StudentFees" component={StudentFeesScreen} />
      <StudentStack.Screen name="StudentExams" component={StudentExamsScreen} />
      <StudentStack.Screen name="StudentResults" component={StudentResultsScreen} />
      <StudentStack.Screen name="StudentAdmitCards" component={StudentAdmitCardsScreen} />
      <StudentStack.Screen name="StudentIdCard" component={StudentIdCardScreen} />
      <StudentStack.Screen name="StudentLeave" component={StudentLeaveScreen} />
      <StudentStack.Screen name="StudentNotices" component={StudentNoticesScreen} />
      <StudentStack.Screen name="StudentLibrary" component={StudentLibraryScreen} />
      <StudentStack.Screen name="StudentReportCard" component={StudentReportCardScreen} />
      <StudentStack.Screen name="StudentRateTeachers" component={StudentRateTeachersScreen} />
      <StudentStack.Screen name="Profile" component={ProfileScreen} />
      <StudentStack.Screen name="ChangePassword" component={ChangePasswordScreen} />
    </StudentStack.Navigator>
  );
}

function TeacherNavigator() {
  return (
    <TeacherStack.Navigator screenOptions={{ headerShown: false }}>
      <TeacherStack.Screen name="TeacherHome" component={TeacherHomeScreen} />
      <TeacherStack.Screen name="TeacherClasses" component={TeacherClassesScreen} />
      <TeacherStack.Screen name="TeacherStudents" component={TeacherStudentsScreen} />
      <TeacherStack.Screen name="TeacherAttendance" component={TeacherAttendanceScreen} />
      <TeacherStack.Screen name="TeacherHomework" component={TeacherHomeworkScreen} />
      <TeacherStack.Screen name="TeacherMarksEntry" component={TeacherMarksEntryScreen} />
      <TeacherStack.Screen name="TeacherTimetable" component={TeacherTimetableScreen} />
      <TeacherStack.Screen name="TeacherLeave" component={StudentLeaveScreen} />
      <TeacherStack.Screen name="TeacherNotices" component={StudentNoticesScreen} />
      <TeacherStack.Screen name="TeacherIdCard" component={StudentIdCardScreen} />
      <TeacherStack.Screen name="TeacherLibrary" component={TeacherLibraryScreen} />
      <TeacherStack.Screen name="TeacherCommunication" component={CommunicationHubScreen} />
      <TeacherStack.Screen name="Profile" component={ProfileScreen} />
      <TeacherStack.Screen name="ChangePassword" component={ChangePasswordScreen} />
    </TeacherStack.Navigator>
  );
}

function AdminNavigator() {
  return (
    <AdminStack.Navigator screenOptions={{ headerShown: false }}>
      <AdminStack.Screen name="AdminHome" component={AdminHomeScreen} />
      <AdminStack.Screen name="AdminTeachers" component={AdminTeachersScreen} />
      <AdminStack.Screen name="AdminStudents" component={AdminStudentsScreen} />
      <AdminStack.Screen name="AdminAcademics" component={AdminAcademicsScreen} />
      <AdminStack.Screen name="AdminAttendance" component={AdminAttendanceScreen} />
      <AdminStack.Screen name="AdminFees" component={AdminFeesScreen} />
      <AdminStack.Screen name="AdminExams" component={AdminExamsScreen} />
      <AdminStack.Screen name="AdminNotices" component={AdminNoticesScreen} />
      <AdminStack.Screen name="AdminIdCards" component={AdminIdCardsScreen} />
      <AdminStack.Screen name="AdminLibrary" component={AdminLibraryScreen} />
      <AdminStack.Screen name="AdminCommunication" component={AdminCommunicationScreen} />
      <AdminStack.Screen name="AdminTeacherRatings" component={AdminTeacherRatingsScreen} />
      <AdminStack.Screen name="AdminAuditLogs" component={AdminAuditLogsScreen} />
      <AdminStack.Screen name="AdminSecurity" component={AdminSecurityScreen} />
      <AdminStack.Screen name="AdminSupportInbox" component={AdminSupportInboxScreen} />
      <AdminStack.Screen name="AdminParentAccess" component={AdminParentAccessScreen} />
      <AdminStack.Screen name="AdminScheduledReports" component={AdminScheduledReportsScreen} />
      <AdminStack.Screen name="AdminPromoteStudents" component={AdminPromoteStudentsScreen} />
      <AdminStack.Screen name="AdminStudentDocuments" component={AdminStudentDocumentsScreen} />
      <AdminStack.Screen name="AdminAccountsStaff" component={AdminAccountsStaffScreen} />
      <AdminStack.Screen name="AdminImportStudents" component={AdminImportStudentsScreen} />
      <AdminStack.Screen name="AdminSubscriptionPlans" component={AdminSubscriptionPlansScreen} />
      <AdminStack.Screen name="Profile" component={ProfileScreen} />
      <AdminStack.Screen name="ChangePassword" component={ChangePasswordScreen} />
    </AdminStack.Navigator>
  );
}

function AccountantNavigator() {
  return (
    <AccountantStack.Navigator screenOptions={{ headerShown: false }}>
      <AccountantStack.Screen name="AccountantHome" component={AccountantHomeScreen} />
      <AccountantStack.Screen name="AccountantFeeStructures" component={AccountantFeeStructuresScreen} />
      <AccountantStack.Screen name="AccountantInvoices" component={AccountantInvoicesScreen} />
      <AccountantStack.Screen name="AccountantPayments" component={AccountantPaymentsScreen} />
      <AccountantStack.Screen name="Profile" component={ProfileScreen} />
      <AccountantStack.Screen name="ChangePassword" component={ChangePasswordScreen} />
    </AccountantStack.Navigator>
  );
}

function ExamControllerNavigator() {
  return (
    <ExamControllerStack.Navigator screenOptions={{ headerShown: false }}>
      <ExamControllerStack.Screen name="ExamControllerHome" component={ExamControllerHomeScreen} />
      <ExamControllerStack.Screen name="ExamControllerExams" component={ExamControllerExamsScreen} />
      <ExamControllerStack.Screen name="ExamControllerSchedules" component={ExamControllerSchedulesScreen} />
      <ExamControllerStack.Screen name="ExamControllerResults" component={ExamControllerResultsScreen} />
      <ExamControllerStack.Screen name="ExamControllerAdmitCards" component={ExamControllerAdmitCardsScreen} />
      <ExamControllerStack.Screen name="Profile" component={ProfileScreen} />
      <ExamControllerStack.Screen name="ChangePassword" component={ChangePasswordScreen} />
    </ExamControllerStack.Navigator>
  );
}

function ParentNavigator() {
  return (
    <ParentStack.Navigator screenOptions={{ headerShown: false }}>
      <ParentStack.Screen name="ParentHome" component={ParentDashboardScreen} />
      <ParentStack.Screen name="ParentIdCards" component={StudentIdCardScreen} />
      <ParentStack.Screen name="ParentAdmitCards" component={StudentAdmitCardsScreen} />
      <ParentStack.Screen name="ParentCommunication" component={ParentCommunicationScreen} />
      <ParentStack.Screen name="ParentAppointments" component={ParentAppointmentsScreen} />
      <ParentStack.Screen name="Profile" component={ProfileScreen} />
      <ParentStack.Screen name="ChangePassword" component={ChangePasswordScreen} />
    </ParentStack.Navigator>
  );
}

function StreAdminNavigator() {
  return (
    <StreAdminStack.Navigator screenOptions={{ headerShown: false }}>
      <StreAdminStack.Screen name="StreAdminHome" component={StreAdminHomeScreen} />
      <StreAdminStack.Screen name="StreAdminExams" component={StreAdminExamsScreen} />
      <StreAdminStack.Screen name="StreAdminRegistrations" component={StreAdminRegistrationsScreen} />
      <StreAdminStack.Screen name="StreAdminResults" component={StreAdminResultsScreen} />
      <StreAdminStack.Screen name="StreAdminSupport" component={StreAdminSupportScreen} />
      <StreAdminStack.Screen name="StreAdminNotices" component={StreAdminNoticesScreen} />
      <StreAdminStack.Screen name="Profile" component={ProfileScreen} />
      <StreAdminStack.Screen name="ChangePassword" component={ChangePasswordScreen} />
    </StreAdminStack.Navigator>
  );
}

function HomeNavigator({ role }: { role: string }) {
  if (role === "student") {
    return <StudentNavigator />;
  }
  if (role === "teacher") {
    return <TeacherNavigator />;
  }
  if (role === "school_admin" || role === "super_admin") {
    return <AdminNavigator />;
  }
  if (role === "accountant") {
    return <AccountantNavigator />;
  }
  if (role === "exam_controller") {
    return <ExamControllerNavigator />;
  }
  if (role === "parent") {
    return <ParentNavigator />;
  }
  if (role === "stre_admin") {
    return <StreAdminNavigator />;
  }
  return (
    <HomeStack.Navigator screenOptions={{ headerShown: false }}>
      <HomeStack.Screen name="Home" component={HomePlaceholderScreen} />
      <HomeStack.Screen name="Profile" component={ProfileScreen} />
      <HomeStack.Screen name="ChangePassword" component={ChangePasswordScreen} />
    </HomeStack.Navigator>
  );
}

function LoadingScreen() {
  // Hides the native splash once this JS screen has painted, so the
  // transition from native splash to here is seamless and nothing goes
  // blank in between.
  useEffect(() => {
    void SplashScreen.hideAsync();
  }, []);

  const [fade] = useState(() => new Animated.Value(0));
  const [scale] = useState(() => new Animated.Value(0.8));
  const [pulse] = useState(() => new Animated.Value(1));

  useEffect(() => {
    const intro = Animated.parallel([
      Animated.timing(fade, { toValue: 1, duration: 450, easing: Easing.out(Easing.cubic), useNativeDriver: true }),
      Animated.spring(scale, { toValue: 1, friction: 6, tension: 60, useNativeDriver: true }),
    ]);
    const loop = Animated.loop(Animated.sequence([
      Animated.timing(pulse, { toValue: 1.06, duration: 900, easing: Easing.inOut(Easing.sin), useNativeDriver: true }),
      Animated.timing(pulse, { toValue: 1, duration: 900, easing: Easing.inOut(Easing.sin), useNativeDriver: true }),
    ]));
    intro.start(({ finished }) => {
      if (finished) loop.start();
    });
    return () => {
      intro.stop();
      loop.stop();
    };
  }, [fade, scale, pulse]);

  return (
    <View style={styles.loadingContainer}>
      <Animated.Image
        source={require("../../assets/splash-icon.png")}
        style={[styles.loadingLogo, { opacity: fade, transform: [{ scale: Animated.multiply(scale, pulse) }] }]}
        resizeMode="contain"
      />
      <Animated.Text style={[styles.loadingAppName, { opacity: fade }]}>Oshitech ERP</Animated.Text>
      <ActivityIndicator color={colors.primary} style={styles.loadingSpinner} />
    </View>
  );
}

export default function RootNavigator() {
  const { user, loading } = useAuth();

  if (loading) {
    return <LoadingScreen />;
  }

  return (
    <NavigationContainer>
      {user ? <HomeNavigator role={user.role} /> : <AuthNavigator />}
    </NavigationContainer>
  );
}

const styles = StyleSheet.create({
  loadingContainer: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.background },
  loadingLogo: { width: 96, height: 96, marginBottom: 16 },
  loadingAppName: { fontSize: 18, fontWeight: "700", color: colors.text, marginBottom: 24 },
  loadingSpinner: { marginTop: 4 },
});
