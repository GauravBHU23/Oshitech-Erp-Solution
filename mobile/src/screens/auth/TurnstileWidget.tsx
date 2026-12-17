import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import WebView, { WebViewMessageEvent } from "react-native-webview";
import { API_BASE_URL, TURNSTILE_SITE_KEY } from "../../api/config";

// Use the local development origin only with the explicitly configured local API.
const widgetOrigin = API_BASE_URL === "https://localhost:8443/fast-api"
  ? "https://localhost:8443/" : "https://oshitech.in/";
function buildHtml(siteKey: string): string {
  return `<!DOCTYPE html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />

  <style>
    html, body { margin: 0; padding: 0; background: transparent; display: flex; justify-content: center; }
  </style>
</head>
<body>
  <div id="widget"></div>
  <script>
    function post(message) {
      window.ReactNativeWebView.postMessage(JSON.stringify(message));
    }
    const deadline = setTimeout(() => post({ type: 'error', code: 'timeout' }), 20000);
    function renderWidget() {
      clearTimeout(deadline);
      window.turnstile.render('#widget', {
        sitekey: ${JSON.stringify(siteKey).replace(/</g, "\\u003c")},
        size: 'flexible',
        callback: function (token) { post({ type: 'token', token: token }); },
        'expired-callback': function () { post({ type: 'expired' }); },
        'error-callback': function (code) { post({ type: 'error', code: code }); return true; },
      });
    }
    function loadFailed() {
      clearTimeout(deadline);
      post({ type: 'error', code: 'network' });
    }
  </script>
  <script src="https://challenges.cloudflare.com/turnstile/v0/api.js?onload=renderWidget&render=explicit" onerror="loadFailed()" async defer></script>
</body>
</html>`;
}

interface TurnstileWidgetProps {
  onChange: (token: string) => void;
}

export default function TurnstileWidget({ onChange }: TurnstileWidgetProps) {
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const retry = () => {
    onChange("");
    setError("");
    setAttempt((n) => n + 1);
  };

  if (!TURNSTILE_SITE_KEY) {
    return (
      <View style={styles.container}>
        <Text style={styles.errorText}>Security check is unavailable. Please contact the school administrator.</Text>
      </View>
    );
  }

  const handleMessage = (event: WebViewMessageEvent) => {
    try {
      const message = JSON.parse(event.nativeEvent.data) as { type: string; token?: string; code?: string };
      if (message.type === "token" && message.token) {
        setError("");
        onChange(message.token);
      } else if (message.type === "expired") {
        setError("Verification expired. Please try again.");
        onChange("");
      } else if (message.type === "error") {
        setError(`Cloudflare verification failed${message.code ? ` (code ${message.code})` : ""}. Check your network and try again.`);
        onChange("");
      }
    } catch {
      // ignore malformed bridge messages
    }
  };

  return (
    <View style={styles.container}>
      <Text style={styles.label}>Security check — I&apos;m not a robot</Text>
      <View style={styles.webviewWrapper}>
        <WebView
          key={attempt}
          source={{ html: buildHtml(TURNSTILE_SITE_KEY), baseUrl: widgetOrigin }}
          onMessage={handleMessage}
          onError={() => {
            onChange("");
            setError("Could not load verification. Check your connection.");
          }}
          domStorageEnabled
          thirdPartyCookiesEnabled
          style={styles.webview}
          scrollEnabled={false}
          javaScriptEnabled
          originWhitelist={["*"]}
        />
      </View>
      {error ? (
        <View>
          <Text style={styles.errorText}>{error}</Text>
          <Pressable accessibilityRole="button" onPress={retry} hitSlop={8}>
            <Text style={styles.retry}>Retry verification</Text>
          </Pressable>
        </View>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { marginVertical: 8 },
  label: { fontSize: 12, fontWeight: "600", color: "#1e293b", marginBottom: 6 },
  retry: { color: "#4338ca", fontWeight: "600", marginTop: 8 },
  webviewWrapper: { height: 78, width: "100%", overflow: "hidden" },
  webview: { backgroundColor: "transparent" },
  errorText: { marginTop: 4, fontSize: 11, fontWeight: "500", color: "#dc2626" },
});
