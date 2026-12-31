# Google Play Store Release Guide — Oshitech ERP

## 1. Create a Production Upload Keystore (Run Once, Back Up Safely!)
```powershell
keytool -genkeypair -v `
  -keystore oshitech-release.jks `
  -alias oshitech `
  -keyalg RSA -keysize 2048 -validity 10000
```
Copy `keystore.properties.example` to `keystore.properties` (already in `.gitignore`) and fill in your passwords. **Never commit `.jks` or `keystore.properties` to Git.**

## 2. Build Signed AAB (Android App Bundle)
```powershell
$env:JAVA_HOME = "C:\Program Files\Eclipse Adoptium\jdk-17.0.18.8-hotspot"
cd E:\Oshitech-Erp-Solution-main\OshitechApps
.\gradlew.bat bundleRelease `
  -PapiBaseUrl=https://oshitech.in/fast-api `
  -PwebBaseUrl=https://oshitech.in `
  -PturnstileSiteKey=<YOUR_CLOUDFLARE_TURNSTILE_SITE_KEY>
```
Output: `app/build/outputs/bundle/release/app-release.aab`

## 3. Pre-Upload Verification Checklist
- [ ] `applicationId` is `in.oshitech.erp` (change in `app/build.gradle.kts` if you prefer another ID)
- [ ] Increment `versionCode` (+1) and `versionName` on every Play Store update
- [ ] `targetSdk` is `35` (Android 15 — meets Play Store requirements)
- [ ] Cleartext HTTP is blocked in release (`network_security_config.xml`)
- [ ] Turnstile production site key is supplied via `-PturnstileSiteKey=...`
- [ ] Test on a physical Android device before promoting from Internal Testing → Production
- [ ] Privacy Policy URL live at `https://oshitech.in/privacy`
- [ ] Account deletion request process documented for Play Console Data Safety form
- [ ] Upload ProGuard mapping file (`app/build/outputs/mapping/release/mapping.txt`) for readable crash reports

## 4. Play Console Data Safety Summary
- **Data collected:** Name, email, phone number, school ID/profile photo (optional), academic records — encrypted in transit (HTTPS) and auth tokens encrypted at rest (Android Keystore AES-256-GCM).
- **Camera permission:** Optional (`android.hardware.camera required="false"`), used only when the user captures/selects a profile photo.
- **No ads, no third-party tracking SDKs.**
