import { FlatList, Pressable, StyleSheet, Text, View } from "react-native";
import { NativeStackScreenProps } from "@react-navigation/native-stack";
import { PORTALS } from "../../auth/portals";
import { colors } from "../../theme/colors";
import { AuthStackParamList } from "../../navigation/types";

type Props = NativeStackScreenProps<AuthStackParamList, "PortalSelect">;

export default function PortalSelectScreen({ navigation }: Props) {
  return (
    <View style={styles.container}>
      <Text style={styles.title}>Oshitech ERP</Text>
      <Text style={styles.subtitle}>Choose your portal to sign in</Text>
      <FlatList
        data={PORTALS}
        keyExtractor={(item) => item.slug}
        contentContainerStyle={styles.list}
        renderItem={({ item }) => (
          <Pressable style={styles.card} onPress={() => navigation.navigate("Login", { portalSlug: item.slug })}>
            <Text style={styles.cardTitle}>{item.title}</Text>
          </Pressable>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.background, padding: 20, paddingTop: 60 },
  title: { fontSize: 26, fontWeight: "700", color: colors.text },
  subtitle: { marginTop: 6, marginBottom: 20, fontSize: 13, color: colors.textMuted },
  list: { gap: 12 },
  card: {
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    borderRadius: 12,
    padding: 16,
  },
  cardTitle: { fontSize: 15, fontWeight: "600", color: colors.text },
});
