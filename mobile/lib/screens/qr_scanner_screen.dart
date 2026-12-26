import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import 'package:permission_handler/permission_handler.dart';
import '../services/api_service.dart';
import 'verification_result_screen.dart';

class QrScannerScreen extends StatefulWidget {
  const QrScannerScreen({super.key});

  @override
  State<QrScannerScreen> createState() => _QrScannerScreenState();
}

class _QrScannerScreenState extends State<QrScannerScreen>
    with WidgetsBindingObserver {
  final _api = ApiService();
  late final MobileScannerController _controller;

  bool _starting = false;
  bool _processing = false;
  bool _showingResult = false;
  bool _torchOn = false;
  bool _permissionDenied = false;
  bool _permanentlyDenied = false;
  String? _cameraError;
  String _statusText = 'Initializing camera...';

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _controller = MobileScannerController(
      facing: CameraFacing.back,
      autoStart: false,
      detectionSpeed: DetectionSpeed.noDuplicates,
      torchEnabled: false,
      returnImage: false,
      formats: const [
        BarcodeFormat.qrCode,
        BarcodeFormat.code128,
        BarcodeFormat.code39,
        BarcodeFormat.pdf417,
        BarcodeFormat.dataMatrix,
      ],
    );
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _initAndStartCamera();
    });
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (!mounted) return;
    switch (state) {
      case AppLifecycleState.resumed:
        if (!_showingResult && !_processing) {
          _initAndStartCamera();
        }
        break;
      case AppLifecycleState.inactive:
      case AppLifecycleState.paused:
      case AppLifecycleState.hidden:
      case AppLifecycleState.detached:
        _safeStopCamera();
        break;
    }
  }

  Future<void> _safeStopCamera() async {
    try {
      if (_controller.value.isRunning) {
        await _controller.stop();
      }
    } catch (_) {
      // Ignore stop errors when camera is already stopped or disposed
    }
  }

  Future<void> _initAndStartCamera() async {
    if (_starting || !mounted) return;
    setState(() {
      _starting = true;
      _cameraError = null;
      _statusText = 'Checking camera permission...';
    });

    try {
      var camStatus = await Permission.camera.status;
      if (!camStatus.isGranted) {
        camStatus = await Permission.camera.request();
      }

      if (!camStatus.isGranted) {
        if (!mounted) return;
        setState(() {
          _permissionDenied = true;
          _permanentlyDenied = camStatus.isPermanentlyDenied;
          _cameraError = camStatus.isPermanentlyDenied
              ? 'Camera permission is permanently denied. Enable it in Android Settings.'
              : 'Camera permission is required to scan driving license QR codes.';
          _statusText = 'Camera permission denied';
        });
        return;
      }

      if (!mounted) return;
      setState(() {
        _permissionDenied = false;
        _permanentlyDenied = false;
        _statusText = 'Starting back camera...';
      });

      if (!_controller.value.isRunning) {
        await _controller.start(cameraDirection: CameraFacing.back);
      }

      if (mounted) {
        setState(() {
          _cameraError = null;
          _statusText = 'Align Driver License QR Code or Barcode';
        });
      }
    } on MobileScannerException catch (e) {
      if (!mounted) return;
      final detail = e.errorDetails?.message;
      setState(() {
        _cameraError = detail != null && detail.isNotEmpty
            ? '${e.errorCode.name}: $detail'
            : 'Camera error (${e.errorCode.name}). Tap Retry to reinitialize.';
        _statusText = 'Camera unavailable';
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _cameraError = 'Unable to start camera: $e';
        _statusText = 'Camera unavailable';
      });
    } finally {
      if (mounted) {
        setState(() => _starting = false);
      }
    }
  }

  Future<Position?> _tryGetPosition() async {
    try {
      final enabled = await Geolocator.isLocationServiceEnabled();
      if (!enabled) return null;
      var perm = await Geolocator.checkPermission();
      if (perm == LocationPermission.denied) {
        perm = await Geolocator.requestPermission();
        if (perm == LocationPermission.denied ||
            perm == LocationPermission.deniedForever) {
          return null;
        }
      }
      return await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.high,
          timeLimit: Duration(seconds: 4),
        ),
      );
    } catch (_) {
      return null;
    }
  }

  String? _extractBarcodeValue(BarcodeCapture capture) {
    for (final barcode in capture.barcodes) {
      final raw = barcode.rawValue?.trim();
      if (raw != null && raw.isNotEmpty) return raw;
      final display = barcode.displayValue?.trim();
      if (display != null && display.isNotEmpty) return display;
    }
    return null;
  }

  Future<void> _onDetect(BarcodeCapture capture) async {
    if (_processing || _showingResult || !mounted) return;
    final rawValue = _extractBarcodeValue(capture);
    if (rawValue == null || rawValue.isEmpty) return;

    final parsed = ApiService.parseScannedCode(rawValue);
    final previewLabel = parsed['value'] ?? rawValue;

    setState(() {
      _processing = true;
      _statusText = 'Scanned: $previewLabel — Verifying...';
    });

    await _safeStopCamera();

    try {
      final pos = await _tryGetPosition();
      final result = await _api.verifyLicense(
        query: rawValue,
        method: 'QR_SCAN',
        locationName: 'Mobile QR Checkpoint — Debre Tabor',
        latitude: pos?.latitude,
        longitude: pos?.longitude,
      );
      if (!mounted) return;
      _showingResult = true;
      await Navigator.push(
        context,
        MaterialPageRoute(
          builder: (_) => VerificationResultScreen(result: result),
        ),
      );
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              'Verification failed: ${e.toString().replaceFirst('Exception: ', '')}',
            ),
            backgroundColor: Colors.red.shade700,
          ),
        );
      }
    } finally {
      _showingResult = false;
      if (mounted) {
        setState(() {
          _processing = false;
          _torchOn = false;
        });
        await Future<void>.delayed(const Duration(milliseconds: 350));
        if (mounted && !_showingResult) {
          await _initAndStartCamera();
        }
      }
    }
  }

  Future<void> _toggleTorch() async {
    try {
      await _controller.toggleTorch();
      if (mounted) setState(() => _torchOn = !_torchOn);
    } catch (_) {}
  }

  Future<void> _switchCamera() async {
    try {
      await _controller.switchCamera();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Could not switch camera: $e')),
        );
      }
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _controller.dispose();
    super.dispose();
  }

  Widget _buildErrorPanel(String message, {String? code}) {
    return Container(
      color: const Color(0xFF0F172A),
      alignment: Alignment.center,
      padding: const EdgeInsets.all(24),
      child: Card(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.videocam_off, size: 52, color: Colors.redAccent),
              const SizedBox(height: 12),
              const Text(
                'Camera Unavailable',
                style: TextStyle(fontSize: 17, fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 8),
              Text(
                message,
                textAlign: TextAlign.center,
                style: const TextStyle(fontSize: 12, color: Colors.black54),
              ),
              if (code != null && code.isNotEmpty) ...[
                const SizedBox(height: 4),
                Text(
                  code,
                  style: const TextStyle(
                    fontSize: 11,
                    fontFamily: 'monospace',
                    color: Colors.redAccent,
                  ),
                ),
              ],
              const SizedBox(height: 16),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                alignment: WrapAlignment.center,
                children: [
                  FilledButton.icon(
                    onPressed: _starting ? null : _initAndStartCamera,
                    icon: const Icon(Icons.refresh, size: 18),
                    label: const Text('Retry Camera'),
                  ),
                  if (_permissionDenied || _permanentlyDenied)
                    OutlinedButton.icon(
                      onPressed: () => openAppSettings(),
                      icon: const Icon(Icons.settings, size: 18),
                      label: const Text('Open Settings'),
                    ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_cameraError != null) {
      return _buildErrorPanel(_cameraError!);
    }

    return Stack(
      fit: StackFit.expand,
      children: [
        MobileScanner(
          controller: _controller,
          onDetect: _onDetect,
          placeholderBuilder: (context, child) {
            return Container(
              color: const Color(0xFF0F172A),
              alignment: Alignment.center,
              child: const Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  CircularProgressIndicator(color: Colors.amberAccent),
                  SizedBox(height: 12),
                  Text(
                    'Starting camera...',
                    style: TextStyle(color: Colors.white70, fontSize: 13),
                  ),
                ],
              ),
            );
          },
          errorBuilder: (context, error, child) {
            final detail = error.errorDetails?.message;
            return _buildErrorPanel(
              detail != null && detail.isNotEmpty
                  ? detail
                  : 'Ensure CAMERA permission is granted and no other app is using the camera.',
              code: error.errorCode.name,
            );
          },
        ),
        // Scan reticle frame
        Center(
          child: Container(
            width: 245,
            height: 245,
            decoration: BoxDecoration(
              border: Border.all(
                color: _processing ? Colors.greenAccent : Colors.amberAccent,
                width: 3,
              ),
              borderRadius: BorderRadius.circular(20),
            ),
          ),
        ),
        if (_processing)
          Container(
            color: Colors.black54,
            alignment: Alignment.center,
            child: const Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                CircularProgressIndicator(color: Colors.amberAccent),
                SizedBox(height: 12),
                Text(
                  'Verifying Driving License...',
                  style: TextStyle(
                    color: Colors.white,
                    fontSize: 14,
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ],
            ),
          ),
        Positioned(
          bottom: 24,
          left: 16,
          right: 16,
          child: Row(
            children: [
              Expanded(
                child: Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 14,
                    vertical: 11,
                  ),
                  decoration: BoxDecoration(
                    color: Colors.black87,
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    _statusText,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(color: Colors.white, fontSize: 12),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              FloatingActionButton.small(
                heroTag: 'switch_cam',
                onPressed: _switchCamera,
                tooltip: 'Switch Camera',
                child: const Icon(Icons.cameraswitch),
              ),
              const SizedBox(width: 8),
              FloatingActionButton.small(
                heroTag: 'torch_cam',
                onPressed: _toggleTorch,
                tooltip: 'Toggle Flash',
                backgroundColor: _torchOn ? Colors.amber : null,
                child: Icon(_torchOn ? Icons.flash_on : Icons.flash_off),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
