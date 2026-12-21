import React, { useEffect, useState } from 'react';
import { Award, CheckCircle2, Download, UserCheck } from 'lucide-react';
import api, { extractError } from '../api';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';

export default function SchoolManagerDashboard() {
  const [assignments, setAssignments] = useState([]);
  const [instructors, setInstructors] = useState([]);
  const [report, setReport] = useState(null);
  const [selectedInstructor, setSelectedInstructor] = useState({});
  const [msg, setMsg] = useState({ type: '', text: '' });

  const loadAll = async () => {
    try {
      const [aRes, iRes, rRes] = await Promise.all([
        api.get('/training/assignments/'),
        api.get('/training/instructors/'),
        api.get('/training/school-report/'),
      ]);
      const list = aRes.data.results || aRes.data;
      setAssignments(list);
      setInstructors(iRes.data);
      setReport(rRes.data);
      const map = {};
      list.forEach((item) => {
        if (item.instructor) map[item.id] = String(item.instructor);
        else if (iRes.data.length) map[item.id] = String(iRes.data[0].id);
      });
      setSelectedInstructor(map);
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const assignInstructor = async (assignmentId) => {
    const instructorId = selectedInstructor[assignmentId];
    if (!instructorId) return;
    try {
      await api.post(`/training/assignments/${assignmentId}/assign-instructor/`, {
        instructor: instructorId,
      });
      setMsg({ type: 'success', text: 'Instructor assigned and notified.' });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const approveCompletion = async (assignmentId) => {
    try {
      await api.post(`/training/assignments/${assignmentId}/approve-completion/`, {
        notes: 'Training hours and practical progress verified by Driving School Manager.',
      });
      setMsg({
        type: 'success',
        text: 'Official training completion approved and forwarded to License Officer.',
      });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const downloadCsv = async () => {
    try {
      const res = await api.get('/training/school-report/?export=csv', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', 'driving_school_report.csv');
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  return (
    <Layout
      title="Driving School Manager Portal"
      subtitle="Assign enrolled trainees to certified instructors, review progress, approve training completion, and export school reports."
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

      {/* Summary KPIs */}
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="grid flex-1 gap-4 sm:grid-cols-4">
          <div className="card p-4">
            <div className="text-xs font-semibold uppercase text-slate-500">Total Trainees</div>
            <div className="mt-1 text-2xl font-extrabold text-slate-900">{report?.total_trainees ?? 0}</div>
          </div>
          <div className="card p-4">
            <div className="text-xs font-semibold uppercase text-slate-500">Awaiting Instructor</div>
            <div className="mt-1 text-2xl font-extrabold text-amber-600">{report?.pending_instructor ?? 0}</div>
          </div>
          <div className="card p-4">
            <div className="text-xs font-semibold uppercase text-slate-500">Forwarded for Sign-off</div>
            <div className="mt-1 text-2xl font-extrabold text-gov-700">{report?.forwarded_to_office ?? 0}</div>
          </div>
          <div className="card p-4">
            <div className="text-xs font-semibold uppercase text-slate-500">Approved Completed</div>
            <div className="mt-1 text-2xl font-extrabold text-emerald-700">{report?.approved_completed ?? 0}</div>
          </div>
        </div>
        <button onClick={downloadCsv} className="btn-secondary">
          <Download className="h-4 w-4" />
          Export CSV Report
        </button>
      </div>

      {/* Trainee Assignment Cards */}
      <div className="space-y-4">
        {assignments.length === 0 ? (
          <div className="card p-10 text-center text-slate-500">
            No verified trainees have been forwarded to your driving school yet.
          </div>
        ) : (
          assignments.map((item) => {
            const theoryPct = Math.min(
              100,
              Math.round((Number(item.theory_hours_completed || 0) / (item.required_theory_hours || 24)) * 100)
            );
            const pracPct = Math.min(
              100,
              Math.round((Number(item.practical_hours_completed || 0) / (item.required_practical_hours || 36)) * 100)
            );

            return (
              <div key={item.id} className="card p-5">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-bold text-slate-900">{item.application_number}</span>
                      <StatusBadge status={item.status} label={item.status_display} />
                    </div>
                    <div className="mt-1 text-sm text-slate-700">
                      Trainee: <strong>{item.applicant_name}</strong> ({item.applicant_phone}) &bull; Category:{' '}
                      <strong>{item.category_code}</strong>
                    </div>
                    <div className="mt-0.5 text-xs text-slate-500">
                      Assigned Instructor:{' '}
                      <strong>{item.instructor_detail?.full_name || 'Not assigned yet'}</strong>
                      {item.avg_practical_skill != null && (
                        <> &bull; Avg Practical Skill: <strong>{item.avg_practical_skill}%</strong></>
                      )}
                    </div>
                  </div>

                  {/* Actions */}
                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={selectedInstructor[item.id] || ''}
                      onChange={(e) =>
                        setSelectedInstructor({ ...selectedInstructor, [item.id]: e.target.value })
                      }
                      className="input-field w-48 py-1.5 text-xs"
                    >
                      {instructors.map((ins) => (
                        <option key={ins.id} value={ins.id}>
                          {ins.full_name}
                        </option>
                      ))}
                    </select>
                    <button onClick={() => assignInstructor(item.id)} className="btn-primary text-xs py-1.5">
                      <UserCheck className="h-3.5 w-3.5" /> Assign
                    </button>
                    {item.status !== 'APPROVED_COMPLETED' && (
                      <button onClick={() => approveCompletion(item.id)} className="btn-success text-xs py-1.5">
                        <Award className="h-3.5 w-3.5" /> Approve Completion
                      </button>
                    )}
                    {item.status === 'APPROVED_COMPLETED' && (
                      <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Forwarded to Office
                      </span>
                    )}
                  </div>
                </div>

                {/* Progress Bars */}
                <div className="mt-4 grid gap-4 sm:grid-cols-2">
                  <div>
                    <div className="mb-1 flex justify-between text-xs font-medium text-slate-600">
                      <span>Theory Hours</span>
                      <span>
                        {item.theory_hours_completed} / {item.required_theory_hours || 24} hrs ({theoryPct}%)
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-200 overflow-hidden">
                      <div className="h-full bg-gov-700" style={{ width: `${theoryPct}%` }} />
                    </div>
                  </div>
                  <div>
                    <div className="mb-1 flex justify-between text-xs font-medium text-slate-600">
                      <span>Practical Hours</span>
                      <span>
                        {item.practical_hours_completed} / {item.required_practical_hours || 36} hrs ({pracPct}%)
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-200 overflow-hidden">
                      <div className="h-full bg-emerald-600" style={{ width: `${pracPct}%` }} />
                    </div>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>
    </Layout>
  );
}
