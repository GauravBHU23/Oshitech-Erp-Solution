import { useEffect, useState } from "react";
import { Image, StyleSheet, Text, View } from "react-native";
import { colors } from "../../theme/colors";
import { authImageSource, fetchMyIdCards } from "../../api/client";
import { EmptyText, Pill, ScreenShell, shellStyles, useScreenData } from "./ScreenShell";

function HolderPhoto({ url }: { url: string }) {
  const [source, setSource] = useState<{ uri: string; headers: Record<string, string> } | null>(null);

  useEffect(() => {
    let active = true;
    void authImageSource(url).then((result) => {
      if (active) setSource(result);
    });
    return () => {
      active = false;
    };
  }, [url]);

  if (!source) return <View style={styles.photo} />;
  return <Image source={source} style={styles.photo} />;
}

export default function StudentIdCardScreen() {
  const { state, refreshing, onRefresh } = useScreenData(fetchMyIdCards);

  return (
    <ScreenShell title="My ID Card" state={state} refreshing={refreshing} onRefresh={onRefresh}>
      {state.status === "ready" && state.data.length === 0 && (
        <View style={shellStyles.card}>
          <EmptyText>No ID card has been issued yet.</EmptyText>
        </View>
      )}
      {state.status === "ready" &&
        state.data.map((card) => (
          <View key={card.id} style={[shellStyles.card, styles.idCard]}>
            {card.holder_photo ? <HolderPhoto url={card.holder_photo} /> : null}
            <View style={styles.idCardInfo}>
              <View style={shellStyles.listRowHeader}>
                <Text style={shellStyles.listRowPrimary}>{card.holder_name}</Text>
                <Pill label={card.is_valid && !card.is_revoked ? "Valid" : "Invalid"} tone={card.is_valid && !card.is_revoked ? "good" : "bad"} />
              </View>
              <Text style={shellStyles.listRowSecondary}>{card.school_name}</Text>
              <Text style={shellStyles.listRowSecondary}>Ref: {card.reference_no || card.code}</Text>
              <Text style={shellStyles.listRowSecondary}>
                Issued {card.issued_on} · Valid until {card.valid_until || "—"}
              </Text>
            </View>
          </View>
        ))}
    </ScreenShell>
  );
}

const styles = StyleSheet.create({
  idCard: { flexDirection: "row", gap: 14, alignItems: "center" },
  photo: { width: 64, height: 64, borderRadius: 8, backgroundColor: colors.border },
  idCardInfo: { flex: 1, gap: 4 },
});
