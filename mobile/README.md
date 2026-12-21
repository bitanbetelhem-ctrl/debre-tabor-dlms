# Debre Tabor City Transport Office — Mobile License Verifier (Flutter)

Companion cross-platform Flutter app for **Traffic Police Officers** connected to the Django REST API (`/backend`).

## Features
- JWT Officer Authentication with **dynamic Backend API URL** dialog (accessible via the gear icon on both Login & Home screens) + live **Test Connection** (`/api/health/`) button
- Auto-normalizes entered URLs (e.g., `10.1.233.144:8000` → `http://10.1.233.144:8000/api`)
- Real-time **Camera QR Code Scanner** (`mobile_scanner ^6.0.2`) with torch toggle, debounce, and permission fallback UI
- **Manual License Number Lookup** with checkpoint location, notes, and quick demo chips
- Optional **GPS coordinate tagging** (`geolocator ^13.0.2`) with permission checks and 4s timeout
- Pull-to-refresh **Roadside Inspection Logs** formatted with `intl`
- Automatic JWT token refresh on HTTP `401`

## Android Permissions Configured (`AndroidManifest.xml`)
- `INTERNET` & `ACCESS_NETWORK_STATE`
- `CAMERA` (optional hardware feature)
- `ACCESS_FINE_LOCATION` & `ACCESS_COARSE_LOCATION`
- `android:usesCleartextTraffic="true"` (allows HTTP LAN connection to local Django dev server)

## Build APK & Run on a Physical Android Phone (Same Wi-Fi)
> Note: This folder contains the clean Dart source, `pubspec.yaml`, and `AndroidManifest.xml`. Running `flutter create` once generates the Gradle wrapper/build files matching your installed Flutter SDK version without overwriting `lib/` or `AndroidManifest.xml`.

```bash
# 1. Start Django backend bound to all LAN interfaces
cd backend
.\venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000

# 2. Generate Android runner & build release APK (on a machine with Flutter SDK)
cd mobile
flutter create . --platforms=android
flutter pub get
flutter analyze
flutter build apk --release
```
Output APK: `mobile/build/app/outputs/flutter-apk/app-release.apk`

## Connecting from Your Phone
1. Open the app → tap the **Settings gear icon** (or `Server: ...` link).
2. Enter your PC's Wi-Fi IP (detected on this PC: **`http://10.1.233.144:8000/api`**).
3. Tap **Test Connection** to confirm `Connected! DB: sqlite (ok)`, then **Save**.
4. Sign in with demo Traffic Police credentials: **`police` / `Password123!`**.
