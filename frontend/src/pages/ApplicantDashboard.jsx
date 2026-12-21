import React, { useEffect, useState } from 'react';
import { QRCodeCanvas } from 'qrcode.react';
import {
  Bell,
  CreditCard,
  FileCheck2,
  FilePlus2,
  Printer,
  RefreshCw,
  ScanText,
  Upload,
} from 'lucide-react';
import api, { extractError } from '../api';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';
import SlipModal from '../components/SlipModal';

export default function ApplicantDashboard() {
  const [tab, setTab] = useState('overview');
  const [applications, setApplications] = useState([]);
  const [licenses, setLicenses] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [categories, setCategories] = useState([]);
  const [schools, setSchools] = useState([]);
  const [activeSlip, setActiveSlip] = useState(null);
  const [msg, setMsg] = useState({ type: '', text: '' });

  // New Application Form
  const [newForm, setNewForm] = useState({
    category: '',
    driving_school: '',
    id_card: null,
    education_cert: null,
    medical_clearance: null,
    photo: null,
  });

  // Renewal Form
  const [renewalForm, setRenewalForm] = useState({
    existing_license_number: '',
    medical_clearance: null,
    old_license: null,
  });
  const [penaltyPreview, setPenaltyPreview] = useState(null);

  const loadAll = async () => {
    try {
      const [appsRes, licRes, notifRes, catRes, schRes] = await Promise.all([
        api.get('/applications/'),
        api.get('/licenses/my/'),
        api.get('/notifications/'),
        api.get('/categories/'),
        api.get('/driving-schools/'),
      ]);
      setApplications(appsRes.data.results || appsRes.data);
      setLicenses(licRes.data);
      setNotifications(notifRes.data.results || notifRes.data);
      const cats = catRes.data.results || catRes.data;
      const schs = schRes.data.results || schRes.data;
      setCategories(cats);
      setSchools(schs);
      if (cats.length && !newForm.category) {
        setNewForm((f) => ({ ...f, category: String(cats[0].id) }));
      }
      if (schs.length && !newForm.driving_school) {
        setNewForm((f) => ({ ...f, driving_school: String(schs[0].id) }));
      }
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const flash = (type, text) => {
    setMsg({ type, text });
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleNewSubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData();
    fd.append('application_type', 'NEW');
    fd.append('category', newForm.category);
    fd.append('driving_school', newForm.driving_school);
    if (newForm.id_card) fd.append('id_card', newForm.id_card);
    if (newForm.education_cert) fd.append('education_cert', newForm.education_cert);
    if (newForm.medical_clearance) fd.append('medical_clearance', newForm.medical_clearance);
    if (newForm.photo) fd.append('photo', newForm.photo);

    try {
      const res = await api.post('/applications/', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      flash('success', `Application ${res.data.application_number} submitted with OCR processing!`);
      setTab('overview');
      await loadAll();
    } catch (err) {
      flash('error', extractError(err));
    }
  };

  const previewRenewalPenalty = async (licNum) => {
    const number = (licNum ?? renewalForm.existing_license_number).trim();
    if (!number) return;
    try {
      const res = await api.get(`/licenses/renewal-preview/?license_number=${encodeURIComponent(number)}`);
      setPenaltyPreview(res.data);
      setMsg({ type: '', text: '' });
    } catch (err) {
      setPenaltyPreview(null);
      flash('error', extractError(err));
    }
  };

  const handleRenewalSubmit = async (e) => {
    e.preventDefault();
    if (!penaltyPreview?.license) {
      flash('error', 'Please look up and verify an existing license first.');
      return;
    }
    const fd = new FormData();
    fd.append('application_type', 'RENEWAL');
    fd.append('category', String(penaltyPreview.license.category));
    fd.append('existing_license', String(penaltyPreview.license.id));
    if (renewalForm.medical_clearance) fd.append('medical_clearance', renewalForm.medical_clearance);
    if (renewalForm.old_license) fd.append('old_license', renewalForm.old_license);
    try {
      const res = await api.post('/applications/', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      flash('success', `Renewal application ${res.data.application_number} submitted!`);
      setPenaltyPreview(null);
      setRenewalForm({ existing_license_number: '', medical_clearance: null, old_license: null });
      setTab('overview');
      await loadAll();
    } catch (err) {
      flash('error', extractError(err));
    }
  };

  const openSlip = async (appId) => {
    try {
      const res = await api.get(`/applications/${appId}/slip/`);
      setActiveSlip(res.data);
    } catch (err) {
      flash('error', extractError(err));
    }
  };

  const triggerOCR = async (docId) => {
    try {
      await api.post(`/documents/${docId}/ocr/`);
      flash('success', 'Document OCR re-processed successfully.');
      await loadAll();
    } catch (err) {
      flash('error', extractError(err));
    }
  };

  const payViaChapa = async (appId) => {
    try {
      const res = await api.post('/payments/chapa/initialize/', { application: appId });
      const txRef = res.data.payment.tx_ref;
      const confirmNow = window.confirm(
        `Chapa Sandbox initialized (${res.data.payment.total_amount} ETB).\nRef: ${txRef}\n\nClick OK to simulate instant sandbox payment confirmation.`
      );
      if (confirmNow) {
        await api.post('/payments/chapa/verify/', { tx_ref: txRef });
        flash('success', `Chapa sandbox payment ${txRef} confirmed!`);
      } else {
        flash('success', `Chapa sandbox payment ${txRef} created (pending).`);
      }
      await loadAll();
    } catch (err) {
      flash('error', extractError(err));
    }
  };

  const uploadBankReceipt = async (appId, file) => {
    if (!file) return;
    const bankRef = window.prompt('Enter Bank Transaction Reference Number:', 'CBE-FT-2026-001') || 'CBE-REF';
    const fd = new FormData();
    fd.append('application', String(appId));
    fd.append('bank_name', 'Commercial Bank of Ethiopia');
    fd.append('bank_reference_number', bankRef);
    fd.append('receipt_file', file);
    try {
      const res = await api.post('/payments/upload-receipt/', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      flash('success', `Bank receipt ${res.data.payment.tx_ref} submitted for Accountant verification.`);
      await loadAll();
    } catch (err) {
      flash('error', extractError(err));
    }
  };

  const downloadLicensePdf = async (licId, licNumber) => {
    try {
      const res = await api.get(`/licenses/${licId}/pdf/`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement('a');
      a.href = url;
      a.setAttribute('download', `${licNumber}.pdf`);
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      flash('error', extractError(err));
    }
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <Layout
      title="Applicant Dashboard"
      subtitle="Submit new or renewal driving license applications, upload documents, track status, and download your QR slip or digital license."
    >
      {msg.text && (
        <div
          className={`mb-4 rounded-xl border px-4 py-3 text-sm font-medium no-print ${
            msg.type === 'error'
              ? 'border-red-200 bg-red-50 text-red-800'
              : 'border-emerald-200 bg-emerald-50 text-emerald-800'
          }`}
        >
          {msg.text}
        </div>
      )}

      {/* KPI Strip */}
      <div className="mb-6 grid gap-4 sm:grid-cols-4 no-print">
        <div className="card p-4">
          <div className="text-xs font-semibold uppercase text-slate-500">Applications</div>
          <div className="mt-1 text-2xl font-extrabold text-slate-900">{applications.length}</div>
        </div>
        <div className="card p-4">
          <div className="text-xs font-semibold uppercase text-slate-500">My Licenses</div>
          <div className="mt-1 text-2xl font-extrabold text-gov-700">{licenses.length}</div>
        </div>
        <div className="card p-4">
          <div className="text-xs font-semibold uppercase text-slate-500">Unread Alerts</div>
          <div className="mt-1 text-2xl font-extrabold text-amber-600">{unreadCount}</div>
        </div>
        <div className="card p-4">
          <div className="text-xs font-semibold uppercase text-slate-500">Accredited Schools</div>
          <div className="mt-1 text-2xl font-extrabold text-emerald-700">{schools.length}</div>
        </div>
      </div>

      {/* Tabs */}
      <div className="mb-6 flex flex-wrap gap-2 no-print">
        {[
          { id: 'overview', label: 'My Applications', icon: FileCheck2 },
          { id: 'new', label: 'New License Application', icon: FilePlus2 },
          { id: 'renewal', label: 'License Renewal', icon: RefreshCw },
          { id: 'licenses', label: 'Digital Driving Licenses', icon: CreditCard },
          { id: 'notifications', label: `Notifications (${unreadCount})`, icon: Bell },
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition ${
              tab === id
                ? 'bg-gov-700 text-white shadow-sm'
                : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </div>

      {/* OVERVIEW / MY APPLICATIONS */}
      {tab === 'overview' && (
        <div className="space-y-4">
          {applications.length === 0 ? (
            <div className="card p-10 text-center text-slate-500">
              No applications submitted yet. Start with a <strong>New License Application</strong> or{' '}
              <strong>License Renewal</strong>.
            </div>
          ) : (
            applications.map((app) => (
              <div key={app.id} className="card p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-base font-bold text-slate-900">
                        {app.application_number}
                      </span>
                      <StatusBadge status={app.status} label={app.status_display} />
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                        {app.application_type_display}
                      </span>
                    </div>
                    <div className="mt-1 text-sm text-slate-600">
                      Category: <strong>{app.category_detail?.code}</strong> — {app.category_detail?.name}
                      {app.driving_school_detail && (
                        <>
                          {' '}&bull; School: <strong>{app.driving_school_detail.name}</strong>
                        </>
                      )}
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button onClick={() => openSlip(app.id)} className="btn-secondary text-xs">
                      <Printer className="h-3.5 w-3.5" />
                      QR Applicant Slip
                    </button>
                    {['PAYMENT_PENDING', 'UNDER_REVIEW', 'SUBMITTED'].includes(app.status) && (
                      <>
                        <button onClick={() => payViaChapa(app.id)} className="btn-primary text-xs">
                          <CreditCard className="h-3.5 w-3.5" /> Pay via Chapa
                        </button>
                        <label className="btn-secondary text-xs cursor-pointer">
                          <Upload className="h-3.5 w-3.5" /> Upload Bank Receipt
                          <input
                            type="file"
                            accept="image/*,.pdf"
                            className="hidden"
                            onChange={(e) => uploadBankReceipt(app.id, e.target.files?.[0])}
                          />
                        </label>
                      </>
                    )}
                  </div>
                </div>

                {/* Documents + OCR summary */}
                {app.documents?.length > 0 && (
                  <div className="mt-4 border-t border-slate-100 pt-4">
                    <div className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                      Uploaded Documents &amp; OCR Extraction
                    </div>
                    <div className="grid gap-3 md:grid-cols-2">
                      {app.documents.map((doc) => (
                        <div key={doc.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold text-slate-800">{doc.document_type_display}</span>
                            <div className="flex items-center gap-2">
                              {doc.is_verified && (
                                <span className="rounded bg-emerald-100 px-1.5 py-0.5 font-semibold text-emerald-700">
                                  Verified
                                </span>
                              )}
                              <button
                                onClick={() => triggerOCR(doc.id)}
                                className="inline-flex items-center gap-1 text-gov-700 hover:underline font-medium"
                              >
                                <ScanText className="h-3.5 w-3.5" />
                                Re-OCR
                              </button>
                            </div>
                          </div>
                          <div className="mt-1 text-[11px] text-slate-500">
                            Engine: <code className="font-mono">{doc.ocr_engine || 'pending'}</code>
                            {doc.ocr_confidence != null && <> &bull; Confidence: {doc.ocr_confidence}%</>}
                          </div>
                          {doc.ocr_extracted_text && (
                            <pre className="mt-2 max-h-24 overflow-auto whitespace-pre-wrap rounded bg-white p-2 font-mono text-[11px] text-slate-700 border border-slate-200">
                              {doc.ocr_extracted_text}
                            </pre>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {app.training_assignment && (
                  <div className="mt-4 border-t border-slate-100 pt-4">
                    <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-bold uppercase tracking-wide text-slate-500">
                        Training Progress &amp; Schedules
                      </span>
                      <StatusBadge
                        status={app.training_assignment.status}
                        label={app.training_assignment.status_display}
                      />
                    </div>
                    <div className="text-xs text-slate-700 mb-2">
                      Instructor:{' '}
                      <strong>
                        {app.training_assignment.instructor_detail?.full_name || 'Pending assignment'}
                      </strong>{' '}
                      &bull; Theory:{' '}
                      <strong>{app.training_assignment.theory_hours_completed}h</strong> &bull; Practical:{' '}
                      <strong>{app.training_assignment.practical_hours_completed}h</strong>
                    </div>
                    {app.training_assignment.schedules?.length > 0 && (
                      <div className="grid gap-2 sm:grid-cols-2 mb-2">
                        {app.training_assignment.schedules.map((s) => (
                          <div key={s.id} className="rounded-lg border border-blue-100 bg-blue-50/50 p-2 text-xs">
                            <div className="font-semibold text-slate-800">{s.title}</div>
                            <div className="text-slate-600">
                              {s.session_type} &bull; {s.scheduled_date} {s.start_time}–{s.end_time} ({s.location})
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                    {app.training_assignment.attendance_records?.length > 0 && (
                      <div className="text-[11px] text-slate-600">
                        Recent attendance:{' '}
                        {app.training_assignment.attendance_records.slice(0, 3).map((r) => (
                          <span key={r.id} className="mr-2 inline-block rounded bg-slate-100 px-1.5 py-0.5">
                            {r.session_date}: {r.status}
                            {r.practical_skill_score != null ? ` (${r.practical_skill_score}%)` : ''}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {app.examinations?.length > 0 && (
                  <div className="mt-4 border-t border-slate-100 pt-4">
                    <div className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                      Official Examinations &amp; Scores
                    </div>
                    <div className="space-y-2">
                      {app.examinations.map((ex) => (
                        <div key={ex.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-slate-800">
                              Theory: {ex.theory_score ?? 'Pending'}% &bull; Practical:{' '}
                              {ex.practical_score ?? 'Pending'}%
                            </span>
                            <div className="flex items-center gap-2">
                              <StatusBadge status={ex.alcohol_test_result} label={`Alcohol: ${ex.alcohol_test_result}`} />
                              <StatusBadge status={ex.overall_result} label={ex.overall_result_display} />
                            </div>
                          </div>
                          {(ex.theory_exam_date || ex.practical_exam_date) && (
                            <div className="mt-1 text-[11px] text-slate-500">
                              Theory Venue: {ex.theory_venue} &bull; Practical Venue: {ex.practical_venue}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {app.rejection_reason && (
                  <div className="mt-3 rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
                    <strong>Rejection Reason:</strong> {app.rejection_reason}
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {/* NEW LICENSE APPLICATION */}
      {tab === 'new' && (
        <div className="card p-6 max-w-3xl">
          <h2 className="text-lg font-bold text-slate-900">Submit New Driving License Application</h2>
          <p className="mt-1 text-sm text-slate-600">
            Uploaded ID, Educational Certificate, and Medical Clearance are automatically preprocessed with OpenCV and scanned via OCR.
          </p>
          <form onSubmit={handleNewSubmit} className="mt-5 grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">License Category *</label>
              <select
                required
                value={newForm.category}
                onChange={(e) => setNewForm({ ...newForm, category: e.target.value })}
                className="input-field"
              >
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.code} — {c.name} ({c.base_fee} ETB, Min Age {c.min_age})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Preferred Driving School *</label>
              <select
                required
                value={newForm.driving_school}
                onChange={(e) => setNewForm({ ...newForm, driving_school: e.target.value })}
                className="input-field"
              >
                {schools.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.accreditation_code})
                  </option>
                ))}
              </select>
            </div>

            {[
              { key: 'id_card', label: 'National / Kebele ID Card' },
              { key: 'education_cert', label: 'Educational Certificate' },
              { key: 'medical_clearance', label: 'Medical Clearance Certificate' },
              { key: 'photo', label: 'Passport-Size Photo' },
            ].map((f) => (
              <div key={f.key} className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3">
                <label className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                  <Upload className="h-3.5 w-3.5 text-gov-700" />
                  {f.label}
                </label>
                <input
                  type="file"
                  accept="image/*,.pdf"
                  onChange={(e) => setNewForm({ ...newForm, [f.key]: e.target.files?.[0] || null })}
                  className="text-xs w-full"
                />
              </div>
            ))}

            <div className="sm:col-span-2 pt-2">
              <button type="submit" className="btn-primary">
                Submit New License Application
              </button>
            </div>
          </form>
        </div>
      )}

      {/* LICENSE RENEWAL */}
      {tab === 'renewal' && (
        <div className="card p-6 max-w-3xl">
          <h2 className="text-lg font-bold text-slate-900">Driving License Renewal Application</h2>
          <p className="mt-1 text-sm text-slate-600">
            Select your existing license or enter its number to automatically calculate renewal &amp; late penalty fees.
          </p>

          {licenses.length > 0 && (
            <div className="mt-4 flex flex-wrap gap-2">
              {licenses.map((l) => (
                <button
                  key={l.id}
                  type="button"
                  onClick={() => {
                    setRenewalForm({ ...renewalForm, existing_license_number: l.license_number });
                    previewRenewalPenalty(l.license_number);
                  }}
                  className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-semibold hover:bg-gov-50 hover:border-gov-600"
                >
                  Use {l.license_number} ({l.effective_status})
                </button>
              ))}
            </div>
          )}

          <form onSubmit={handleRenewalSubmit} className="mt-5 space-y-4">
            <div className="flex gap-2">
              <input
                type="text"
                value={renewalForm.existing_license_number}
                onChange={(e) => setRenewalForm({ ...renewalForm, existing_license_number: e.target.value })}
                placeholder="Enter license number (e.g. DT-DL-2021-00042)"
                className="input-field flex-1"
              />
              <button type="button" onClick={() => previewRenewalPenalty()} className="btn-secondary">
                Check Fee &amp; Penalty
              </button>
            </div>

            {penaltyPreview && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-slate-900">
                    {penaltyPreview.license.license_number} ({penaltyPreview.license.category_detail?.code})
                  </span>
                  <StatusBadge status={penaltyPreview.license.effective_status} />
                </div>
                <div className="mt-2 grid gap-1 text-xs text-slate-700">
                  <div>Base Renewal Fee: <strong>{penaltyPreview.renewal_fee} ETB</strong></div>
                  <div>Days Overdue: <strong>{penaltyPreview.days_overdue} days</strong></div>
                  <div>Late Penalty Fee: <strong className="text-red-700">{penaltyPreview.late_penalty_fee} ETB</strong></div>
                  <div className="text-slate-600 italic">{penaltyPreview.breakdown}</div>
                  <div className="pt-1 text-sm font-extrabold text-slate-900">
                    Estimated Total Due: {penaltyPreview.estimated_total} ETB
                  </div>
                </div>
              </div>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3">
                <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                  Updated Medical Clearance Certificate
                </label>
                <input
                  type="file"
                  accept="image/*,.pdf"
                  onChange={(e) => setRenewalForm({ ...renewalForm, medical_clearance: e.target.files?.[0] || null })}
                  className="text-xs w-full"
                />
              </div>
              <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3">
                <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                  Existing License Copy (Optional)
                </label>
                <input
                  type="file"
                  accept="image/*,.pdf"
                  onChange={(e) => setRenewalForm({ ...renewalForm, old_license: e.target.files?.[0] || null })}
                  className="text-xs w-full"
                />
              </div>
            </div>

            <button type="submit" className="btn-primary">
              Submit Renewal Application
            </button>
          </form>
        </div>
      )}

      {/* DIGITAL LICENSES */}
      {tab === 'licenses' && (
        <div className="grid gap-5 md:grid-cols-2">
          {licenses.length === 0 ? (
            <div className="card p-8 text-center text-slate-500 md:col-span-2">
              No digital driving licenses issued to your account yet.
            </div>
          ) : (
            licenses.map((lic) => (
              <div key={lic.id} className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-md">
                <div className="bg-gradient-to-r from-gov-900 to-gov-700 px-5 py-3 text-white flex items-center justify-between">
                  <div>
                    <div className="text-[10px] font-bold uppercase tracking-widest text-amber-300">
                      Debre Tabor City Transport Office
                    </div>
                    <div className="text-sm font-extrabold">DIGITAL DRIVING LICENSE</div>
                  </div>
                  <StatusBadge status={lic.effective_status} />
                </div>
                <div className="p-5 flex gap-4 items-center">
                  <div className="rounded-xl border border-slate-200 p-2 bg-white shrink-0">
                    <QRCodeCanvas
                      value={`DTDLMS|${lic.license_number}|${lic.verification_token}`}
                      size={96}
                      level="H"
                    />
                  </div>
                  <div className="space-y-1 text-xs flex-1">
                    <div className="font-mono text-sm font-extrabold text-slate-900">{lic.license_number}</div>
                    <div className="text-sm font-bold text-slate-800">{lic.holder_detail?.full_name}</div>
                    <div>Category: <strong className="text-gov-700">{lic.category_detail?.code}</strong> ({lic.category_detail?.name})</div>
                    <div>Issued: <strong>{lic.issue_date}</strong> &bull; Expires: <strong>{lic.expiry_date}</strong></div>
                  </div>
                </div>
                <div className="border-t border-slate-100 bg-slate-50 px-5 py-2.5 flex justify-end gap-2 no-print">
                  <button onClick={() => downloadLicensePdf(lic.id, lic.license_number)} className="btn-primary text-xs">
                    Download PDF
                  </button>
                  <button onClick={() => window.print()} className="btn-secondary text-xs">
                    <Printer className="h-3.5 w-3.5" /> Print License Card
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* NOTIFICATIONS */}
      {tab === 'notifications' && (
        <div className="space-y-3">
          {notifications.length === 0 ? (
            <div className="card p-8 text-center text-slate-500">No notifications yet.</div>
          ) : (
            notifications.map((n) => (
              <div key={n.id} className="card p-4 flex items-start justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold text-slate-900">{n.subject}</span>
                    <span className="rounded bg-blue-50 px-2 py-0.5 text-[10px] font-semibold text-blue-700">
                      {n.channel}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">{n.message}</p>
                  <div className="mt-1 text-[11px] text-slate-400">
                    {n.email_sent ? 'Email Sent' : 'Email Pending'} &bull;{' '}
                    {n.sms_simulated ? `SMS Logged (${n.sms_phone || 'N/A'})` : 'No SMS'} &bull;{' '}
                    {new Date(n.created_at).toLocaleString()}
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      <SlipModal slip={activeSlip} onClose={() => setActiveSlip(null)} />
    </Layout>
  );
}
