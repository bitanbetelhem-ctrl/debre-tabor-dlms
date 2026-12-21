import 'package:flutter/material.dart';

class VerificationResultScreen extends StatelessWidget {
  final Map<String, dynamic> result;
  const VerificationResultScreen({super.key, required this.result});

  Color _statusColor(String status) {
    switch (status) {
      case 'ACTIVE':
        return Colors.green.shade700;
      case 'EXPIRED':
        return Colors.amber.shade800;
      case 'SUSPENDED':
        return Colors.deepOrange.shade700;
      default:
        return Colors.red.shade700;
    }
  }

  @override
  Widget build(BuildContext context) {
    final found = result['found'] == true;
    final status = (result['result_status'] ?? 'NOT_FOUND').toString();
    final color = _statusColor(status);
    final lic = found ? result['license'] as Map<String, dynamic> : null;
    final holder = lic?['holder_detail'] as Map<String, dynamic>?;
    final category = lic?['category_detail'] as Map<String, dynamic>?;

    return Scaffold(
      appBar: AppBar(title: const Text('Verification Result')),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Card(
          elevation: 4,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(18),
            side: BorderSide(color: color, width: 2),
          ),
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(
                  status == 'ACTIVE' ? Icons.check_circle : Icons.warning_amber_rounded,
                  size: 64,
                  color: color,
                ),
                const SizedBox(height: 8),
                Text(
                  status,
                  style: TextStyle(fontSize: 26, fontWeight: FontWeight.w900, color: color),
                ),
                const SizedBox(height: 4),
                Text(
                  status == 'ACTIVE'
                      ? 'Valid Driving License — Cleared'
                      : (found ? 'Attention Required — Not Active' : (result['message'] ?? 'Not Found').toString()),
                  textAlign: TextAlign.center,
                  style: const TextStyle(fontSize: 13, color: Colors.black87),
                ),
                if (found && lic != null) ...[
                  const Divider(height: 28),
                  _row('Full Name', (holder?['full_name'] ?? 'N/A').toString()),
                  _row('License #', (lic['license_number'] ?? '').toString()),
                  _row('Category', '${category?['code'] ?? ''} — ${category?['name'] ?? ''}'),
                  _row('Issue Date', (lic['issue_date'] ?? '').toString()),
                  _row('Expiry Date', (lic['expiry_date'] ?? '').toString()),
                  _row('Renewals', (lic['renewal_count'] ?? 0).toString()),
                ],
                const Divider(height: 28),
                Text(
                  'Inspection Log #${result['inspection_id']} saved',
                  style: const TextStyle(fontSize: 11, color: Colors.black54),
                ),
                const SizedBox(height: 16),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton(
                    onPressed: () => Navigator.pop(context),
                    child: const Text('Done'),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _row(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 5),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 95,
            child: Text(label, style: const TextStyle(fontSize: 12, color: Colors.black54, fontWeight: FontWeight.w600)),
          ),
          Expanded(
            child: Text(value, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.bold)),
          ),
        ],
      ),
    );
  }
}
