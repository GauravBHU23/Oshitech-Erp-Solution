import { useCallback, useEffect, useState } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { SvgXml } from "react-native-svg";
import { ApiError, fetchCaptcha } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { PortalInfo } from "../../auth/portals";
import { colors } from "../../theme/colors";
import TurnstileWidget from "./TurnstileWidget";

interface CaptchaChallenge {
  id: string;
  svg: string;
}

export default function LoginScreen({ portal }: { portal: PortalInfo }) {
  const { login } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [captchaAnswer, setCaptchaAnswer] = useState("");
  const [captchaChallenge, setCaptchaChallenge] = useState<CaptchaChallenge | null>(null);
  const [captchaLoading, setCaptchaLoading] = useState(true);
  const [authenticatorCode, setAuthenticatorCode] = useState("");
  const [turnstileToken, setTurnstileToken] = useState("");
  const [turnstileKey, setTurnstileKey] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const refreshCaptcha = useCallback(async () => {
    setCaptchaLoading(true);
    setCaptchaAnswer("");
    try {
      setCaptchaChallenge(await fetchCaptcha());
    } catch {
      setCaptchaChallenge(null);
    } finally {
      setCaptchaLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshCaptcha();
  }, [refreshCaptcha]);

  const submit = useCallback(async () => {
    setError("");
    if (!captchaChallenge || captchaAnswer.trim().length !== 5) {
      setError("Enter the five character security code.");
      return;
    }
    if (!turnstileToken) {
      setError("Please complete the security check.");
      return;
    }
    setBusy(true);
    try {
      await login({
        email,
        password,
        captchaId: captchaChallenge.id,
        captcha: captchaAnswer.trim(),
        turnstileToken,
        portalRole: portal.role,
        authenticatorCode: authenticatorCode.trim() || undefined,
      });
    } catch (err) {
      if (err instanceof ApiError) {
        const detail = (err.body as { detail?: string } | string | null);
        setError(typeof detail === "string" ? detail : detail?.detail ?? "Sign in failed. Please try again.");
      } else {
        setError("Could not reach the server. Check your connection and try again.");
      }
    } finally {
      setBusy(false);
      setTurnstileToken("");
      setTurnstileKey((key) => key + 1);
      void refreshCaptcha();
    }
  }, [captchaChallenge, captchaAnswer, turnstileToken, email, password, portal.role, authenticatorCode, login, refreshCaptcha]);

  return (
    <KeyboardAvoidingView style={styles.flex} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView contentContainerStyle={styles.container} keyboardShouldPersistTaps="handled">
        <Text style={styles.title}>{portal.title}</Text>
        <Text style={styles.subtitle}>Sign in with the account created for you by your school.</Text>

        <Text style={styles.label}>Email address</Text>
        <TextInput
          style={styles.input}
          value={email}
          onChangeText={setEmail}
          placeholder={portal.emailPlaceholder}
          autoCapitalize="none"
          autoComplete="email"
          keyboardType="email-address"
        />

        <Text style={styles.label}>Password</Text>
        <TextInput
          style={styles.input}
          value={password}
          onChangeText={setPassword}
          placeholder="Enter your password"
          secureTextEntry
          autoCapitalize="none"
          autoComplete="password"
        />

        <Text style={styles.label}>Security check</Text>
        <View style={styles.captchaRow}>
          <View style={styles.captchaBox}>
            {captchaChallenge ? (
              <SvgXml xml={captchaChallenge.svg} width="100%" height="100%" />
            ) : (
              <Text style={styles.captchaPlaceholder}>{captchaLoading ? "Loading check…" : "Check unavailable"}</Text>
            )}
          </View>
          <Pressable style={styles.refreshButton} onPress={() => void refreshCaptcha()} disabled={captchaLoading}>
            <Text style={styles.refreshButtonText}>↻</Text>
          </Pressable>
          <TextInput
            style={[styles.input, styles.captchaInput]}
            value={captchaAnswer}
            onChangeText={(text) => setCaptchaAnswer(text.toUpperCase())}
            placeholder="Enter code"
            maxLength={5}
            autoCapitalize="characters"
            autoCorrect={false}
          />
        </View>
        <Text style={styles.hint}>Enter the five characters shown. The check expires after a few minutes.</Text>

        {portal.requiresAuthenticatorCode && (
          <>
            <Text style={styles.label}>Authenticator or recovery code</Text>
            <TextInput
              style={styles.input}
              value={authenticatorCode}
              onChangeText={setAuthenticatorCode}
              maxLength={16}
              autoCapitalize="characters"
              autoComplete="one-time-code"
            />
            <Text style={styles.hint}>Enter a code if you enabled two-factor authentication.</Text>
          </>
        )}

        <TurnstileWidget onChange={setTurnstileToken} reloadKey={turnstileKey} />

        {error ? (
          <View style={styles.errorBox}>
            <Text style={styles.errorBoxText}>{error}</Text>
          </View>
        ) : null}

        <Pressable
          style={[styles.submitButton, (busy || captchaLoading || !captchaChallenge) && styles.submitButtonDisabled]}
          onPress={() => void submit()}
          disabled={busy || captchaLoading || !captchaChallenge}
        >
          {busy ? (
            <ActivityIndicator color={colors.primaryText} />
          ) : (
            <Text style={styles.submitButtonText}>Sign in to {portal.title.toLowerCase()}</Text>
          )}
        </Pressable>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.background },
  container: { padding: 20, paddingBottom: 48 },
  title: { fontSize: 24, fontWeight: "700", color: colors.text },
  subtitle: { marginTop: 6, marginBottom: 20, fontSize: 13, color: colors.textMuted },
  label: { marginBottom: 6, fontSize: 13, fontWeight: "600", color: colors.text },
  input: {
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 10,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 15,
    color: colors.text,
    backgroundColor: colors.surface,
    marginBottom: 16,
  },
  captchaRow: { flexDirection: "row", alignItems: "center", gap: 10, marginBottom: 4 },
  captchaBox: {
    width: 140,
    height: 52,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: "#f5f3ff",
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
  captchaPlaceholder: { fontSize: 11, color: colors.textMuted },
  refreshButton: {
    width: 40,
    height: 40,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: "center",
    justifyContent: "center",
  },
  refreshButtonText: { fontSize: 16, color: colors.textMuted },
  captchaInput: { flex: 1, marginBottom: 0, textTransform: "uppercase" },
  hint: { marginTop: 6, marginBottom: 16, fontSize: 11, color: colors.textMuted, lineHeight: 16 },
  errorBox: {
    borderWidth: 1,
    borderColor: colors.dangerBorder,
    backgroundColor: colors.dangerBg,
    borderRadius: 10,
    padding: 12,
    marginBottom: 16,
  },
  errorBoxText: { fontSize: 13, color: colors.danger },
  submitButton: {
    backgroundColor: colors.primary,
    borderRadius: 10,
    paddingVertical: 14,
    alignItems: "center",
    justifyContent: "center",
  },
  submitButtonDisabled: { opacity: 0.6 },
  submitButtonText: { color: colors.primaryText, fontSize: 15, fontWeight: "600" },
});
