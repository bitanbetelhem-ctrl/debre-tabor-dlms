import React, { useEffect, useState } from 'react';
import {
  Activity,
  DatabaseBackup,
  Settings,
  UserPlus,
  Users,
  Layers,
} from 'lucide-react';
import api, { extractError } from '../api';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';

const ROLES = [
  'APPLICANT',
  'REGISTRAR',
  'SCHOOL_MANAGER',
  'INSTRUCTOR',
  'EXAMINER',
  'LICENSE_OFFICER',
  'ACCOUNTANT',
  'TRAFFIC_POLICE',
  'ADMIN',
];

export default function AdminDashboard() {
  const [tab, setTab] = useState('users');
  const [users, setUsers] = useState([]);
  const [categories, setCategories] = useState([]);
  const [schools, setSchools] = useState([]);
  const [sysSettings, setSysSettings] = useState(null);
  const [auditLogs, setAuditLogs] = useState([]);
  const [msg, setMsg] = useState({ type: '', text: '' });

  const [newUser, setNewUser] = useState({
    username: '',
    email: '',
    first_name: '',
    last_name: '',
    role: 'INSTRUCTOR',
    phone: '+2519',
    password: 'Password123!',
  });

  const loadAll = async () => {
    try {
      const [uRes, cRes, sRes, stRes, aRes] = await Promise.all([
        api.get('/auth/users/'),
        api.get('/categories/'),
        api.get('/driving-schools/'),
        api.get('/settings/'),
        api.get('/auth/audit-logs/'),
      ]);
      setUsers(uRes.data.results || uRes.data);
      setCategories(cRes.data.results || cRes.data);
      setSchools(sRes.data.results || sRes.data);
      setSysSettings(stRes.data);
      setAuditLogs(aRes.data.results || aRes.data);
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const createUser = async (e) => {
    e.preventDefault();
    try {
      await api.post('/auth/users/', newUser);
      setMsg({ type: 'success', text: `Created user ${newUser.username} (${newUser.role}).` });
      setNewUser({ username: '', email: '', first_name: '', last_name: '', role: 'INSTRUCTOR', phone: '+2519', password: 'Password123!' });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const toggleActive = async (id) => {
    try {
      await api.post(`/auth/users/${id}/toggle-active/`);
      setMsg({ type: 'success', text: 'User activation status toggled.' });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const saveSettings = async (e) => {
    e.preventDefault();
    try {
      await api.patch('/settings/', sysSettings);
      setMsg({ type: 'success', text: 'System parameters saved.' });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  const downloadBackup = async () => {
    try {
      const res = await api.get('/admin/backup/', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement('a');
      a.href = url;
      a.setAttribute('download', `debre_tabor_dlms_backup_${new Date().toISOString().slice(0, 10)}.json`);
      document.body.appendChild(a);
      a.click();
      a.remove();
      setMsg({ type: 'success', text: 'Database backup snapshot downloaded and logged.' });
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  return (
    <Layout
      title="System Administrator Console"
      subtitle="Manage accounts across all 9 roles, configure categories/schools/fees/penalty rules, inspect audit logs, and export database backups."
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

      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {[
            { id: 'users', label: `Users (${users.length})`, icon: Users },
            { id: 'catalog', label: 'Categories & Schools', icon: Layers },
            { id: 'settings', label: 'System Parameters', icon: Settings },
            { id: 'audit', label: `Audit Logs (${auditLogs.length})`, icon: Activity },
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
        <button onClick={downloadBackup} className="btn-secondary text-xs">
          <DatabaseBackup className="h-4 w-4 text-gov-700" />
          Export DB Backup (JSON)
        </button>
      </div>

      {/* USERS */}
      {tab === 'users' && (
        <div className="space-y-6">
          <form onSubmit={createUser} className="card p-5 grid gap-3 sm:grid-cols-4">
            <div className="sm:col-span-4 text-sm font-bold text-slate-900 flex items-center gap-2">
              <UserPlus className="h-4 w-4 text-gov-700" /> Create User Account (All 9 Roles)
            </div>
            <input required placeholder="Username" value={newUser.username} onChange={(e) => setNewUser({ ...newUser, username: e.target.value })} className="input-field text-xs" />
            <input required type="email" placeholder="Email" value={newUser.email} onChange={(e) => setNewUser({ ...newUser, email: e.target.value })} className="input-field text-xs" />
            <input required placeholder="First Name" value={newUser.first_name} onChange={(e) => setNewUser({ ...newUser, first_name: e.target.value })} className="input-field text-xs" />
            <input required placeholder="Last Name" value={newUser.last_name} onChange={(e) => setNewUser({ ...newUser, last_name: e.target.value })} className="input-field text-xs" />
            <select value={newUser.role} onChange={(e) => setNewUser({ ...newUser, role: e.target.value })} className="input-field text-xs">
              {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
            </select>
            <input placeholder="Phone" value={newUser.phone} onChange={(e) => setNewUser({ ...newUser, phone: e.target.value })} className="input-field text-xs" />
            <input placeholder="Password" value={newUser.password} onChange={(e) => setNewUser({ ...newUser, password: e.target.value })} className="input-field text-xs" />
            <button type="submit" className="btn-primary text-xs">Create User</button>
          </form>

          <div className="card overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-100 text-slate-600 uppercase">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">Email / Phone</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3 font-semibold text-slate-900">
                      {u.full_name} <span className="font-mono text-slate-400">({u.username})</span>
                    </td>
                    <td className="px-4 py-3"><StatusBadge status="SUBMITTED" label={u.role} /></td>
                    <td className="px-4 py-3 text-slate-600">{u.email}<br />{u.phone}</td>
                    <td className="px-4 py-3">
                      <StatusBadge status={u.is_active ? 'ACTIVE' : 'SUSPENDED'} label={u.is_active ? 'Active' : 'Inactive'} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button onClick={() => toggleActive(u.id)} className="btn-secondary text-[11px] py-1 px-2.5">
                        {u.is_active ? 'Deactivate' : 'Activate'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* CATEGORIES & SCHOOLS */}
      {tab === 'catalog' && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="card p-5">
            <h3 className="text-sm font-bold text-slate-900 mb-3">License Categories &amp; Fees</h3>
            <div className="space-y-2 text-xs">
              {categories.map((c) => (
                <div key={c.id} className="rounded-lg border border-slate-200 p-3 flex justify-between items-center">
                  <div>
                    <div className="font-bold text-slate-900">{c.code} — {c.name}</div>
                    <div className="text-slate-500">Min Age {c.min_age} &bull; {c.min_education_display} &bull; Valid {c.validity_years}y</div>
                  </div>
                  <div className="text-right font-mono">
                    <div className="font-bold text-gov-700">{c.base_fee} ETB</div>
                    <div className="text-slate-500">Renew: {c.renewal_fee}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
          <div className="card p-5">
            <h3 className="text-sm font-bold text-slate-900 mb-3">Accredited Driving Schools</h3>
            <div className="space-y-2 text-xs">
              {schools.map((s) => (
                <div key={s.id} className="rounded-lg border border-slate-200 p-3">
                  <div className="flex justify-between font-bold text-slate-900">
                    <span>{s.name}</span>
                    <span className="font-mono text-gov-700">{s.accreditation_code}</span>
                  </div>
                  <div className="text-slate-500 mt-0.5">{s.address} &bull; {s.phone}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* SETTINGS */}
      {tab === 'settings' && sysSettings && (
        <form onSubmit={saveSettings} className="card p-6 max-w-2xl space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700">Office Name</label>
              <input value={sysSettings.office_name} onChange={(e) => setSysSettings({ ...sysSettings, office_name: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Late Penalty Grace Period (Days)</label>
              <input type="number" value={sysSettings.late_penalty_grace_days} onChange={(e) => setSysSettings({ ...sysSettings, late_penalty_grace_days: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Late Penalty Flat Fee (ETB)</label>
              <input type="number" step="0.01" value={sysSettings.late_penalty_flat_fee} onChange={(e) => setSysSettings({ ...sysSettings, late_penalty_flat_fee: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Late Penalty Per Day (ETB)</label>
              <input type="number" step="0.01" value={sysSettings.late_penalty_per_day} onChange={(e) => setSysSettings({ ...sysSettings, late_penalty_per_day: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Passing Theory Score (%)</label>
              <input type="number" step="0.5" value={sysSettings.passing_theory_score} onChange={(e) => setSysSettings({ ...sysSettings, passing_theory_score: e.target.value })} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Passing Practical Score (%)</label>
              <input type="number" step="0.5" value={sysSettings.passing_practical_score} onChange={(e) => setSysSettings({ ...sysSettings, passing_practical_score: e.target.value })} className="input-field" />
            </div>
            <div className="flex items-center gap-2 pt-4">
              <input
                type="checkbox"
                checked={!!sysSettings.chapa_sandbox_mode}
                onChange={(e) => setSysSettings({ ...sysSettings, chapa_sandbox_mode: e.target.checked })}
              />
              <label className="text-xs font-semibold text-slate-700">Chapa Sandbox Mode Enabled</label>
            </div>
          </div>
          <button type="submit" className="btn-primary">Save System Parameters</button>
        </form>
      )}

      {/* AUDIT LOGS */}
      {tab === 'audit' && (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-100 text-slate-600 uppercase">
              <tr>
                <th className="px-4 py-3">Timestamp</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {auditLogs.map((log) => (
                <tr key={log.id}>
                  <td className="px-4 py-2.5 whitespace-nowrap text-slate-500">
                    {new Date(log.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-2.5 font-semibold">{log.actor_username} ({log.actor_role})</td>
                  <td className="px-4 py-2.5 font-mono text-gov-700">{log.action}</td>
                  <td className="px-4 py-2.5 text-slate-700">{log.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Layout>
  );
}
