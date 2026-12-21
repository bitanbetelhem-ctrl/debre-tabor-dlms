import React, { useEffect, useState } from 'react';
import { CalendarPlus, ClipboardCheck, Send } from 'lucide-react';
import api, { extractError } from '../api';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';

export default function InstructorDashboard() {
  const [assignments, setAssignments] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [msg, setMsg] = useState({ type: '', text: '' });

  const [schedForm, setSchedForm] = useState({
    session_type: 'PRACTICAL',
    title: 'City Road & Hill Start Practice',
    scheduled_date: new Date().toISOString().slice(0, 10),
    start_time: '09:00',
    end_time: '11:00',
    location: 'Debre Tabor Training Track',
    notes: '',
  });

  const [attForm, setAttForm] = useState({
    session_type: 'PRACTICAL',
    session_date: new Date().toISOString().slice(0, 10),
    status: 'PRESENT',
    hours_logged: '2.0',
    practical_skill_score: '82',
    remarks: '',
  });

  const loadTrainees = async () => {
    try {
      const res = await api.get('/training/assignments/');
      const list = res.data.results || res.data;
      setAssignments(list);
      if (list.length && !selectedId) setSelectedId(String(list[0].id));
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  useEffect(() => {
    loadTrainees();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const current = assignments.find((a) => String(a.id) === String(selectedId));

  const createSchedule = async (e) => {
    e.preventDefault();
    if (!current) return;
    try {
      await api.post('/training/schedules/', { ...schedForm, assignment: current.id });
      setMsg({ type: 'success', text: `Schedule added for ${current.applicant_name}.` });
      await loadTrainees();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const logAttendance = async (e) => {
    e.preventDefault();
    if (!current) return;
    try {
      await api.post('/training/attendance/', {
        ...attForm,
        assignment: current.id,
        practical_skill_score:
          attForm.session_type === 'PRACTICAL' && attForm.practical_skill_score !== ''
            ? attForm.practical_skill_score
            : null,
      });
      setMsg({ type: 'success', text: `Attendance & progress logged for ${current.applicant_name}.` });
      await loadTrainees();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const forwardToOffice = async () => {
    if (!current) return;
    try {
      await api.post(`/training/assignments/${current.id}/forward-to-office/`, {
        notes: 'Trainee completed required theoretical and practical training.',
      });
      setMsg({ type: 'success', text: `${current.applicant_name} forwarded for official exam approval.` });
      await loadTrainees();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  return (
    <Layout
      title="Driving Instructor Portal"
      subtitle="Manage theoretical and practical schedules, record daily attendance & skill progress, and forward completed trainees."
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

      {assignments.length === 0 ? (
        <div className="card p-10 text-center text-slate-500">
          No trainees are currently assigned to you. Ask the Driving School Manager to assign verified trainees.
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left: Assigned Trainees */}
          <div className="lg:col-span-4 space-y-3">
            <div className="text-xs font-bold uppercase tracking-wide text-slate-500">
              Assigned Trainees ({assignments.length})
            </div>
            {assignments.map((a) => (
              <button
                key={a.id}
                onClick={() => setSelectedId(String(a.id))}
                className={`w-full rounded-xl border p-4 text-left transition ${
                  String(a.id) === String(selectedId)
                    ? 'border-gov-700 bg-gov-50 shadow-sm'
                    : 'border-slate-200 bg-white hover:bg-slate-50'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-sm text-slate-900">{a.applicant_name}</span>
                  <StatusBadge status={a.status} />
                </div>
                <div className="mt-1 font-mono text-xs text-slate-500">
                  {a.application_number} &bull; {a.category_code}
                </div>
                <div className="mt-1 text-xs text-slate-600">
                  Theory: <strong>{a.theory_hours_completed}h</strong> &bull; Practical:{' '}
                  <strong>{a.practical_hours_completed}h</strong>
                </div>
              </button>
            ))}
          </div>

          {/* Right: Manage Selected Trainee */}
          {current && (
            <div className="lg:col-span-8 space-y-5">
              <div className="card p-5 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-bold text-slate-900">{current.applicant_name}</h2>
                  <p className="text-xs text-slate-600">
                    {current.application_number} &bull; {current.category_code} — {current.category_name} &bull; Theory:{' '}
                    <strong>{current.theory_hours_completed}h</strong> / Practical:{' '}
                    <strong>{current.practical_hours_completed}h</strong>
                  </p>
                </div>
                {['ASSIGNED', 'IN_PROGRESS'].includes(current.status) && (
                  <button onClick={forwardToOffice} className="btn-success text-xs">
                    <Send className="h-3.5 w-3.5" /> Forward Completed Trainee
                  </button>
                )}
              </div>

              <div className="grid gap-5 md:grid-cols-2">
                {/* Schedule Form */}
                <form onSubmit={createSchedule} className="card p-5 space-y-3">
                  <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                    <CalendarPlus className="h-4 w-4 text-gov-700" />
                    Schedule Training Session
                  </div>
                  <select
                    value={schedForm.session_type}
                    onChange={(e) => setSchedForm({ ...schedForm, session_type: e.target.value })}
                    className="input-field text-xs"
                  >
                    <option value="THEORY">Theoretical Lesson</option>
                    <option value="PRACTICAL">Practical Road Lesson</option>
                  </select>
                  <input
                    required
                    value={schedForm.title}
                    onChange={(e) => setSchedForm({ ...schedForm, title: e.target.value })}
                    placeholder="Lesson Title"
                    className="input-field text-xs"
                  />
                  <div className="grid grid-cols-3 gap-2">
                    <input
                      type="date"
                      required
                      value={schedForm.scheduled_date}
                      onChange={(e) => setSchedForm({ ...schedForm, scheduled_date: e.target.value })}
                      className="input-field text-xs col-span-3"
                    />
                    <input
                      type="time"
                      required
                      value={schedForm.start_time}
                      onChange={(e) => setSchedForm({ ...schedForm, start_time: e.target.value })}
                      className="input-field text-xs col-span-1"
                    />
                    <input
                      type="time"
                      required
                      value={schedForm.end_time}
                      onChange={(e) => setSchedForm({ ...schedForm, end_time: e.target.value })}
                      className="input-field text-xs col-span-2"
                    />
                  </div>
                  <input
                    value={schedForm.location}
                    onChange={(e) => setSchedForm({ ...schedForm, location: e.target.value })}
                    placeholder="Location / Track"
                    className="input-field text-xs"
                  />
                  <button type="submit" className="btn-primary w-full text-xs">
                    Save Schedule &amp; Notify Trainee
                  </button>
                </form>

                {/* Attendance Form */}
                <form onSubmit={logAttendance} className="card p-5 space-y-3">
                  <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                    <ClipboardCheck className="h-4 w-4 text-emerald-700" />
                    Record Daily Attendance &amp; Skill
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <select
                      value={attForm.session_type}
                      onChange={(e) => setAttForm({ ...attForm, session_type: e.target.value })}
                      className="input-field text-xs"
                    >
                      <option value="THEORY">Theory</option>
                      <option value="PRACTICAL">Practical</option>
                    </select>
                    <select
                      value={attForm.status}
                      onChange={(e) => setAttForm({ ...attForm, status: e.target.value })}
                      className="input-field text-xs"
                    >
                      <option value="PRESENT">Present</option>
                      <option value="ABSENT">Absent</option>
                      <option value="EXCUSED">Excused</option>
                    </select>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      type="date"
                      required
                      value={attForm.session_date}
                      onChange={(e) => setAttForm({ ...attForm, session_date: e.target.value })}
                      className="input-field text-xs"
                    />
                    <input
                      type="number"
                      step="0.5"
                      min="0.5"
                      max="8"
                      value={attForm.hours_logged}
                      onChange={(e) => setAttForm({ ...attForm, hours_logged: e.target.value })}
                      placeholder="Hours"
                      className="input-field text-xs"
                    />
                  </div>
                  {attForm.session_type === 'PRACTICAL' && (
                    <input
                      type="number"
                      min="0"
                      max="100"
                      value={attForm.practical_skill_score}
                      onChange={(e) => setAttForm({ ...attForm, practical_skill_score: e.target.value })}
                      placeholder="Practical Skill Score (0-100)"
                      className="input-field text-xs"
                    />
                  )}
                  <input
                    value={attForm.remarks}
                    onChange={(e) => setAttForm({ ...attForm, remarks: e.target.value })}
                    placeholder="Instructor remarks (steering, braking, signage...)"
                    className="input-field text-xs"
                  />
                  <button type="submit" className="btn-success w-full text-xs">
                    Log Attendance
                  </button>
                </form>
              </div>

              {/* Recent Schedules & Attendance */}
              <div className="grid gap-5 md:grid-cols-2">
                <div className="card p-4">
                  <div className="mb-2 text-xs font-bold uppercase text-slate-500">Schedules</div>
                  <div className="space-y-2 max-h-52 overflow-auto">
                    {current.schedules?.length ? (
                      current.schedules.map((s) => (
                        <div key={s.id} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs">
                          <div className="font-bold text-slate-800">{s.title}</div>
                          <div className="text-slate-500">
                            {s.session_type} &bull; {s.scheduled_date} ({s.start_time}–{s.end_time})
                          </div>
                        </div>
                      ))
                    ) : (
                      <div className="text-xs text-slate-400">No schedules yet.</div>
                    )}
                  </div>
                </div>
                <div className="card p-4">
                  <div className="mb-2 text-xs font-bold uppercase text-slate-500">Attendance Log</div>
                  <div className="space-y-2 max-h-52 overflow-auto">
                    {current.attendance_records?.length ? (
                      current.attendance_records.map((r) => (
                        <div key={r.id} className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs">
                          <div className="flex justify-between font-bold">
                            <span>{r.session_date} ({r.session_type})</span>
                            <span>{r.status}</span>
                          </div>
                          <div className="text-slate-500">
                            {r.hours_logged}h
                            {r.practical_skill_score != null && ` • Skill: ${r.practical_skill_score}%`}
                            {r.remarks && ` • ${r.remarks}`}
                          </div>
                        </div>
                      ))
                    ) : (
                      <div className="text-xs text-slate-400">No attendance logged yet.</div>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </Layout>
  );
}
