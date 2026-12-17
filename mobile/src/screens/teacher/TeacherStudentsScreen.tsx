import { Text, View } from "react-native";
import { fetchMyStudents } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

export default function TeacherStudentsScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchMyStudents);

  return (
    <ScreenShell title="My Students" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No students in your classes yet.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((student) => (
            <View key={student.id} style={shellStyles.listRowStacked}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>
                  {student.user.first_name} {student.user.last_name}
                </Text>
                <Pill label={student.is_active ? "Active" : "Inactive"} tone={student.is_active ? "good" : "bad"} />
              </View>
              <Text style={shellStyles.listRowSecondary}>
                {student.classroom_name || "No classroom"} · Roll {student.roll_no} · Adm. {student.admission_no}
              </Text>
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}
