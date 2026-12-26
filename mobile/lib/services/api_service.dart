import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

/// REST API client connecting the Flutter verification app to the Django backend.
///
/// Defaults permanently to the live 24/7 Railway cloud backend:
/// `https://backend-production-0944e95e.up.railway.app/api`
///
/// Can also be overridden dynamically via the Settings gear icon:
/// - Android Emulator: `http://10.0.2.2:8000/api`
/// - iOS Simulator:    `http://127.0.0.1:8000/api`
/// - Physical Android: `http://<YOUR_PC_WIFI_IP>:8000/api`
class ApiService {
  static const String _tokenKey = 'dt_access_token';
  static const String _refreshKey = 'dt_refresh_token';
  static const String _userKey = 'dt_user_json';
  static const String _baseUrlKey = 'dt_api_base_url';
  static const String defaultBaseUrl = 'https://backend-production-0944e95e.up.railway.app/api';
  static const Duration _timeout = Duration(seconds: 15);

  /// Normalize user-entered URL so `192.168.1.5:8000` or
  /// `http://192.168.1.5:8000/` automatically becomes `http://192.168.1.5:8000/api`.
  static String normalizeBaseUrl(String raw) {
    var url = raw.trim();
    if (url.isEmpty) return defaultBaseUrl;
    if (!url.startsWith('http://') && !url.startsWith('https://')) {
      url = 'http://$url';
    }
    url = url.replaceAll(RegExp(r'/+$'), '');
    if (!url.toLowerCase().endsWith('/api')) {
      url = '$url/api';
    }
    return url;
  }

