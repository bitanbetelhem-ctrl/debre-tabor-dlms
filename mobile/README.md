# Debre Tabor City Transport Office — Mobile License Verifier (Flutter)

Companion cross-platform Flutter app for **Traffic Police Officers** connected permanently to the live 24/7 Django REST API on Railway.

- **Default Backend API URL:** `https://backend-production-0944e95e.up.railway.app/api`
- **Public Applicant Web Portal:** `https://debre-tabor-dlms.vercel.app/apply`

## Features
- Pre-configured for the live 24/7 Railway backend out-of-the-box (works anywhere on 4G/5G/Wi-Fi even when your PC is off)
- JWT Officer Authentication with automatic token refresh on HTTP `401`
- Dynamic **Backend API URL** settings dialog (gear icon on Login & Home screens) with **Cloud (Railway)**, Emulator, and Localhost presets + live **Test Connection** (`/api/health/`)
- Real-time **Camera QR Code Scanner** (`mobile_scanner ^6.0.2`) with torch toggle, debounce, and permission fallback UI
- **Manual License Number Lookup** with checkpoint location, notes, and quick demo chips
- Optional **GPS coordinate tagging** (`geolocator ^13.0.2`) with permission checks and timeout
- Pull-to-refresh **Roadside Inspection Logs** formatted with `intl`

## Android Permissions Verified (`AndroidManifest.xml`)
- `android.permission.INTERNET` & `android.permission.ACCESS_NETWORK_STATE`
- `android.permission.CAMERA` (+ optional camera & autofocus features)
- `android.permission.ACCESS_FINE_LOCATION` & `android.permission.ACCESS_COARSE_LOCATION`
- `android:usesCleartextTraffic="true"` (optional HTTP support for local dev overrides)

## Build Release APK
> Note: This folder contains the clean Dart source, `pubspec.yaml`, and `AndroidManifest.xml`. Running `flutter create` once generates the Gradle wrapper/build files matching your installed Flutter SDK version without overwriting `lib/` or `AndroidManifest.xml`.

```bash
cd mobile
flutter create . --platforms=android
flutter pub get
flutter analyze
flutter build apk --release
```
Output APK: `mobile/build/app/outputs/flutter-apk/app-release.apk`

## Demo Officer Login
- **Username:** `police`
- **Password:** `Password123!`
