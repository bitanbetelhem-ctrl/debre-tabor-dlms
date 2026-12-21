import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../services/api_service.dart';

class InspectionLogsScreen extends StatefulWidget {
  const InspectionLogsScreen({super.key});

  @override
  State<InspectionLogsScreen> createState() => _InspectionLogsScreenState();
}

class _InspectionLogsScreenState extends State<InspectionLogsScreen> {
  final _api = ApiService();
  final _fmt = DateFormat('yyyy-MM-dd HH:mm');
  late Future<List<dynamic>> _future;

  @override
  void initState() {
    super.initState();
    _future = _api.fetchInspections();
  }

  Future<void> _refresh() async {
    setState(() => _future = _api.fetchInspections());
    await _future;
  }

  String _formatDate(dynamic raw) {
    if (raw == null) return '';
    final dt = DateTime.tryParse(raw.toString());
    return dt != null ? _fmt.format(dt.toLocal()) : raw.toString();
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: _refresh,
      child: FutureBuilder<List<dynamic>>(
        future: _future,
        builder: (context, snap) {
          if (snap.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError) {
            return Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text('Error: ${snap.error}', textAlign: TextAlign.center),
                    const SizedBox(height: 12),
                    FilledButton(onPressed: _refresh, child: const Text('Retry')),
                  ],
                ),
              ),
            );
          }
          final logs = snap.data ?? [];
          if (logs.isEmpty) {
            return ListView(
              children: const [
                SizedBox(height: 120),
                Center(child: Text('No roadside inspections logged yet.')),
              ],
            );
          }
          return ListView.separated(
            padding: const EdgeInsets.all(12),
            itemCount: logs.length,
            separatorBuilder: (_, i) => const SizedBox(height: 8),
            itemBuilder: (_, i) {
              final log = logs[i] as Map<String, dynamic>;
              final status = (log['result_status'] ?? '').toString();
              final isOk = status == 'ACTIVE';
              final isMissing = status == 'NOT_FOUND' || status == 'REVOKED';
              return Card(
                child: ListTile(
                  leading: CircleAvatar(
                    backgroundColor: isOk
                        ? Colors.green.shade100
                        : (isMissing ? Colors.red.shade100 : Colors.amber.shade100),
                    child: Icon(
                      isOk ? Icons.check : (isMissing ? Icons.close : Icons.warning),
                      color: isOk
                          ? Colors.green.shade800
                          : (isMissing ? Colors.red.shade800 : Colors.amber.shade900),
                    ),
                  ),
                  title: Text(
                    (log['searched_query'] ?? '').toString(),
                    style: const TextStyle(
                      fontFamily: 'monospace',
                      fontWeight: FontWeight.bold,
                      fontSize: 13,
                    ),
                  ),
                  subtitle: Text(
                    '${log['inspection_method']} • ${log['location_name'] ?? ''}\n${_formatDate(log['inspected_at'])}',
                    style: const TextStyle(fontSize: 11),
                  ),
                  trailing: Text(
                    status,
                    style: TextStyle(
                      fontWeight: FontWeight.bold,
                      fontSize: 11,
                      color: isOk ? Colors.green.shade800 : Colors.red.shade700,
                    ),
                  ),
                ),
              );
            },
          );
        },
      ),
    );
  }
}
