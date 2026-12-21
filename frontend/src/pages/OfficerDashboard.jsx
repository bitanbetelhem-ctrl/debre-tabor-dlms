import React, { useEffect, useState } from 'react';
import {
  Award,
  Ban,
  BarChart3,
  Calendar,
  CheckCircle2,
  Download,
  FileSearch,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import api, { extractError } from '../api';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';

export default function OfficerDashboard() {
  const [tab, setTab] = useState('review');
  const [applications, setApplications] = useState([]);
  const [licenses, setLicenses] = useState([]);
  const [examiners, setExaminers] = useState([]);
  const [report, setReport] = useState(null);
  const [rejectReasons, setRejectReasons] = useState({});
  const [examForm, setExamForm] = useState({
    examiner: '',
    theory_venue: 'Debre Tabor Transport Office Exam Hall',
    practical_venue: 'Debre Tabor Practical Testing Ground',
    theory_exam_date: '',
    practical_exam_date: '',
  });
  const [msg, setMsg] = useState({ type: '', text: '' });

  const loadAll = async () => {
    try {
      const [aRes, lRes, eRes, rRes] = await Promise.all([
        api.get('/applications/'),
        api.get('/licenses/'),
        api.get('/exams/examiners/'),
        api.get('/reports/summary/'),
      ]);
      setApplications(aRes.data.results || aRes.data);
      setLicenses(lRes.data.results || lRes.data);
      setExaminers(eRes.data);
      setReport(rRes.data);
      if (eRes.data.length && !examForm.examiner) {
        setExamForm((f) => ({ ...f, examiner: String(eRes.data[0].id) }));
      }
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const reviewApp = async (appId, decision) => {
    try {
      await api.post(`/applications/${appId}/officer-review/`, {
        decision,
        rejection_reason: rejectReasons[appId] || '',
        notes: `Reviewed side-by-side with OCR text by License Officer.`,
      });
      setMsg({ type: 'success', text: `Application ${decision === 'APPROVE' ? 'approved for payment' : 'rejected'}.` });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const scheduleExam = async (appId) => {
    try {
      await api.post('/exams/schedule/', {
        application: appId,
        examiner: examForm.examiner || null,
        theory_venue: examForm.theory_venue,
        practical_venue: examForm.practical_venue,
        theory_exam_date: examForm.theory_exam_date || null,
        practical_exam_date: examForm.practical_exam_date || null,
      });
      setMsg({ type: 'success', text: 'Exam scheduled and candidate notified.' });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const issueLicense = async (appId) => {
    try {
      const res = await api.post(`/applications/${appId}/issue-license/`);
      setMsg({
        type: 'success',
        text: `Driving License ${res.data.license_number} issued with verifiable QR code!`,
      });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const updateLicenseStatus = async (licId, status) => {
    const reason = window.prompt(`Reason for changing status to ${status}:`, '') ?? '';
    try {
      await api.post(`/licenses/${licId}/set-status/`, { status, reason });
      setMsg({ type: 'success', text: `License status updated to ${status}.` });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const downloadBlob = async (url, filename) => {
    try {
      const res = await api.get(url, { responseType: 'blob' });
      const blobUrl = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement('a');
      a.href = blobUrl;
      a.setAttribute('download', filename);
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  return (
    <Layout
      title="License Officer Portal"
      subtitle="Side-by-side OCR review, exam scheduling, final QR-coded license issuance/renewal, status control, and PDF/CSV reports."
    >
      {msg.text && (
        <div
          className={`mb-4 rounded-xl border px-4 py-3 text-sm font-medium ${
            msg.type === 'error'
              ? 'border-red-200 bg-red-50 text-red-800'
              : 'border-emerald-200 bg-emerald-50 text-emerald-800'
          }`}
        >
          {msg.text}
        </div>
      )}

      <div className="mb-6 flex flex-wrap gap-2">
        {[
          { id: 'review', label: 'OCR Review & Exams', icon: FileSearch },
          { id: 'licenses', label: `Issued Licenses (${licenses.length})`, icon: ShieldCheck },
          { id: 'reports', label: 'Statistical Reports', icon: BarChart3 },
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold ${
              tab === id ? 'bg-gov-700 text-white' : 'border border-slate-200 bg-white text-slate-700'
            }`}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </div>

      {/* TAB 1: REVIEW & EXAM SCHEDULING & ISSUANCE */}
      {tab === 'review' && (
        <div className="space-y-4">
          <div className="card p-4 grid gap-3 sm:grid-cols-3 bg-slate-50">
            <div>
              <label className="mb-1 block text-[11px] font-bold uppercase text-slate-500">Default Examiner</label>
              <select
                value={examForm.examiner}
                onChange={(e) => setExamForm({ ...examForm, examiner: e.target.value })}
                className="input-field text-xs py-1.5"
              >
                {examiners.map((ex) => (
                  <option key={ex.id} value={ex.id}>{ex.full_name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-[11px] font-bold uppercase text-slate-500">Theory Venue</label>
              <input
                value={examForm.theory_venue}
                onChange={(e) => setExamForm({ ...examForm, theory_venue: e.target.value })}
                className="input-field text-xs py-1.5"
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] font-bold uppercase text-slate-500">Practical Venue</label>
              <input
                value={examForm.practical_venue}
                onChange={(e) => setExamForm({ ...examForm, practical_venue: e.target.value })}
                className="input-field text-xs py-1.5"
              />
            </div>
          </div>

          {applications.map((app) => (
            <div key={app.id} className="card p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-base font-bold text-slate-900">{app.application_number}</span>
                    <StatusBadge status={app.status} label={app.status_display} />
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium">{app.application_type_display}</span>
                  </div>
                  <div className="mt-1 text-sm text-slate-700">
                    Applicant: <strong>{app.applicant_detail?.full_name}</strong> ({app.applicant_detail?.phone}) &bull; Category:{' '}
                    <strong>{app.category_detail?.code}</strong>
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  {['SUBMITTED', 'DOC_VERIFIED', 'TRAINING_COMPLETED', 'UNDER_REVIEW'].includes(app.status) && (
                    <>
                      <button onClick={() => reviewApp(app.id, 'APPROVE')} className="btn-success text-xs py-1.5">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Approve for Payment
                      </button>
                      <button onClick={() => reviewApp(app.id, 'REJECT')} className="btn-danger text-xs py-1.5">
                        <XCircle className="h-3.5 w-3.5" /> Reject
                      </button>
                    </>
                  )}
                  {app.status === 'PAYMENT_VERIFIED' && app.application_type === 'NEW' && (
                    <button onClick={() => scheduleExam(app.id)} className="btn-primary text-xs py-1.5">
                      <Calendar className="h-3.5 w-3.5" /> Schedule Exam
                    </button>
                  )}
                  {((app.status === 'EXAM_PASSED') ||
                    (app.status === 'PAYMENT_VERIFIED' && app.application_type === 'RENEWAL')) && (
                    <button onClick={() => issueLicense(app.id)} className="btn-success text-xs py-1.5">
                      <Award className="h-3.5 w-3.5" /> Issue QR License
                    </button>
                  )}
                </div>
              </div>

              {['SUBMITTED', 'DOC_VERIFIED', 'TRAINING_COMPLETED', 'UNDER_REVIEW'].includes(app.status) && (
                <input
                  value={rejectReasons[app.id] || ''}
                  onChange={(e) => setRejectReasons({ ...rejectReasons, [app.id]: e.target.value })}
                  placeholder="Rejection reason (required only when rejecting)..."
                  className="input-field text-xs"
                />
              )}

              {/* Side-by-side Document & OCR view */}
              {app.documents?.length > 0 && (
                <div className="grid gap-3 md:grid-cols-2">
                  {app.documents.map((doc) => (
                    <div key={doc.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-slate-800">{doc.document_type_display}</span>
                        <a href={doc.file} target="_blank" rel="noreferrer" className="text-gov-700 hover:underline font-medium">
                          Open File
                        </a>
                      </div>
                      <pre className="mt-2 max-h-24 overflow-auto whitespace-pre-wrap rounded bg-white p-2 font-mono text-[11px] border border-slate-200">
                        {doc.ocr_extracted_text || 'No OCR text extracted.'}
                      </pre>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* TAB 2: ISSUED LICENSES REGISTRY */}
      {tab === 'licenses' && (
        <div className="grid gap-4 md:grid-cols-2">
          {licenses.map((lic) => (
            <div key={lic.id} className="card p-5 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-mono text-base font-extrabold text-slate-900">{lic.license_number}</div>
                  <div className="text-sm font-semibold text-slate-700">{lic.holder_detail?.full_name}</div>
                  <div className="text-xs text-slate-500">
                    Category: <strong>{lic.category_detail?.code}</strong> &bull; Valid: {lic.issue_date} → {lic.expiry_date}
                  </div>
                </div>
                <StatusBadge status={lic.effective_status} />
              </div>
              {lic.status_reason && <div className="text-xs text-slate-500 italic">Note: {lic.status_reason}</div>}
              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  onClick={() => downloadBlob(`/licenses/${lic.id}/pdf/`, `${lic.license_number}.pdf`)}
                  className="btn-primary text-xs py-1.5"
                >
                  <Download className="h-3.5 w-3.5" /> PDF Card
                </button>
                {lic.status === 'ACTIVE' ? (
                  <>
                    <button onClick={() => updateLicenseStatus(lic.id, 'SUSPENDED')} className="btn-secondary text-xs py-1.5">
                      <Ban className="h-3.5 w-3.5 text-orange-600" /> Suspend
                    </button>
                    <button onClick={() => updateLicenseStatus(lic.id, 'REVOKED')} className="btn-danger text-xs py-1.5">
                      Revoke
                    </button>
                  </>
                ) : (
                  <button onClick={() => updateLicenseStatus(lic.id, 'ACTIVE')} className="btn-success text-xs py-1.5">
                    Reactivate
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* TAB 3: REPORTS */}
      {tab === 'reports' && report && (
        <div className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-4">
            <div className="card p-4">
              <div className="text-xs font-semibold uppercase text-slate-500">Total Applications</div>
              <div className="mt-1 text-2xl font-extrabold text-slate-900">{report.total_applications}</div>
            </div>
            <div className="card p-4">
              <div className="text-xs font-semibold uppercase text-slate-500">Licenses Issued</div>
              <div className="mt-1 text-2xl font-extrabold text-gov-700">{report.total_licenses}</div>
            </div>
            <div className="card p-4">
              <div className="text-xs font-semibold uppercase text-slate-500">Verified Revenue</div>
              <div className="mt-1 text-2xl font-extrabold text-emerald-700">{report.verified_revenue_etb} ETB</div>
            </div>
            <div className="card p-4">
              <div className="text-xs font-semibold uppercase text-slate-500">Alcohol Blocks</div>
              <div className="mt-1 text-2xl font-extrabold text-red-600">{report.alcohol_blocks}</div>
            </div>
          </div>
          <div className="flex flex-wrap gap-3">
            <button onClick={() => downloadBlob('/reports/summary/?export=csv', 'transport_office_report.csv')} className="btn-secondary">
              <Download className="h-4 w-4" /> Export CSV Report
            </button>
            <button onClick={() => downloadBlob('/reports/summary/?export=pdf', 'transport_office_report.pdf')} className="btn-primary">
              <Download className="h-4 w-4" /> Export PDF Report
            </button>
          </div>
        </div>
      )}
    </Layout>
  );
}
