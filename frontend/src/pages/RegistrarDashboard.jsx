import React, { useEffect, useState } from 'react';
import { CheckCircle2, ClipboardList, Printer, UserPlus, Upload } from 'lucide-react';
import api, { extractError } from '../api';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';
import SlipModal from '../components/SlipModal';

export default function RegistrarDashboard() {
  const [tab, setTab] = useState('queue');
  const [applications, setApplications] = useState([]);
  const [categories, setCategories] = useState([]);
  const [schools, setSchools] = useState([]);
  const [activeSlip, setActiveSlip] = useState(null);
  const [createdCreds, setCreatedCreds] = useState(null);
  const [msg, setMsg] = useState({ type: '', text: '' });

  const [walkIn, setWalkIn] = useState({
    first_name: '',
    last_name: '',
    phone: '+2519',
    email: '',
    national_id: '',
    date_of_birth: '1997-01-01',
    gender: 'MALE',
    education_level: 'GRADE_10',
    kebele: '02',
    address: 'Debre Tabor, Amhara',
    application_type: 'NEW',
    category: '',
    driving_school: '',
    id_card: null,
    education_cert: null,
    medical_clearance: null,
    photo: null,
  });

  const loadData = async () => {
    try {
      const [appsRes, catRes, schRes] = await Promise.all([
        api.get('/applications/'),
        api.get('/categories/'),
        api.get('/driving-schools/'),
      ]);
      setApplications(appsRes.data.results || appsRes.data);
      const cats = catRes.data.results || catRes.data;
      const schs = schRes.data.results || schRes.data;
      setCategories(cats);
      setSchools(schs);
      if (cats.length && !walkIn.category) setWalkIn((w) => ({ ...w, category: String(cats[0].id) }));
      if (schs.length && !walkIn.driving_school) setWalkIn((w) => ({ ...w, driving_school: String(schs[0].id) }));
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleWalkInSubmit = async (e) => {
    e.preventDefault();
    setCreatedCreds(null);
    const fd = new FormData();
    Object.entries(walkIn).forEach(([k, v]) => {
      if (v !== null && v !== '') fd.append(k, v);
    });
    try {
      const res = await api.post('/registrar/walk-in/', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setCreatedCreds(res.data.credentials);
      setMsg({
        type: 'success',
        text: `Walk-in applicant registered! Application #: ${res.data.application.application_number}`,
      });
      await loadData();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const verifyAndForward = async (appId) => {
    try {
      const res = await api.post(`/applications/${appId}/registrar-verify/`, {
        verify_all_documents: true,
        notes: 'Initial document completeness verified at Registrar front desk.',
      });
      setMsg({
        type: 'success',
        text: `Verified ${res.data.application_number} -> ${res.data.status_display}.`,
      });
      await loadData();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const openSlip = async (appId) => {
    const res = await api.get(`/applications/${appId}/slip/`);
    setActiveSlip(res.data);
  };

  const pendingCount = applications.filter((a) => a.status === 'SUBMITTED').length;

  return (
    <Layout
      title="Registrar Front-Desk Portal"
      subtitle="Register walk-in applicants, upload documents on their behalf, verify completeness, and forward trainees to Driving School."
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

      {createdCreds && (
        <div className="mb-4 rounded-xl border border-blue-200 bg-blue-50 p-4 text-sm text-blue-900">
          <div className="font-bold">Walk-In Applicant Portal Credentials Generated</div>
          <div className="mt-1 font-mono text-xs">
            Username: <strong>{createdCreds.username}</strong> | Email: <strong>{createdCreds.email}</strong> | Temp Password:{' '}
            <strong>{createdCreds.temporary_password}</strong>
          </div>
        </div>
      )}

      <div className="mb-6 flex flex-wrap gap-2">
        <button
          onClick={() => setTab('queue')}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold ${
            tab === 'queue' ? 'bg-gov-700 text-white' : 'border border-slate-200 bg-white text-slate-700'
          }`}
        >
          <ClipboardList className="h-4 w-4" />
          Verification Queue ({pendingCount} Pending)
        </button>
        <button
          onClick={() => setTab('walkin')}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold ${
            tab === 'walkin' ? 'bg-gov-700 text-white' : 'border border-slate-200 bg-white text-slate-700'
          }`}
        >
          <UserPlus className="h-4 w-4" />
          Register Walk-In Applicant
        </button>
      </div>

      {tab === 'queue' && (
        <div className="space-y-4">
          {applications.map((app) => (
            <div key={app.id} className="card p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-bold text-slate-900">{app.application_number}</span>
                    <StatusBadge status={app.status} label={app.status_display} />
                    {app.is_walk_in && (
                      <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800">
                        WALK-IN
                      </span>
                    )}
                  </div>
                  <div className="mt-1 text-sm text-slate-700">
                    Applicant: <strong>{app.applicant_detail?.full_name}</strong> ({app.applicant_detail?.phone}) &bull; Category:{' '}
                    <strong>{app.category_detail?.code}</strong> &bull; Docs: <strong>{app.documents?.length || 0}</strong>
                  </div>
                </div>
                <div className="flex gap-2">
                  <button onClick={() => openSlip(app.id)} className="btn-secondary text-xs">
                    <Printer className="h-3.5 w-3.5" /> Slip
                  </button>
                  {app.status === 'SUBMITTED' && (
                    <button onClick={() => verifyAndForward(app.id)} className="btn-success text-xs">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Verify &amp; Forward
                    </button>
                  )}
                </div>
              </div>

              {app.documents?.length > 0 && (
                <div className="mt-3 grid gap-2 sm:grid-cols-3">
                  {app.documents.map((d) => (
                    <div key={d.id} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs">
                      <div className="font-bold text-slate-800">{d.document_type_display}</div>
                      <div className="text-[11px] text-slate-500 font-mono">{d.ocr_engine || 'pending'}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {tab === 'walkin' && (
        <div className="card p-6 max-w-4xl">
          <h2 className="text-lg font-bold text-slate-900">Walk-In Applicant Registration</h2>
          <p className="mt-1 text-sm text-slate-600">
            Create an applicant account, submit their application, and upload documents with automatic OCR extraction.
          </p>
          <form onSubmit={handleWalkInSubmit} className="mt-5 grid gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">First Name *</label>
              <input required value={walkIn.first_name} onChange={(e) => setWalkIn({ ...walkIn, first_name: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Last Name *</label>
              <input required value={walkIn.last_name} onChange={(e) => setWalkIn({ ...walkIn, last_name: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Phone *</label>
              <input required value={walkIn.phone} onChange={(e) => setWalkIn({ ...walkIn, phone: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">National / Kebele ID</label>
              <input value={walkIn.national_id} onChange={(e) => setWalkIn({ ...walkIn, national_id: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Date of Birth</label>
              <input type="date" value={walkIn.date_of_birth} onChange={(e) => setWalkIn({ ...walkIn, date_of_birth: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Education Level</label>
              <select value={walkIn.education_level} onChange={(e) => setWalkIn({ ...walkIn, education_level: e.target.value })} className="input-field">
                <option value="GRADE_4">Grade 4</option>
                <option value="GRADE_8">Grade 8</option>
                <option value="GRADE_10">Grade 10</option>
                <option value="GRADE_12">Grade 12</option>
                <option value="DIPLOMA">Diploma / TVET</option>
                <option value="DEGREE">Bachelor's Degree</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">License Category *</label>
              <select required value={walkIn.category} onChange={(e) => setWalkIn({ ...walkIn, category: e.target.value })} className="input-field">
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>{c.code} — {c.name}</option>
                ))}
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700">Driving School *</label>
              <select required value={walkIn.driving_school} onChange={(e) => setWalkIn({ ...walkIn, driving_school: e.target.value })} className="input-field">
                {schools.map((s) => (
                  <option key={s.id} value={s.id}>{s.name} ({s.accreditation_code})</option>
                ))}
              </select>
            </div>

            {[
              { key: 'id_card', label: 'ID Card Scan' },
              { key: 'education_cert', label: 'Education Certificate' },
              { key: 'medical_clearance', label: 'Medical Clearance' },
            ].map((f) => (
              <div key={f.key} className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3">
                <label className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                  <Upload className="h-3.5 w-3.5 text-gov-700" />
                  {f.label}
                </label>
                <input
                  type="file"
                  accept="image/*,.pdf"
                  onChange={(e) => setWalkIn({ ...walkIn, [f.key]: e.target.files?.[0] || null })}
                  className="text-xs w-full"
                />
              </div>
            ))}

            <div className="sm:col-span-3 pt-2">
              <button type="submit" className="btn-primary">
                Register Walk-In &amp; Run OCR
              </button>
            </div>
          </form>
        </div>
      )}

      <SlipModal slip={activeSlip} onClose={() => setActiveSlip(null)} />
    </Layout>
  );
}
