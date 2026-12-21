import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  History,
  MapPin,
  QrCode,
  Search,
  ShieldX,
  UserCircle,
  X,
} from 'lucide-react';
import api, { extractError } from '../api';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';

export default function TrafficPoliceDashboard() {
  const [query, setQuery] = useState('');
  const [locationName, setLocationName] = useState('Tewodros Square Checkpoint, Debre Tabor');
  const [notes, setNotes] = useState('');
  const [gps, setGps] = useState({ lat: null, lon: null });
  const [result, setResult] = useState(null);
  const [inspections, setInspections] = useState([]);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState('');

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const timerRef = useRef(null);

  const loadInspections = async () => {
    try {
      const res = await api.get('/verify/inspections/');
      setInspections(res.data.results || res.data);
    } catch (err) {
      setError(extractError(err));
    }
  };

  useEffect(() => {
    loadInspections();
    return () => stopScanner();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const captureGps = () => {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(
      (pos) => setGps({ lat: pos.coords.latitude.toFixed(6), lon: pos.coords.longitude.toFixed(6) }),
      () => setGps({ lat: '11.850000', lon: '38.016700' })
    );
  };

  const verifyNow = async (overrideQuery, method = 'MANUAL_SEARCH') => {
    const q = (overrideQuery ?? query).trim();
    if (!q) return;
    setError('');
    try {
      const isQr = method === 'QR_SCAN' || q.toUpperCase().startsWith('DTDLMS|');
      const res = await api.post('/verify/license/', {
        [isQr ? 'qr_payload' : 'license_number']: q,
        inspection_method: isQr ? 'QR_SCAN' : 'MANUAL_SEARCH',
        location_name: locationName,
        latitude: gps.lat,
        longitude: gps.lon,
        notes,
      });
      setResult(res.data);
      await loadInspections();
    } catch (err) {
      setError(extractError(err));
    }
  };

  const startScanner = async () => {
    setError('');
    captureGps();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment' },
      });
      streamRef.current = stream;
      setScanning(true);
      setTimeout(() => {
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          videoRef.current.play().catch(() => {});
        }
      }, 100);

      // Use native BarcodeDetector if available (Chrome/Edge/Android)
      if ('BarcodeDetector' in window) {
        const detector = new window.BarcodeDetector({ formats: ['qr_code'] });
        timerRef.current = setInterval(async () => {
          if (videoRef.current && videoRef.current.readyState === 4) {
            try {
              const codes = await detector.detect(videoRef.current);
              if (codes.length > 0 && codes[0].rawValue) {
                const raw = codes[0].rawValue;
                stopScanner();
                setQuery(raw);
                verifyNow(raw, 'QR_SCAN');
              }
            } catch {
              // continue scanning
            }
          }
        }, 450);
      }
    } catch (err) {
      setError(`Camera access unavailable: ${err.message}. Use manual license search below.`);
    }
  };

  const stopScanner = () => {
    if (timerRef.current) clearInterval(timerRef.current);
    timerRef.current = null;
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setScanning(false);
  };

  const bannerStyle = (status) => {
    if (status === 'ACTIVE') return 'border-emerald-500 bg-emerald-50 text-emerald-900';
    if (status === 'EXPIRED') return 'border-amber-500 bg-amber-50 text-amber-900';
    if (status === 'SUSPENDED') return 'border-orange-500 bg-orange-50 text-orange-900';
    return 'border-red-500 bg-red-50 text-red-900';
  };

  return (
    <Layout
      title="Traffic Police Real-Time License Verification"
      subtitle="Scan a digital driving license QR code via camera or search by license number. Every roadside check is automatically logged."
    >
      {error && (
        <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left: Search & QR Scanner */}
        <div className="lg:col-span-6 space-y-4">
          <div className="card p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <QrCode className="h-5 w-5 text-gov-700" />
                Verify Driving License
              </div>
              {!scanning ? (
                <button onClick={startScanner} className="btn-primary text-xs py-1.5">
                  <Camera className="h-3.5 w-3.5" /> Scan QR Camera
                </button>
              ) : (
                <button onClick={stopScanner} className="btn-danger text-xs py-1.5">
                  <X className="h-3.5 w-3.5" /> Stop Camera
                </button>
              )}
            </div>

            {scanning && (
              <div className="relative overflow-hidden rounded-xl bg-slate-900 aspect-video">
                <video ref={videoRef} className="h-full w-full object-cover" />
                <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
                  <div className="h-40 w-40 rounded-2xl border-2 border-amber-300 shadow-[0_0_0_9999px_rgba(0,0,0,0.35)]" />
                </div>
                <div className="absolute bottom-2 left-0 right-0 text-center text-[11px] font-semibold text-white">
                  Align Driving License QR Code inside the frame
                </div>
              </div>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                verifyNow();
              }}
              className="space-y-3"
            >
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  License Number or QR Payload
                </label>
                <div className="flex gap-2">
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="e.g. DT-DL-2025-00101 or DTDLMS|..."
                    className="input-field flex-1 font-mono text-xs"
                  />
                  <button type="submit" className="btn-primary text-xs">
                    <Search className="h-4 w-4" /> Verify
                  </button>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 flex items-center gap-1 text-xs font-semibold text-slate-700">
                    <MapPin className="h-3.5 w-3.5 text-emerald-600" /> Checkpoint Location
                  </label>
                  <input
                    value={locationName}
                    onChange={(e) => setLocationName(e.target.value)}
                    className="input-field text-xs"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">Inspection Notes</label>
                  <input
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Routine check..."
                    className="input-field text-xs"
                  />
                </div>
              </div>
            </form>

            {/* Quick demo buttons */}
            <div className="border-t border-slate-100 pt-3 flex flex-wrap gap-2 items-center text-[11px]">
              <span className="font-semibold text-slate-500">Quick Demo:</span>
              <button
                type="button"
                onClick={() => {
                  setQuery('DT-DL-2025-00101');
                  verifyNow('DT-DL-2025-00101', 'MANUAL_SEARCH');
                }}
                className="rounded-md bg-emerald-50 border border-emerald-200 px-2 py-1 font-mono font-semibold text-emerald-800 hover:bg-emerald-100"
              >
                DT-DL-2025-00101 (Active)
              </button>
              <button
                type="button"
                onClick={() => {
                  setQuery('DT-DL-2021-00042');
                  verifyNow('DT-DL-2021-00042', 'MANUAL_SEARCH');
                }}
                className="rounded-md bg-amber-50 border border-amber-200 px-2 py-1 font-mono font-semibold text-amber-800 hover:bg-amber-100"
              >
                DT-DL-2021-00042 (Expired)
              </button>
            </div>
          </div>
        </div>

        {/* Right: Verification Result */}
        <div className="lg:col-span-6">
          {!result ? (
            <div className="card p-10 text-center text-slate-500 h-full flex flex-col items-center justify-center">
              <QrCode className="h-12 w-12 text-slate-300 mb-3" />
              <div className="text-sm font-semibold text-slate-700">Ready for Roadside Verification</div>
              <p className="mt-1 text-xs max-w-xs">
                Scan a driver's QR code or enter a license number to verify status and log the inspection.
              </p>
            </div>
          ) : !result.found ? (
            <div className={`rounded-2xl border-2 p-6 ${bannerStyle('NOT_FOUND')}`}>
              <div className="flex items-center gap-3">
                <ShieldX className="h-10 w-10 text-red-600" />
                <div>
                  <div className="text-lg font-extrabold">LICENSE NOT FOUND</div>
                  <p className="text-sm">{result.message}</p>
                </div>
              </div>
              <div className="mt-4 text-xs font-mono opacity-80">
                Inspection #{result.inspection_id} logged at {new Date(result.inspected_at).toLocaleString()}
              </div>
            </div>
          ) : (
            <div className={`rounded-2xl border-2 p-6 shadow-md ${bannerStyle(result.result_status)}`}>
              <div className="flex items-center justify-between gap-3 border-b border-current/15 pb-4">
                <div className="flex items-center gap-2.5">
                  {result.result_status === 'ACTIVE' ? (
                    <CheckCircle2 className="h-8 w-8 text-emerald-600" />
                  ) : (
                    <AlertTriangle className="h-8 w-8" />
                  )}
                  <div>
                    <div className="text-xl font-extrabold">{result.result_status}</div>
                    <div className="text-xs font-medium opacity-80">
                      {result.is_valid ? 'Valid to Drive — Cleared' : 'Action Required — Not Valid'}
                    </div>
                  </div>
                </div>
                <StatusBadge status={result.result_status} />
              </div>

              <div className="mt-4 flex gap-4 items-center">
                {result.license.holder_detail?.photo ? (
                  <img
                    src={result.license.holder_detail.photo}
                    alt="Driver"
                    className="h-20 w-20 rounded-xl object-cover border-2 border-white shadow"
                  />
                ) : (
                  <div className="h-20 w-20 rounded-xl bg-white/70 flex items-center justify-center border border-current/15">
                    <UserCircle className="h-12 w-12 opacity-60" />
                  </div>
                )}
                <div className="space-y-1 text-sm">
                  <div className="text-lg font-extrabold">{result.license.holder_detail?.full_name}</div>
                  <div className="font-mono font-bold">{result.license.license_number}</div>
                  <div className="text-xs">
                    Authorized Category:{' '}
                    <strong>
                      {result.license.category_detail?.code} — {result.license.category_detail?.name}
                    </strong>
                  </div>
                  <div className="text-xs">
                    Issued: <strong>{result.license.issue_date}</strong> &bull; Expiry:{' '}
                    <strong>{result.license.expiry_date}</strong>
                  </div>
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-current/15 text-[11px] font-mono opacity-80">
                Inspection #{result.inspection_id} ({result.inspection_method}) &bull;{' '}
                {new Date(result.inspected_at).toLocaleString()}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Inspection History */}
      <div className="mt-6 card overflow-x-auto">
        <div className="px-5 py-3 border-b border-slate-100 flex items-center gap-2 text-sm font-bold text-slate-900">
          <History className="h-4 w-4 text-gov-700" />
          Recent Roadside Inspection Logs ({inspections.length})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-4 py-2.5">Timestamp</th>
              <th className="px-4 py-2.5">Query / License</th>
              <th className="px-4 py-2.5">Method</th>
              <th className="px-4 py-2.5">Result</th>
              <th className="px-4 py-2.5">Location</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {inspections.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                  No roadside inspections logged yet.
                </td>
              </tr>
            ) : (
              inspections.map((log) => (
                <tr key={log.id}>
                  <td className="px-4 py-2.5 text-slate-500 whitespace-nowrap">
                    {new Date(log.inspected_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 font-mono font-semibold">{log.searched_query}</td>
                  <td className="px-4 py-2.5">{log.inspection_method}</td>
                  <td className="px-4 py-2.5"><StatusBadge status={log.result_status} /></td>
                  <td className="px-4 py-2.5 text-slate-600">{log.location_name}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </Layout>
  );
}
