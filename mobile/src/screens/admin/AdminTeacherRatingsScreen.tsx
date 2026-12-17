import { StyleSheet, Text, View } from "react-native";
import { fetchAllTeacherRatings } from "../../api/client";
import { EmptyText, ScreenShell, shellStyles, useScreenData } from "../student/ScreenShell";

export default function AdminTeacherRatingsScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchAllTeacherRatings);

  return (
    <ScreenShell title="Teacher Ratings" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && (
        <View style={shellStyles.card}>
          {state.data.length === 0 ? (
            <EmptyText>No ratings submitted yet.</EmptyText>
          ) : (
            state.data.map((rating) => (
              <View key={rating.id} style={shellStyles.listRowStacked}>
                <View style={shellStyles.listRowHeader}>
                  <Text style={shellStyles.listRowPrimary}>{rating.teacher_name}</Text>
                  <Text style={styles.stars}>{"★".repeat(rating.rating)}{"☆".repeat(5 - rating.rating)}</Text>
                </View>
                <Text style={shellStyles.listRowSecondary}>
                  {rating.student_name} · {rating.school_name}
                </Text>
                {rating.feedback ? <Text style={shellStyles.listRowDescription}>{rating.feedback}</Text> : null}
              </View>
            ))
          )}
        </View>
      )}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  stars: { fontSize: 13, color: "#f59e0b", fontWeight: "600" },
});
