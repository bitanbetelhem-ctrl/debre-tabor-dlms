import 'package:flutter/material.dart';
import '../services/api_service.dart';

/// Reusable dialog allowing Traffic Police Officers to configure and live-test
/// the backend Django REST API base URL (e.g. Wi-Fi LAN IP on a physical phone).
class ServerConfigDialog extends StatefulWidget {
  final ApiService api;
  const ServerConfigDialog({super.key, required this.api});

  static Future<String?> show(BuildContext context, ApiService api) {
    return showDialog<String>(
      context: context,
      builder: (_) => ServerConfigDialog(api: api),
    );
  }

  @override
  State<ServerConfigDialog> createState() => _ServerConfigDialogState();
}

class _ServerConfigDialogState extends State<ServerConfigDialog> {
  final _ctrl = TextEditingController();
  bool _testing = false;
  String? _statusMsg;
  bool _statusOk = false;

  @override
  void initState() {
    super.initState();
    widget.api.getBaseUrl().then((url) {
      if (mounted) _ctrl.text = url;
    });
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  Future<void> _test() async {
    setState(() {
      _testing = true;
      _statusMsg = null;
    });
    try {
      final result = await widget.api.testConnection(_ctrl.text);
      final data = result['data'] as Map<String, dynamic>;
      if (mounted) {
        setState(() {
          _ctrl.text = result['url'].toString();
          _statusOk = true;
          _statusMsg = 'Connected! DB: ${data['database_backend']} (${data['status']})';
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _statusOk = false;
          _statusMsg = e.toString().replaceFirst('Exception: ', '');
        });
      }
    } finally {
      if (mounted) setState(() => _testing = false);
    }
  }

  Future<void> _save() async {
    final saved = await widget.api.setBaseUrl(_ctrl.text);
    if (mounted) Navigator.pop(context, saved);
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Backend API Server URL'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Defaults to the live 24/7 Railway cloud backend. You can override it below for local testing:',
              style: TextStyle(fontSize: 12, color: Colors.black54),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: _ctrl,
              keyboardType: TextInputType.url,
              decoration: const InputDecoration(
                labelText: 'API Base URL',
                hintText: ApiService.defaultBaseUrl,
                border: OutlineInputBorder(),
              ),
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: [
                ActionChip(
                  label: const Text('Cloud (Railway)', style: TextStyle(fontSize: 11)),
                  onPressed: () => _ctrl.text = ApiService.defaultBaseUrl,
                ),
                ActionChip(
                  label: const Text('Emulator (10.0.2.2)', style: TextStyle(fontSize: 11)),
                  onPressed: () => _ctrl.text = 'http://10.0.2.2:8000/api',
                ),
                ActionChip(
                  label: const Text('Localhost', style: TextStyle(fontSize: 11)),
                  onPressed: () => _ctrl.text = 'http://127.0.0.1:8000/api',
                ),
              ],
            ),
            if (_statusMsg != null) ...[
              const SizedBox(height: 12),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: _statusOk ? Colors.green.shade50 : Colors.red.shade50,
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(
                    color: _statusOk ? Colors.green.shade300 : Colors.red.shade300,
                  ),
                ),
                child: Text(
                  _statusMsg!,
                  style: TextStyle(
                    fontSize: 12,
                    color: _statusOk ? Colors.green.shade900 : Colors.red.shade900,
                  ),
                ),
              ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _testing ? null : _test,
          child: _testing
              ? const SizedBox(height: 14, width: 14, child: CircularProgressIndicator(strokeWidth: 2))
              : const Text('Test Connection'),
        ),
        TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
        FilledButton(onPressed: _save, child: const Text('Save')),
      ],
    );
  }
}
