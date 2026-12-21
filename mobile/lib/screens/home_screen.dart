import 'package:flutter/material.dart';
import '../services/api_service.dart';
import '../widgets/server_config_dialog.dart';
import 'qr_scanner_screen.dart';
import 'manual_search_screen.dart';
import 'inspection_logs_screen.dart';

class HomeScreen extends StatefulWidget {
  final Map<String, dynamic> user;
  final VoidCallback onLogout;
  const HomeScreen({super.key, required this.user, required this.onLogout});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _api = ApiService();
  int _index = 0;

  @override
  Widget build(BuildContext context) {
    const screens = [
      QrScannerScreen(),
      ManualSearchScreen(),
      InspectionLogsScreen(),
    ];

    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('DT License Verifier', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
            Text(
              '${widget.user['full_name'] ?? widget.user['username']} (${widget.user['role']})',
              style: const TextStyle(fontSize: 11, color: Colors.amberAccent),
            ),
          ],
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.settings),
            tooltip: 'Backend API Server URL',
            onPressed: () => ServerConfigDialog.show(context, _api),
          ),
          IconButton(
            icon: const Icon(Icons.logout),
            tooltip: 'Sign Out',
            onPressed: widget.onLogout,
          ),
        ],
      ),
      body: screens[_index],
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() => _index = i),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.qr_code_scanner), label: 'Scan QR'),
          NavigationDestination(icon: Icon(Icons.search), label: 'Search'),
          NavigationDestination(icon: Icon(Icons.history), label: 'Logs'),
        ],
      ),
    );
  }
}
