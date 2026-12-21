import React, { useEffect, useRef, useState } from 'react';
import {
  AlertOctagon,
  CheckCircle2,
  Lock,
  MapPin,
  ShieldAlert,
  ShieldCheck,
  Square,
  Upload,
  Video,
} from 'lucide-react';
import api, { extractError } from '../api';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';

export default function ExaminerDashboard() {
  const [exams, setExams] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [msg, setMsg] = useState({ type: '', text: '' });

  // Alcohol test form
  const [bacLevel, setBacLevel] = useState('0.000');
  const [alcoholNotes, setAlcoholNotes] = useState('');

  // Score form
  const [theoryScore, setTheoryScore] = useState('');
  const [practicalScore, setPracticalScore] = useState('');
  const [remarks, setRemarks] = useState('');

  // Live-only MediaRecorder + Geolocation + Server Capture Session refs/state
  const videoPreviewRef = useRef(null);
  const mediaRecorderRef = useRef(null);
  const streamRef = useRef(null);
  const chunksRef = useRef([]);
  const startTimeRef = useRef(null);
  const timerRef = useRef(null);
  const activeSessionRef = useRef(null);
  const activeGpsRef = useRef(null);

  const [isStarting, setIsStarting] = useState(false);
  const [isRecording, setIsRecording] = useState(false);
  const [elapsedLiveSec, setElapsedLiveSec] = useState(0);
  const [captureSession, setCaptureSession] = useState(null);
  const [pendingUpload, setPendingUpload] = useState(null);
  const [recordedUrl, setRecordedUrl] = useState('');
  const [gps, setGps] = useState({ lat: null, lon: null, accuracy: null, status: 'Not captured' });
  const [uploadingVideo, setUploadingVideo] = useState(false);

  const stopTimer = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  };

  const stopStream = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  };

  const loadExams = async () => {
    try {
      const res = await api.get('/exams/');
      const list = res.data.results || res.data;
      setExams(list);
      if (list.length && !selectedId) {
        selectExam(list[0]);
      } else if (selectedId) {
        const refreshed = list.find((e) => String(e.id) === String(selectedId));
        if (refreshed) selectExam(refreshed, true);
      }
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  useEffect(() => {
    loadExams();
    return () => {
      stopTimer();
      stopStream();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selectExam = (exam, keepVideo = false) => {
    setSelectedId(String(exam.id));
    setTheoryScore(exam.theory_score ?? '');
    setPracticalScore(exam.practical_score ?? '');
    setRemarks(exam.examiner_remarks ?? '');
    setBacLevel(exam.alcohol_bac_level ?? '0.000');
    setAlcoholNotes(exam.alcohol_notes ?? '');
    if (!keepVideo) {
      setPendingUpload(null);
      setRecordedUrl('');
      setCaptureSession(null);
      setElapsedLiveSec(0);
      activeSessionRef.current = null;
    }
  };

  const current = exams.find((e) => String(e.id) === String(selectedId));
  const isAlcoholBlocked =
    current?.alcohol_test_result === 'FAIL' || current?.is_blocked_by_alcohol;
  const isAlcoholPassed = current?.alcohol_test_result === 'PASS';

  const submitAlcoholTest = async (result) => {
    if (!current) return;
    try {
      await api.post(`/exams/${current.id}/alcohol-test/`, {
        alcohol_test_result: result,
        alcohol_bac_level: result === 'FAIL' && Number(bacLevel) === 0 ? '0.080' : bacLevel,
        alcohol_notes: alcoholNotes,
      });
      setMsg({
        type: result === 'FAIL' ? 'error' : 'success',
        text:
          result === 'FAIL'
            ? 'STRICT BLOCK ACTIVATED: Candidate failed alcohol test and is barred from the practical road test.'
            : 'Pre-Exam Alcohol Test passed (Negative). Candidate cleared for practical road test.',
      });
      await loadExams();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const submitScores = async (e) => {
    e.preventDefault();
    if (!current) return;
    try {
      const payload = {
        theory_score: theoryScore !== '' ? theoryScore : null,
        practical_score: practicalScore !== '' ? practicalScore : null,
        examiner_remarks: remarks,
      };
      await api.post(`/exams/${current.id}/score/`, payload);
      setMsg({ type: 'success', text: 'Examination scores recorded and candidate notified.' });
      await loadExams();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  // Strictly requires live browser Geolocation coordinates (no spoofed fallback)
  const acquireLiveGPS = () =>
    new Promise((resolve, reject) => {
      if (!navigator.geolocation) {
        reject(new Error('Geolocation is not supported on this device/browser.'));
        return;
      }
      setGps((g) => ({ ...g, status: 'Acquiring live GPS...' }));
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const locked = {
            lat: pos.coords.latitude.toFixed(6),
            lon: pos.coords.longitude.toFixed(6),
            accuracy: Math.round(pos.coords.accuracy),
            status: 'Live GPS Locked',
          };
          setGps(locked);
          activeGpsRef.current = locked;
          resolve(locked);
        },
        (err) => {
          const reason =
            err.code === 1
              ? 'Location permission denied. Enable GPS/Location to record live exam video.'
              : 'Unable to lock live GPS signal. Move to an open area and retry.';
          setGps({ lat: null, lon: null, accuracy: null, status: reason });
          activeGpsRef.current = null;
          reject(new Error(reason));
        },
        { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 }
      );
    });

  const submitLiveVideoEvidence = async ({ examId, blob, durationSec, session, gpsSnapshot }) => {
    if (!blob || !session?.capture_session_token || !gpsSnapshot?.lat || !gpsSnapshot?.lon) {
      setMsg({
        type: 'error',
        text: 'Live upload blocked: missing capture_session_token or active GPS coordinates.',
      });
      return;
    }

    setUploadingVideo(true);
    const mimeType = blob.type || 'video/webm';
    const ext = mimeType.includes('mp4') ? 'mp4' : 'webm';
    const fileToUpload = new File([blob], `live_exam_${examId}_${Date.now()}.${ext}`, {
      type: mimeType,
    });

    const fd = new FormData();
    fd.append('video_file', fileToUpload);
    fd.append('capture_session_token', session.capture_session_token);
    fd.append('duration_seconds', String(durationSec));
    fd.append('latitude', String(gpsSnapshot.lat));
    fd.append('longitude', String(gpsSnapshot.lon));
    if (gpsSnapshot.accuracy != null) {
      fd.append('gps_accuracy_meters', String(gpsSnapshot.accuracy));
    }
    fd.append('captured_at', new Date().toISOString());
    fd.append(
      'notes',
      `Live-only MediaRecorder capture (Session ${session.capture_session_token.slice(0, 8)}, GPS ±${gpsSnapshot.accuracy ?? '?'}m)`
    );

    try {
      const res = await api.post(`/exams/${examId}/upload-video/`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setMsg({
        type: 'success',
        text: `Verified live video evidence #${res.data.id} saved (SHA-256: ${String(
          res.data.sha256_hash || ''
        ).slice(0, 12)}..., GPS: ${res.data.latitude}, ${res.data.longitude}).`,
      });
      setPendingUpload(null);
      setRecordedUrl('');
      setCaptureSession(null);
      activeSessionRef.current = null;
      await loadExams();
    } catch (err) {
      setPendingUpload({ examId, blob, durationSec, session, gpsSnapshot });
      setMsg({ type: 'error', text: extractError(err) });
    } finally {
      setUploadingVideo(false);
    }
  };

  const startRecording = async () => {
    if (!current || isStarting || isRecording) return;
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setMsg({
        type: 'error',
        text: 'This browser does not support live camera/MediaRecorder capture.',
      });
      return;
    }

    setMsg({ type: '', text: '' });
    setPendingUpload(null);
    setRecordedUrl('');
    setIsStarting(true);

    let liveStream = null;
    try {
      // 1. Lock live GPS coordinates first (required for anti-fraud verification)
      const gpsLocked = await acquireLiveGPS();

      // 2. Open live camera & microphone stream
      liveStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
      streamRef.current = liveStream;

      // 3. Request single-use server capture_session_token & server_started_at
      const sessionRes = await api.post(`/exams/${current.id}/start-capture-session/`, {
        latitude: gpsLocked.lat,
        longitude: gpsLocked.lon,
      });
      const session = sessionRes.data;
      setCaptureSession(session);
      activeSessionRef.current = session;

      if (videoPreviewRef.current) {
        videoPreviewRef.current.srcObject = liveStream;
        videoPreviewRef.current.play().catch(() => {});
      }

      const preferredMime = MediaRecorder.isTypeSupported('video/webm;codecs=vp8,opus')
        ? 'video/webm;codecs=vp8,opus'
        : MediaRecorder.isTypeSupported('video/webm;codecs=vp8')
        ? 'video/webm;codecs=vp8'
        : MediaRecorder.isTypeSupported('video/webm')
        ? 'video/webm'
        : '';

      const mr = preferredMime
        ? new MediaRecorder(liveStream, { mimeType: preferredMime })
        : new MediaRecorder(liveStream);

      const examIdAtStart = current.id;
      chunksRef.current = [];
      startTimeRef.current = Date.now();
      setElapsedLiveSec(0);

      mr.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data);
      };

      mr.onstop = () => {
        stopTimer();
        stopStream();
        if (videoPreviewRef.current) {
          videoPreviewRef.current.srcObject = null;
        }
        const blobType = mr.mimeType || 'video/webm';
        const blob = new Blob(chunksRef.current, { type: blobType });
        const durationSec = Math.max(1, Math.round((Date.now() - startTimeRef.current) / 1000));
        setRecordedUrl(URL.createObjectURL(blob));
        setIsRecording(false);

        const payload = {
          examId: examIdAtStart,
          blob,
          durationSec,
          session: activeSessionRef.current,
          gpsSnapshot: activeGpsRef.current,
        };
        setPendingUpload(payload);
        // Immediately transmit recorded live stream with single-use token & GPS
        submitLiveVideoEvidence(payload);
      };

      mediaRecorderRef.current = mr;
      mr.start(1000);
      setIsRecording(true);
      timerRef.current = setInterval(() => {
        setElapsedLiveSec(Math.max(0, Math.floor((Date.now() - startTimeRef.current) / 1000)));
      }, 500);
    } catch (err) {
      stopTimer();
      stopStream();
      setCaptureSession(null);
      activeSessionRef.current = null;
      setMsg({ type: 'error', text: err?.response ? extractError(err) : err.message });
    } finally {
      setIsStarting(false);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    } else {
      stopTimer();
      stopStream();
      setIsRecording(false);
    }
  };

  return (
    <Layout
      title="Examiner Testing Portal"
      subtitle="Conduct mandatory Pre-Exam Alcohol Tests, record theory/practical scores, and capture tamper-resistant live GPS-tagged road test videos."
    >
      {msg.text && (
        <div
          className={`mb-4 rounded-xl border px-4 py-3 text-sm font-medium ${
            msg.type === 'error'
              ? 'border-red-300 bg-red-50 text-red-800'
              : 'border-emerald-200 bg-emerald-50 text-emerald-800'
          }`}
        >
          {msg.text}
        </div>
      )}

      {exams.length === 0 ? (
        <div className="card p-10 text-center text-slate-500">
          No scheduled examination candidates assigned yet. License Officers schedule exams after payment verification.
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Candidate List */}
          <div className="lg:col-span-4 space-y-3">
            <div className="text-xs font-bold uppercase tracking-wide text-slate-500">
              Scheduled Candidates ({exams.length})
            </div>
            {exams.map((ex) => (
              <button
                key={ex.id}
                onClick={() => selectExam(ex)}
                className={`w-full rounded-xl border p-4 text-left transition ${
                  String(ex.id) === String(selectedId)
                    ? 'border-gov-700 bg-gov-50 shadow-sm'
                    : 'border-slate-200 bg-white hover:bg-slate-50'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-sm text-slate-900">{ex.applicant_name}</span>
                  <StatusBadge status={ex.overall_result} />
                </div>
                <div className="mt-1 font-mono text-xs text-slate-500">
                  {ex.application_number} &bull; {ex.category_code}
                </div>
                <div className="mt-1 flex items-center gap-2 text-[11px]">
                  <span className="text-slate-600">Alcohol:</span>
                  <StatusBadge status={ex.alcohol_test_result} />
                </div>
              </button>
            ))}
          </div>

          {/* Selected Candidate Workspace */}
          {current && (
            <div className="lg:col-span-8 space-y-5">
              {/* STRICT ALCOHOL BLOCK BANNER */}
              {isAlcoholBlocked && (
                <div className="rounded-xl border-2 border-red-600 bg-red-50 p-4 flex items-start gap-3 text-red-900">
                  <AlertOctagon className="h-6 w-6 text-red-600 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-extrabold text-sm">
                      STRICT BUSINESS RULE ACTIVE: CANDIDATE BLOCKED (POSITIVE ALCOHOL TEST)
                    </div>
                    <p className="text-xs mt-1">
                      BAC Reading: <strong>{current.alcohol_bac_level}</strong>. This candidate is
                      automatically blocked from taking, scoring, or recording practical road test video evidence.
                    </p>
                  </div>
                </div>
              )}

              {/* 1. Mandatory Pre-Exam Alcohol Test */}
              <div className="card p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                    <ShieldAlert className="h-4 w-4 text-amber-600" />
                    Step 1: Mandatory Pre-Exam Physical Alcohol Test
                  </div>
                  <StatusBadge status={current.alcohol_test_result} label={current.alcohol_test_result_display} />
                </div>
                <div className="grid gap-3 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">BAC Level</label>
                    <input
                      type="number"
                      step="0.001"
                      value={bacLevel}
                      onChange={(e) => setBacLevel(e.target.value)}
                      className="input-field text-xs"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="mb-1 block text-xs font-semibold text-slate-700">Breathalyzer Notes</label>
                    <input
                      value={alcoholNotes}
                      onChange={(e) => setAlcoholNotes(e.target.value)}
                      placeholder="Device ID, observations..."
                      className="input-field text-xs"
                    />
                  </div>
                </div>
                <div className="mt-4 flex flex-wrap gap-3">
                  <button
                    type="button"
                    onClick={() => submitAlcoholTest('PASS')}
                    className="btn-success text-xs"
                  >
                    <CheckCircle2 className="h-4 w-4" /> Record PASS (Negative)
                  </button>
                  <button
                    type="button"
                    onClick={() => submitAlcoholTest('FAIL')}
                    className="btn-danger text-xs"
                  >
                    <AlertOctagon className="h-4 w-4" /> Record FAIL (Positive — Block Candidate)
                  </button>
                </div>
              </div>

              {/* 2. Exam Scoring */}
              <form onSubmit={submitScores} className="card p-5">
                <div className="text-sm font-bold text-slate-900 mb-3">
                  Step 2: Record Examination Scores (Pass: Theory ≥ {current.passing_theory_score || 74}%, Practical ≥{' '}
                  {current.passing_practical_score || 75}%)
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Theoretical Exam Score (0–100)
                    </label>
                    <input
                      type="number"
                      step="0.5"
                      min="0"
                      max="100"
                      value={theoryScore}
                      onChange={(e) => setTheoryScore(e.target.value)}
                      className="input-field"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Practical Road Test Score (0–100)
                      {!isAlcoholPassed && (
                        <span className="ml-1 text-[10px] font-bold text-red-600">(Locked until Alcohol PASS)</span>
                      )}
                    </label>
                    <input
                      type="number"
                      step="0.5"
                      min="0"
                      max="100"
                      disabled={!isAlcoholPassed}
                      value={practicalScore}
                      onChange={(e) => setPracticalScore(e.target.value)}
                      placeholder={isAlcoholBlocked ? 'BLOCKED — Positive Alcohol Test' : 'Requires Alcohol PASS'}
                      className="input-field disabled:bg-slate-100 disabled:text-red-600"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="mb-1 block text-xs font-semibold text-slate-700">Examiner Remarks</label>
                    <input
                      value={remarks}
                      onChange={(e) => setRemarks(e.target.value)}
                      className="input-field"
                    />
                  </div>
                </div>
                <div className="mt-4 flex items-center justify-between">
                  <div className="text-xs text-slate-500">
                    Current Overall Result: <StatusBadge status={current.overall_result} />
                  </div>
                  <button type="submit" className="btn-primary text-xs">
                    Save Scores
                  </button>
                </div>
              </form>

              {/* 3. STRICT ANTI-FRAUD LIVE-ONLY Video Capture */}
              <div className="card p-5">
                <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                  <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                    <Video className="h-4 w-4 text-gov-700" />
                    Step 3: Live-Only Practical Exam Video Evidence
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
                    <Lock className="h-3 w-3" /> Anti-Fraud Mode: Pre-recorded Uploads Disabled
                  </span>
                </div>

                <div className="mb-3 flex flex-wrap items-center gap-3 text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5 text-emerald-600" />
                    {gps.lat && gps.lon ? `${gps.lat}, ${gps.lon} (±${gps.accuracy}m)` : gps.status}
                  </span>
                  {captureSession && (
                    <span className="inline-flex items-center gap-1 font-mono text-[11px] text-gov-700 bg-gov-50 px-2 py-0.5 rounded">
                      <ShieldCheck className="h-3 w-3" />
                      Session: {captureSession.capture_session_token.slice(0, 8)}… | Start:{' '}
                      {new Date(captureSession.server_started_at).toLocaleTimeString()}
                    </span>
                  )}
                </div>

                {isAlcoholBlocked ? (
                  <div className="rounded-lg bg-red-50 border border-red-200 p-3 text-xs text-red-700">
                    Video recording is disabled because the candidate failed the mandatory Pre-Exam Alcohol Test.
                  </div>
                ) : (
                  <>
                    <div className="relative overflow-hidden rounded-xl bg-slate-900 aspect-video max-h-64 flex items-center justify-center">
                      <video
                        ref={videoPreviewRef}
                        muted={isRecording}
                        playsInline
                        controls={!!recordedUrl && !isRecording}
                        src={!isRecording && recordedUrl ? recordedUrl : undefined}
                        className="h-full w-full object-cover"
                      />
                      {isRecording && (
                        <div className="absolute left-3 top-3 flex items-center gap-2 rounded-full bg-red-600 px-3 py-1 text-xs font-bold text-white shadow">
                          <span className="h-2 w-2 rounded-full bg-white animate-pulse" />
                          LIVE REC &bull; {elapsedLiveSec}s
                        </div>
                      )}
                      {uploadingVideo && (
                        <div className="absolute inset-0 bg-slate-900/70 flex items-center justify-center text-white text-xs font-bold">
                          Verifying server token &amp; uploading live video…
                        </div>
                      )}
                    </div>

                    <p className="mt-2 text-[11px] text-slate-500">
                      Clicking <strong>Start Live Recording</strong> locks your live GPS coordinates, requests a
                      single-use server session token, and transmits the recording automatically the instant you stop
                      (max 120s transmission buffer). Gallery and file uploads are strictly blocked.
                    </p>

                    <div className="mt-3 flex flex-wrap gap-2">
                      {!isRecording ? (
                        <button
                          type="button"
                          disabled={isStarting || uploadingVideo}
                          onClick={startRecording}
                          className="btn-primary text-xs"
                        >
                          <Video className="h-3.5 w-3.5" />
                          {isStarting ? 'Locking GPS & Session…' : 'Start Live Recording'}
                        </button>
                      ) : (
                        <button type="button" onClick={stopRecording} className="btn-danger text-xs">
                          <Square className="h-3.5 w-3.5" /> Stop &amp; Submit Live Video
                        </button>
                      )}
                      {pendingUpload && !isRecording && (
                        <button
                          type="button"
                          disabled={uploadingVideo}
                          onClick={() => submitLiveVideoEvidence(pendingUpload)}
                          className="btn-success text-xs"
                        >
                          <Upload className="h-3.5 w-3.5" />
                          {uploadingVideo ? 'Uploading…' : `Retry Live Submit (${pendingUpload.durationSec}s)`}
                        </button>
                      )}
                    </div>
                  </>
                )}

                {/* Existing Uploaded Video Evidence */}
                {current.video_evidence?.length > 0 && (
                  <div className="mt-4 border-t border-slate-100 pt-3 space-y-2">
                    <div className="text-xs font-bold uppercase text-slate-500">
                      Verified Live Video Evidence ({current.video_evidence.length})
                    </div>
                    {current.video_evidence.map((v) => (
                      <div key={v.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                        <div className="flex flex-wrap justify-between gap-2">
                          <a
                            href={v.video_file}
                            target="_blank"
                            rel="noreferrer"
                            className="font-bold text-gov-700 hover:underline"
                          >
                            Evidence #{v.id} ({v.duration_seconds}s live)
                          </a>
                          <span className="text-slate-500">
                            Server Timestamp: {new Date(v.uploaded_at).toLocaleString()}
                          </span>
                        </div>
                        <div className="mt-1 text-[11px] text-slate-600 font-mono">
                          GPS: {v.latitude || 'N/A'}, {v.longitude || 'N/A'} | SHA256:{' '}
                          {(v.sha256_hash || '').slice(0, 16)}…
                          {v.capture_session_token && (
                            <> | Session: {String(v.capture_session_token).slice(0, 8)}…</>
                          )}
                          {v.elapsed_seconds != null && <> | Elapsed: {v.elapsed_seconds}s</>}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </Layout>
  );
}
