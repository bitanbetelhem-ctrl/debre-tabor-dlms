import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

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

  String _formatTimestamp(dynamic raw) {
    if (raw == null) return '';
    final dt = DateTime.tryParse(raw.toString());
    if (dt == null) return raw.toString();
    return DateFormat('yyyy-MM-dd HH:mm:ss').format(dt.toLocal());
  }

  @override
  Widget build(BuildContext context) {
    final found = result['found'] == true;
    final status = (result['result_status'] ?? 'NOT_FOUND').toString();
    final color = _statusColor(status);
    final lic = found ? result['license'] as Map<String, dynamic>? : null;
    final holder = lic?['holder_detail'] as Map<String, dynamic>?;
    final category = lic?['category_detail'] as Map<String, dynamic>?;
    final photoUrl = holder?['photo']?.toString();
    final statusReason = lic?['status_reason']?.toString() ?? '';
    final scannedQuery = (result['scanned_query'] ?? '').toString();
    final method = (result['inspection_method'] ?? '').toString();

    return Scaffold(
      appBar: AppBar(title: const Text('Verification Result')),
      body: SingleChildScrollView(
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
                if (photoUrl != null && photoUrl.isNotEmpty)
                  CircleAvatar(
                    radius: 40,
                    backgroundImage: NetworkImage(photoUrl),
                    backgroundColor: color.withValues(alpha: 0.12),
                  )
                else
                  Icon(
                    status == 'ACTIVE'
                        ? Icons.verified_user
                        : (found ? Icons.warning_amber_rounded : Icons.cancel),
                    size: 64,
                    color: color,
                  ),
                const SizedBox(height: 10),
                Text(
                  status,
                  style: TextStyle(
                    fontSize: 26,
                    fontWeight: FontWeight.w900,
                    color: color,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  status == 'ACTIVE'
                      ? 'Valid Driving License — Cleared to Drive'
                      : (found
                          ? 'Attention Required — License Is Not Active'
                          : (result['message'] ?? 'No matching license found.')
                              .toString()),
                  textAlign: TextAlign.center,
                  style: const TextStyle(fontSize: 13, color: Colors.black87),
                ),
                if (found && lic != null) ...[
                  const Divider(height: 28),
                  _row('Full Name', (holder?['full_name'] ?? 'N/A').toString()),
                  _row('License #', (lic['license_number'] ?? '').toString(), mono: true),
                  _row(
                    'Category',
                    '${category?['code'] ?? ''} — ${category?['name'] ?? ''}',
                  ),
                  _row('Phone', (holder?['phone'] ?? 'N/A').toString()),
                  if ((holder?['driving_school_name'] ?? '').toString().isNotEmpty)
                    _row(
                      'School',
                      holder!['driving_school_name'].toString(),
                    ),
                  _row('Issue Date', (lic['issue_date'] ?? '').toString()),
                  _row('Expiry Date', (lic['expiry_date'] ?? '').toString()),
                  _row('Renewals', (lic['renewal_count'] ?? 0).toString()),
                  if (statusReason.isNotEmpty)
                    _row('Remarks', statusReason),
                ],
                const Divider(height: 28),
                if (scannedQuery.isNotEmpty)
                  Text(
                    'Scanned: $scannedQuery',
                    textAlign: TextAlign.center,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 10,
                      fontFamily: 'monospace',
                      color: Colors.black54,
                    ),
                  ),
                const SizedBox(height: 4),
                Text(
                  'Inspection Log #${result['inspection_id'] ?? '-'} • $method'
                  '${result['inspected_at'] != null ? '\n${_formatTimestamp(result['inspected_at'])}' : ''}',
                  textAlign: TextAlign.center,
                  style: const TextStyle(fontSize: 11, color: Colors.black54),
                ),
                const SizedBox(height: 18),
                SizedBox(
                  width: double.infinity,
                  child: FilledButton.icon(
                    onPressed: () => Navigator.pop(context),
                    icon: const Icon(Icons.qr_code_scanner),
                    label: const Text('Scan Next License'),
                    style: FilledButton.styleFrom(
                      padding: const EdgeInsets.symmetric(vertical: 14),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _row(String label, String value, {bool mono = false}) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 5),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 92,
            child: Text(
              label,
              style: const TextStyle(
                fontSize: 12,
                color: Colors.black54,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: TextStyle(
                fontSize: 13,
                fontWeight: FontWeight.bold,
                fontFamily: mono ? 'monospace' : null,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
