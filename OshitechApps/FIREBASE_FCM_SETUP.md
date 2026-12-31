# Firebase Push Notifications (FCM) Setup

Firebase project creation and Android FCM client integration are **COMPLETE** in `v1.0.4` (`versionCode = 5`).

## ✅ Completed Setup
- **Firebase Project ID:** `oshitech-erp`
- **Firebase Console:** https://console.firebase.google.com/project/oshitech-erp/overview
- **Project Number:** `703332690724`
- **Android Apps Registered:**
  - Release (`in.oshitech.erp`): `1:703332690724:android:f3f36f7072da58576361b1`
  - Debug (`in.oshitech.erp.debug`): `1:703332690724:android:9309a093c3cbe48e6361b1`
- **Release SHA-256 Added:** `88:8C:BB:5D:7A:88:48:EC:65:84:46:4C:B6:89:57:D0:F2:F6:38:4A:12:9B:08:96:A2:02:4F:4A:62:1C:20:53`
- **Config File Downloaded:** `OshitechApps/app/google-services.json` (contains both release & debug clients)
- **Android Client Wired:**
  - `com.google.gms.google-services` Gradle plugin (`4.4.2`) + `firebase-bom:33.10.0` + `firebase-messaging`
  - `OshitechFirebaseMessagingService` registered in `AndroidManifest.xml`
  - Notification channel: `oshitech_erp_general` (`Oshitech ERP Updates`, high importance)
  - Auto-subscribed public topic: `oshitech_notices` (broadcast notices right away from Firebase Console → Messaging!)
  - FCM device token securely persisted in `TokenStorage` (`pref_fcm_token`)

## 📬 Sending Broadcast Notifications Right Now (No Backend Code Needed)
1. Open Firebase Console → **Messaging** → **Create your first campaign** → **Firebase Notification messages**.
2. Enter title & text.
3. Under **Target**, choose **Topic** → `oshitech_notices`.
4. Send — all installed `v1.0.4+` phones with notification permission allowed receive it immediately.

## 🔧 Optional Next Step: Automated Server-Side Push (Django / FastAPI)
1. In Firebase Console → **Project settings** → **Service accounts**, generate a private key JSON and store it **only** on your server (never commit it to Git).
2. Add a device-token registration endpoint (e.g., `POST /api/v1/mobile/fcm-token/`) in Django/FastAPI and send targeted alerts using `firebase-admin` for fee reminders, attendance alerts, and STRE admit card/result updates.
