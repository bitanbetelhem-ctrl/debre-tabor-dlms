import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import '../services/api_service.dart';
import 'verification_result_screen.dart';

class ManualSearchScreen extends StatefulWidget {
  const ManualSearchScreen({super.key});

  @override
  State<ManualSearchScreen> createState() => _ManualSearchScreenState();
}

class _ManualSearchScreenState extends State<ManualSearchScreen> {
  final _api = ApiService();
  final _queryCtrl = TextEditingController();
  final _locationCtrl = TextEditingController(text: 'Tewodros Square, Debre Tabor');
  final _notesCtrl = TextEditingController();
  bool _loading = false;

  @override
  void dispose() {
    _queryCtrl.dispose();
    _locationCtrl.dispose();
    _notesCtrl.dispose();
    super.dispose();
  }

  Future<Position?> _tryGetPosition() async {
    try {
      final enabled = await Geolocator.isLocationServiceEnabled();
      if (!enabled) return null;
      var perm = await Geolocator.checkPermission();
      if (perm == LocationPermission.denied) {
        perm = await Geolocator.requestPermission();
        if (perm == LocationPermission.denied || perm == LocationPermission.deniedForever) {
          return null;
        }
      }
      return await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.medium,
          timeLimit: Duration(seconds: 4),
        ),
      );
    } catch (_) {
      return null;
    }
  }

  Future<void> _search([String? preset]) async {
    final q = (preset ?? _queryCtrl.text).trim();
    if (q.isEmpty) return;
    if (preset != null) _queryCtrl.text = preset;

    setState(() => _loading = true);
    try {
      final pos = await _tryGetPosition();
      final result = await _api.verifyLicense(
        query: q,
        method: 'MANUAL_SEARCH',
        locationName: _locationCtrl.text.trim(),
        latitude: pos?.latitude,
        longitude: pos?.longitude,
        notes: _notesCtrl.text.trim(),
      );
      if (!mounted) return;
      await Navigator.push(
        context,
        MaterialPageRoute(builder: (_) => VerificationResultScreen(result: result)),
      );
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Error: $e'), backgroundColor: Colors.red),
        );
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        const Text(
          'Manual License Number Lookup',
          style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
        ),
        const SizedBox(height: 6),
        const Text(
          'Enter a driving license number or paste a QR payload to verify live status.',
          style: TextStyle(fontSize: 12, color: Colors.black54),
        ),
        const SizedBox(height: 16),
        TextField(
          controller: _queryCtrl,
          textCapitalization: TextCapitalization.characters,
          decoration: const InputDecoration(
            labelText: 'License Number (e.g. DT-DL-2025-00101)',
            prefixIcon: Icon(Icons.credit_card),
            border: OutlineInputBorder(),
          ),
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _locationCtrl,
          decoration: const InputDecoration(
            labelText: 'Checkpoint Location',
            prefixIcon: Icon(Icons.location_on),
            border: OutlineInputBorder(),
          ),
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _notesCtrl,
          decoration: const InputDecoration(
            labelText: 'Roadside Notes (optional)',
            prefixIcon: Icon(Icons.note),
            border: OutlineInputBorder(),
          ),
        ),
        const SizedBox(height: 16),
        FilledButton.icon(
          onPressed: _loading ? null : () => _search(),
          icon: const Icon(Icons.search),
          label: Text(_loading ? 'Checking...' : 'Verify License'),
          style: FilledButton.styleFrom(padding: const EdgeInsets.symmetric(vertical: 14)),
        ),
        const SizedBox(height: 20),
        const Text(
          'Quick Demo Lookups',
          style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold, color: Colors.black54),
        ),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 6,
          children: [
            ActionChip(
              label: const Text('DT-DL-2025-00101 (Active)'),
              onPressed: () => _search('DT-DL-2025-00101'),
            ),
            ActionChip(
              label: const Text('DT-DL-2021-00042 (Expired)'),
              onPressed: () => _search('DT-DL-2021-00042'),
            ),
          ],
        ),
      ],
    );
  }
}
