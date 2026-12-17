import { useEffect, useState } from "react";
import {
  ActivityIndicator,
  Image,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Switch,
  Text,
  TextInput,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { LinearGradient } from "expo-linear-gradient";
import { Ionicons } from "@expo/vector-icons";
import * as ImagePicker from "expo-image-picker";
import { useNavigation } from "@react-navigation/native";
import { ApiError, Profile, authImageSource, fetchProfile, updateProfile } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { colors, gradients } from "../../theme/colors";

const ROLE_LABEL: Record<string, string> = {
  student: "Student",
  parent: "Parent",
  teacher: "Teacher",
  school_admin: "School Admin",
  super_admin: "Super Admin",
  accountant: "Accountant",
  exam_controller: "Exam Controller",
};

export default function ProfileScreen() {
  const navigation = useNavigation();
  const { refreshUser } = useAuth();

  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [avatarSource, setAvatarSource] = useState<{ uri: string; headers: Record<string, string> } | null>(null);

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [phone, setPhone] = useState("");
  const [qualification, setQualification] = useState("");
  const [isPublic, setIsPublic] = useState(false);
  const [photoUri, setPhotoUri] = useState<string | null>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    void fetchProfile().then(async (data) => {
      if (!active) return;
      setProfile(data);
      setFirstName(data.first_name);
      setLastName(data.last_name);
      setPhone(data.phone ?? "");
      setQualification(data.qualification ?? "");
      setIsPublic(data.is_public);
      const avatar = data.profile_photo ? await authImageSource(data.profile_photo) : null;
      if (active) setAvatarSource(avatar);
    }).catch(() => {
      if (active) setLoadError("Unable to load your profile.");
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [attempt]);

  const pickPhoto = async () => {
    const permission = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!permission.granted) {
      setError("Photo library access is needed to choose a profile picture.");
      return;
    }
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ["images"],
      allowsEditing: true,
      aspect: [1, 1],
      quality: 0.8,
    });
    if (!result.canceled && result.assets[0]) {
      setPhotoUri(result.assets[0].uri);
    }
  };

  const submit = async () => {
    if (!profile) return;
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const updated = await updateProfile({
        firstName: firstName.trim(),
        lastName: lastName.trim(),
        phone: phone.trim(),
        ...(profile.role === "teacher" ? { qualification: qualification.trim(), isPublic } : {}),
        ...(photoUri ? { photoUri } : {}),
      });
      setProfile(updated);
      setPhotoUri(null);
      if (updated.profile_photo) {
        setAvatarSource(await authImageSource(updated.profile_photo));
      }
      setNotice("Profile updated.");
      await refreshUser();
    } catch (err) {
      setError(err instanceof ApiError ? "Unable to update your profile. Check your details and try again." : "Could not reach the server. Check your connection.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <SafeAreaView style={styles.flex} edges={["top", "bottom"]}>
      <LinearGradient colors={gradients.brand} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={styles.hero}>
        <Pressable style={styles.backButton} onPress={() => navigation.goBack()} hitSlop={10}>
          <Ionicons name="arrow-back" size={20} color="#ffffff" />
        </Pressable>
        <View style={styles.heroIconWrap}>
          <Ionicons name="person" size={22} color="#ffffff" />
        </View>
        <Text style={styles.title}>My profile</Text>
        <Text style={styles.subtitle}>Update your name, contact number and profile photo.</Text>
      </LinearGradient>

      <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <ScrollView contentContainerStyle={styles.scrollContent} keyboardShouldPersistTaps="handled">
          {loading ? (
            <View style={styles.centered}>
              <ActivityIndicator color={colors.primary} />
            </View>
          ) : loadError || !profile ? (
            <View style={styles.centered}>
              <Text style={styles.errorText}>{loadError || "Something went wrong."}</Text>
              <Pressable style={styles.retryButton} onPress={() => {
                setLoading(true);
                setLoadError("");
                setAttempt((n) => n + 1);
              }}>
                <Text style={styles.retryButtonText}>Retry</Text>
              </Pressable>
            </View>
          ) : (
            <View style={styles.formCard}>
              <View style={styles.avatarRow}>
                <Pressable style={styles.avatarWrap} onPress={() => void pickPhoto()}>
                  {photoUri || avatarSource ? (
                    <Image source={photoUri ? { uri: photoUri } : avatarSource!} style={styles.avatarImage} />
                  ) : (
                    <Text style={styles.avatarInitial}>{(firstName || profile.email).slice(0, 1).toUpperCase()}</Text>
                  )}
                  <View style={styles.avatarEditBadge}>
                    <Ionicons name="camera" size={14} color="#ffffff" />
                  </View>
                </Pressable>
                <View style={styles.avatarInfo}>
                  <Text style={styles.avatarHint}>Tap the photo to change it</Text>
                  <View style={styles.roleBadge}>
                    <Ionicons name="shield-checkmark" size={12} color={colors.info} />
                    <Text style={styles.roleBadgeText}>{ROLE_LABEL[profile.role] ?? profile.role}</Text>
                  </View>
                </View>
              </View>

              <Text style={styles.label}>First name</Text>
              <TextInput style={styles.input} value={firstName} onChangeText={setFirstName} autoCapitalize="words" />

              <Text style={styles.label}>Last name</Text>
              <TextInput style={styles.input} value={lastName} onChangeText={setLastName} autoCapitalize="words" />

              <Text style={styles.label}>Login email</Text>
              <View style={styles.readonlyInput}>
                <Text style={styles.readonlyInputText}>{profile.email}</Text>
              </View>

              <Text style={styles.label}>Phone number</Text>
              <TextInput style={styles.input} value={phone} onChangeText={setPhone} keyboardType="phone-pad" maxLength={14} />

              {profile.role === "teacher" && (
                <>
                  <Text style={styles.label}>Qualification</Text>
                  <TextInput style={styles.input} value={qualification} onChangeText={setQualification} placeholder="e.g. M.Sc., B.Ed." placeholderTextColor={colors.textMuted} />

                  <Pressable style={styles.toggleRow} onPress={() => setIsPublic((value) => !value)}>
                    <View style={styles.toggleTextWrap}>
                      <Text style={styles.toggleTitle}>Show my teacher profile on the public homepage</Text>
                      <Text style={styles.toggleHint}>Your name, photo, school and courses will be visible. Phone and email stay private.</Text>
                    </View>
                    <Switch value={isPublic} onValueChange={setIsPublic} trackColor={{ false: colors.border, true: colors.primaryLight }} thumbColor={colors.primary} />
                  </Pressable>
                </>
              )}

              {error ? (
                <View style={styles.errorBox}>
                  <Ionicons name="alert-circle" size={16} color={colors.danger} />
                  <Text style={styles.errorBoxText}>{error}</Text>
                </View>
              ) : null}
              {notice ? (
                <View style={styles.infoBox}>
                  <Ionicons name="checkmark-circle" size={16} color={colors.success} />
                  <Text style={styles.infoBoxText}>{notice}</Text>
                </View>
              ) : null}

              <Text style={styles.disclaimer}>To change your login email or access role, contact your school administrator.</Text>

              <Pressable style={[styles.submitButton, busy && styles.submitButtonDisabled]} onPress={() => void submit()} disabled={busy}>
                {busy ? <ActivityIndicator color={colors.primaryText} /> : <Text style={styles.submitButtonText}>Save profile</Text>}
              </Pressable>

              <Pressable style={styles.changePasswordRow} onPress={() => navigation.navigate("ChangePassword" as never)}>
                <View style={styles.changePasswordIconWrap}>
                  <Ionicons name="key" size={16} color={colors.primary} />
                </View>
                <Text style={styles.changePasswordText}>Change password</Text>
                <Ionicons name="chevron-forward" size={18} color={colors.textMuted} />
              </Pressable>
            </View>
          )}
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.background },
  hero: {
    paddingTop: 20,
    paddingBottom: 28,
    paddingHorizontal: 24,
    borderBottomLeftRadius: 28,
    borderBottomRightRadius: 28,
  },
  backButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: "rgba(255,255,255,0.18)",
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 16,
  },
  heroIconWrap: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: "rgba(255,255,255,0.18)",
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 12,
  },
  title: { fontSize: 22, fontWeight: "800", color: "#ffffff" },
  subtitle: { marginTop: 6, fontSize: 13, color: "rgba(255,255,255,0.85)", lineHeight: 18 },
  scrollContent: { padding: 20, paddingBottom: 48 },
  centered: { alignItems: "center", justifyContent: "center", padding: 40, gap: 16 },
  errorText: { fontSize: 14, color: colors.textMuted, textAlign: "center" },
  retryButton: { backgroundColor: colors.primary, borderRadius: 12, paddingVertical: 12, paddingHorizontal: 24 },
  retryButtonText: { color: colors.primaryText, fontWeight: "700" },
  formCard: {
    backgroundColor: colors.surface,
    borderRadius: 20,
    padding: 20,
    marginTop: -20,
    shadowColor: "#1e1b4b",
    shadowOpacity: 0.1,
    shadowRadius: 16,
    shadowOffset: { width: 0, height: 6 },
    elevation: 3,
  },
  avatarRow: { flexDirection: "row", alignItems: "center", gap: 14, marginBottom: 20 },
  avatarWrap: {
    width: 72,
    height: 72,
    borderRadius: 20,
    backgroundColor: colors.infoBg,
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  avatarImage: { width: "100%", height: "100%" },
  avatarInitial: { fontSize: 26, fontWeight: "800", color: colors.primary },
  avatarEditBadge: {
    position: "absolute",
    bottom: 0,
    right: 0,
    width: 24,
    height: 24,
    borderRadius: 12,
    backgroundColor: colors.primary,
    alignItems: "center",
    justifyContent: "center",
    borderWidth: 2,
    borderColor: colors.surface,
  },
  avatarInfo: { flex: 1, gap: 6 },
  avatarHint: { fontSize: 12, color: colors.textMuted },
  roleBadge: { flexDirection: "row", alignItems: "center", gap: 6, alignSelf: "flex-start", backgroundColor: colors.infoBg, borderRadius: 20, paddingVertical: 4, paddingHorizontal: 10 },
  roleBadgeText: { fontSize: 11, fontWeight: "700", color: colors.info },
  label: { marginBottom: 6, fontSize: 13, fontWeight: "600", color: colors.text },
  input: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 15,
    color: colors.text,
    backgroundColor: colors.background,
    marginBottom: 14,
  },
  readonlyInput: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    backgroundColor: colors.border,
    marginBottom: 14,
  },
  readonlyInputText: { fontSize: 15, color: colors.textMuted },
  toggleRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 12,
    borderWidth: 1,
    borderColor: colors.infoBorder,
    backgroundColor: colors.infoBg,
    borderRadius: 14,
    padding: 14,
    marginBottom: 14,
  },
  toggleTextWrap: { flex: 1 },
  toggleTitle: { fontSize: 12, fontWeight: "700", color: colors.text },
  toggleHint: { fontSize: 11, color: colors.textMuted, marginTop: 4, lineHeight: 15 },
  errorBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    borderWidth: 1,
    borderColor: colors.dangerBorder,
    backgroundColor: colors.dangerBg,
    borderRadius: 12,
    padding: 12,
    marginBottom: 14,
  },
  errorBoxText: { flex: 1, fontSize: 13, color: colors.danger },
  infoBox: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    borderWidth: 1,
    borderColor: colors.successBg,
    backgroundColor: colors.successBg,
    borderRadius: 12,
    padding: 12,
    marginBottom: 14,
  },
  infoBoxText: { flex: 1, fontSize: 13, color: colors.success, fontWeight: "600" },
  disclaimer: { fontSize: 11, color: colors.textMuted, lineHeight: 16, marginBottom: 16 },
  submitButton: {
    backgroundColor: colors.primary,
    borderRadius: 12,
    paddingVertical: 15,
    alignItems: "center",
    justifyContent: "center",
    shadowColor: colors.primary,
    shadowOpacity: 0.3,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
  submitButtonDisabled: { opacity: 0.6, shadowOpacity: 0 },
  submitButtonText: { color: colors.primaryText, fontSize: 15, fontWeight: "700" },
  changePasswordRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 10,
    marginTop: 16,
    paddingVertical: 12,
    paddingHorizontal: 14,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: colors.border,
  },
  changePasswordIconWrap: {
    width: 30,
    height: 30,
    borderRadius: 9,
    backgroundColor: colors.infoBg,
    alignItems: "center",
    justifyContent: "center",
  },
  changePasswordText: { flex: 1, fontSize: 14, fontWeight: "700", color: colors.text },
});
