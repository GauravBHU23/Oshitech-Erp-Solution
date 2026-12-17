import { Text, View } from "react-native";
import { fetchMyNotices } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

export default function StudentNoticesScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchMyNotices);

  return (
    <ScreenShell title="Notice Board" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      <View style={shellStyles.card}>
        {state.status === "ready" && state.data.length === 0 && <EmptyText>No notices right now.</EmptyText>}
        {state.status === "ready" &&
          state.data.map((notice) => (
            <View key={notice.id} style={shellStyles.listRowStacked}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>
                  {notice.is_pinned ? "📌 " : ""}
                  {notice.title}
                </Text>
                <Pill label={notice.category} tone="neutral" />
              </View>
              <Text style={shellStyles.listRowSecondary}>{notice.publish_on}</Text>
              {notice.body ? <Text style={shellStyles.listRowDescription}>{notice.body}</Text> : null}
            </View>
          ))}
      </View>
    </ScreenShell>
  );
}
