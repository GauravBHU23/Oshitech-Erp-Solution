export type AuthStackParamList = {
  PortalSelect: undefined;
  Login: { portalSlug: string };
  Register: { role: "student" | "teacher" };
};

export type RootStackParamList = {
  Auth: undefined;
  Home: undefined;
};

export type AccountStackScreens = {
  Profile: undefined;
  ChangePassword: undefined;
};

export type StudentStackParamList = AccountStackScreens & {
  StudentHome: undefined;
  StudentAttendance: undefined;
  StudentHomework: undefined;
  StudentTimetable: undefined;
  StudentFees: undefined;
  StudentExams: undefined;
  StudentResults: undefined;
  StudentAdmitCards: undefined;
  StudentIdCard: undefined;
  StudentLeave: undefined;
  StudentNotices: undefined;
  StudentLibrary: undefined;
  StudentReportCard: undefined;
  StudentRateTeachers: undefined;
};

export type TeacherStackParamList = AccountStackScreens & {
  TeacherHome: undefined;
  TeacherClasses: undefined;
  TeacherStudents: undefined;
  TeacherAttendance: undefined;
  TeacherHomework: undefined;
  TeacherMarksEntry: undefined;
  TeacherTimetable: undefined;
  TeacherLeave: undefined;
  TeacherNotices: undefined;
  TeacherIdCard: undefined;
  TeacherLibrary: undefined;
  TeacherCommunication: undefined;
};

export type AdminStackParamList = AccountStackScreens & {
  AdminHome: undefined;
  AdminTeachers: undefined;
  AdminStudents: undefined;
  AdminAcademics: undefined;
  AdminAttendance: undefined;
  AdminFees: undefined;
  AdminExams: undefined;
  AdminNotices: undefined;
  AdminIdCards: undefined;
  AdminLibrary: undefined;
  AdminCommunication: undefined;
  AdminTeacherRatings: undefined;
  AdminAuditLogs: undefined;
  AdminSecurity: undefined;
  AdminSupportInbox: undefined;
  AdminParentAccess: undefined;
  AdminScheduledReports: undefined;
  AdminPromoteStudents: undefined;
  AdminStudentDocuments: undefined;
  AdminAccountsStaff: undefined;
  AdminImportStudents: undefined;
  AdminSubscriptionPlans: undefined;
};

export type AccountantStackParamList = AccountStackScreens & {
  AccountantHome: undefined;
  AccountantFeeStructures: undefined;
  AccountantInvoices: undefined;
  AccountantPayments: undefined;
};

export type ParentStackParamList = AccountStackScreens & {
  ParentHome: undefined;
  ParentIdCards: undefined;
  ParentAdmitCards: undefined;
  ParentCommunication: undefined;
  ParentAppointments: undefined;
};

export type ExamControllerStackParamList = AccountStackScreens & {
  ExamControllerHome: undefined;
  ExamControllerExams: undefined;
  ExamControllerSchedules: undefined;
  ExamControllerResults: undefined;
  ExamControllerAdmitCards: undefined;
};

export type HomeStackParamList = AccountStackScreens & {
  Home: undefined;
};

export type StreAdminStackParamList = AccountStackScreens & {
  StreAdminHome: undefined;
  StreAdminExams: undefined;
  StreAdminRegistrations: undefined;
  StreAdminResults: undefined;
  StreAdminSupport: undefined;
  StreAdminNotices: undefined;
};