  Future<String> getBaseUrl() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_baseUrlKey) ?? defaultBaseUrl;
  }

  Future<String> setBaseUrl(String rawUrl) async {
    final normalized = normalizeBaseUrl(rawUrl);
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_baseUrlKey, normalized);
    return normalized;
  }

  Future<String?> getToken() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_tokenKey);
  }

  Future<String?> getRefreshToken() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_refreshKey);
  }

  Future<Map<String, dynamic>?> getSavedUser() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_userKey);
    if (raw == null) return null;
    try {
      return jsonDecode(raw) as Map<String, dynamic>;
    } catch (_) {
      return null;
    }
  }

  dynamic _safeDecode(String body) {
    try {
      return jsonDecode(body);
    } catch (_) {
      return null;
    }
  }

  Never _throwNetworkError(Object e, String baseUrl) {
    if (e is TimeoutException) {
      throw Exception('Connection timed out ($baseUrl). Check Wi-Fi and firewall.');
    }
    if (e is SocketException) {
      throw Exception('Cannot reach server at $baseUrl. Check your internet connection or verify the API URL.');
    }
    throw Exception(e.toString().replaceFirst('Exception: ', ''));
  }

  /// Verify connectivity against Django's public `GET /api/health/` endpoint.
  Future<Map<String, dynamic>> testConnection(String rawUrl) async {
    final baseUrl = normalizeBaseUrl(rawUrl);
    try {
      final res = await http.get(Uri.parse('$baseUrl/health/')).timeout(_timeout);
      final data = _safeDecode(res.body);
      if (res.statusCode == 200 && data is Map<String, dynamic>) {
        return {'ok': true, 'url': baseUrl, 'data': data};
      }
      throw Exception('Server returned HTTP ${res.statusCode}.');
    } catch (e) {
      _throwNetworkError(e, baseUrl);
    }
  }

  Future<bool> _tryRefreshToken() async {
    final refresh = await getRefreshToken();
    if (refresh == null) return false;
    final baseUrl = await getBaseUrl();
    try {
      final res = await http
          .post(
            Uri.parse('$baseUrl/auth/refresh/'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'refresh': refresh}),
          )
          .timeout(_timeout);
      if (res.statusCode != 200) return false;
      final data = _safeDecode(res.body);
      if (data is! Map<String, dynamic> || data['access'] == null) return false;
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_tokenKey, data['access'].toString());
      if (data['refresh'] != null) {
        await prefs.setString(_refreshKey, data['refresh'].toString());
      }
      return true;
    } catch (_) {
      return false;
    }
  }

  Future<Map<String, dynamic>> login(String username, String password) async {
    final baseUrl = await getBaseUrl();
    try {
      final res = await http
          .post(
            Uri.parse('$baseUrl/auth/login/'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'username': username, 'password': password}),
          )
          .timeout(_timeout);

      final decoded = _safeDecode(res.body);
      final data = decoded is Map<String, dynamic> ? decoded : <String, dynamic>{};
      if (res.statusCode != 200) {
        throw Exception(data['detail'] ?? 'Login failed (HTTP ${res.statusCode}).');
      }

      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_tokenKey, data['access'].toString());
      await prefs.setString(_refreshKey, data['refresh'].toString());
      await prefs.setString(_userKey, jsonEncode(data['user']));
      return data['user'] as Map<String, dynamic>;
    } catch (e) {
      _throwNetworkError(e, baseUrl);
    }
  }

  Future<void> logout() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_tokenKey);
    await prefs.remove(_refreshKey);
    await prefs.remove(_userKey);
  }

  static final RegExp _licenseNumRegex = RegExp(r'DT-DL-\d{4}-\d+', caseSensitive: false);
  static final RegExp _appNumRegex = RegExp(r'DT-APP-\d{4}-\d+', caseSensitive: false);
  static final RegExp _uuidRegex = RegExp(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$',
  );

  /// Extracts a structured lookup target from any scanned QR/barcode string:
  /// - `DTDLMS|DT-DL-2025-00101|<uuid>` -> sends full `qr_payload`
  /// - `DTSLIP|DT-APP-2026-00001|<uuid>|CAT` -> sends full `qr_payload`
  /// - JSON (`{"license_number": "..."}`) -> extracts `license_number` / `token`
  /// - URL (`...?license_number=...`) -> extracts `license_number` / `token`
  /// - Embedded `DT-DL-YYYY-NNNNN` -> extracts `license_number`
  /// - UUID token -> sends `token`
  /// - Plain text -> sends trimmed uppercase `license_number`
  static Map<String, String> parseScannedCode(String raw) {
    final cleaned = raw.trim();
    if (cleaned.isEmpty) return {'type': 'empty', 'value': ''};

    final upper = cleaned.toUpperCase();
    if (upper.startsWith('DTDLMS|') || upper.startsWith('DTSLIP|')) {
      return {'type': 'qr_payload', 'value': cleaned};
    }

    if (cleaned.startsWith('{') && cleaned.endsWith('}')) {
      try {
        final decoded = jsonDecode(cleaned);
        if (decoded is Map<String, dynamic>) {
          final lic = (decoded['license_number'] ??
                  decoded['licenseNumber'] ??
                  decoded['number'] ??
                  '')
              .toString()
              .trim();
          final tok = (decoded['verification_token'] ?? decoded['token'] ?? '')
              .toString()
              .trim();
          if (lic.isNotEmpty) {
            return {'type': 'license_number', 'value': lic.toUpperCase()};
          }
          if (tok.isNotEmpty && _uuidRegex.hasMatch(tok)) {
            return {'type': 'token', 'value': tok};
          }
        }
      } catch (_) {}
    }

    if (cleaned.contains('://')) {
      final uri = Uri.tryParse(cleaned);
      if (uri != null) {
        final licParam = (uri.queryParameters['license_number'] ??
                uri.queryParameters['license'] ??
                '')
            .trim();
        final tokParam = (uri.queryParameters['token'] ?? '').trim();
        if (licParam.isNotEmpty) {
          return {'type': 'license_number', 'value': licParam.toUpperCase()};
        }
        if (tokParam.isNotEmpty && _uuidRegex.hasMatch(tokParam)) {
          return {'type': 'token', 'value': tokParam};
        }
      }
    }

    final licMatch = _licenseNumRegex.firstMatch(cleaned);
    if (licMatch != null) {
      return {
        'type': 'license_number',
        'value': licMatch.group(0)!.toUpperCase(),
      };
    }

    final appMatch = _appNumRegex.firstMatch(cleaned);
    if (appMatch != null) {
      return {
        'type': 'qr_payload',
        'value': appMatch.group(0)!.toUpperCase(),
      };
    }

    if (_uuidRegex.hasMatch(cleaned)) {
      return {'type': 'token', 'value': cleaned};
    }

    return {'type': 'license_number', 'value': upper};
  }

  /// Verify a driving license via QR payload, token, or manual license number search.
  /// Automatically logs a roadside InspectionLog record on the Django backend.
  Future<Map<String, dynamic>> verifyLicense({
    required String query,
    required String method,
    String locationName = 'Debre Tabor Checkpoint',
    double? latitude,
    double? longitude,
    String notes = '',
  }) async {
    final baseUrl = await getBaseUrl();
    var token = await getToken();
    final parsed = parseScannedCode(query);
    final fieldKey = parsed['type'] == 'qr_payload'
        ? 'qr_payload'
        : (parsed['type'] == 'token' ? 'token' : 'license_number');
    final fieldVal = parsed['value'] ?? query.trim();

    if (fieldVal.isEmpty) {
      throw Exception('Scanned code is empty.');
    }

    final effectiveMethod = method == 'QR_SCAN' ? 'QR_SCAN' : 'MANUAL_SEARCH';

    final body = jsonEncode(<String, dynamic>{
      fieldKey: fieldVal,
      'inspection_method': effectiveMethod,
      'location_name': locationName,
      'notes': notes,
      if (latitude != null) 'latitude': latitude.toStringAsFixed(6),
      if (longitude != null) 'longitude': longitude.toStringAsFixed(6),
    });

    try {
      var res = await http
          .post(
            Uri.parse('$baseUrl/verify/license/'),
            headers: {
              'Content-Type': 'application/json',
              if (token != null) 'Authorization': 'Bearer $token',
            },
            body: body,
          )
          .timeout(_timeout);

      if (res.statusCode == 401 && await _tryRefreshToken()) {
        token = await getToken();
        res = await http
            .post(
              Uri.parse('$baseUrl/verify/license/'),
              headers: {
                'Content-Type': 'application/json',
                if (token != null) 'Authorization': 'Bearer $token',
              },
              body: body,
            )
            .timeout(_timeout);
      }

      final decoded = _safeDecode(res.body);
      final data = decoded is Map<String, dynamic> ? decoded : <String, dynamic>{};
      if (res.statusCode != 200) {
        throw Exception(data['detail'] ?? 'Verification failed (HTTP ${res.statusCode}).');
      }
      return data;
    } catch (e) {
      _throwNetworkError(e, baseUrl);
    }
  }

  Future<List<dynamic>> fetchInspections() async {
    final baseUrl = await getBaseUrl();
    var token = await getToken();
    try {
      var res = await http
          .get(
            Uri.parse('$baseUrl/verify/inspections/'),
            headers: {
              'Content-Type': 'application/json',
              if (token != null) 'Authorization': 'Bearer $token',
            },
          )
          .timeout(_timeout);

      if (res.statusCode == 401 && await _tryRefreshToken()) {
        token = await getToken();
        res = await http
            .get(
              Uri.parse('$baseUrl/verify/inspections/'),
              headers: {
                'Content-Type': 'application/json',
                if (token != null) 'Authorization': 'Bearer $token',
              },
            )
            .timeout(_timeout);
      }

      if (res.statusCode != 200) {
        throw Exception('Failed to load inspection logs (HTTP ${res.statusCode}).');
      }
      final data = _safeDecode(res.body);
      if (data is Map<String, dynamic> && data.containsKey('results')) {
        return data['results'] as List<dynamic>;
      }
      if (data is List<dynamic>) return data;
      return <dynamic>[];
    } catch (e) {
      _throwNetworkError(e, baseUrl);
    }
  }
}
