import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Lock, ShieldCheck, User, ArrowRight } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { extractError, roleHomePath } from '../api';

const DEMO_ACCOUNTS = [
  { role: 'Applicant', username: 'applicant', desc: 'Abebe Kebede (Active AUTO license)' },
  { role: 'Renewal Demo', username: 'renewal_demo', desc: 'Meron Desta (Expired TAXI-1)' },
  { role: 'Registrar', username: 'registrar', desc: 'Tigist Alemu (Walk-in & Verify)' },
  { role: 'School Manager', username: 'manager', desc: 'Dawit Tesfaye' },
  { role: 'Instructor', username: 'instructor', desc: 'Solomon Girma' },
  { role: 'Examiner', username: 'examiner', desc: 'Mulugeta Tadesse' },
  { role: 'License Officer', username: 'officer', desc: 'Rahel Bekele' },
  { role: 'Accountant', username: 'accountant', desc: 'Yonas Mekonnen' },
  { role: 'Traffic Police', username: 'police', desc: 'Getachew Worku' },
  { role: 'System Admin', username: 'admin', desc: 'Administrator' },
];

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const user = await login(username.trim(), password);
      navigate(roleHomePath(user.role));
    } catch (err) {
      setError(extractError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const quickFill = (u) => {
    setUsername(u);
    setPassword('Password123!');
    setError('');
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-gov-900 via-gov-800 to-slate-900 flex flex-col">
      <div className="h-1.5 w-full flex">
        <div className="flex-1 bg-eth-green" />
        <div className="flex-1 bg-eth-gold" />
        <div className="flex-1 bg-eth-red" />
      </div>

      <div className="flex-1 flex items-center justify-center p-4 sm:p-8">
        <div className="w-full max-w-5xl grid gap-6 lg:grid-cols-12 items-stretch">
          {/* Left Login Card */}
          <div className="lg:col-span-6 rounded-2xl bg-white p-8 shadow-2xl flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-3 mb-6">
                <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-gov-900 text-amber-300 shadow">
                  <ShieldCheck className="h-7 w-7" />
                </div>
                <div>
                  <h1 className="text-lg font-extrabold text-slate-900">
                    Debre Tabor City Transport Office
                  </h1>
                  <p className="text-xs font-medium text-slate-500">
                    Driving License Registration, Renewal &amp; Management Portal
                  </p>
                </div>
              </div>

              <h2 className="text-2xl font-bold text-slate-900">Sign In</h2>
              <p className="mt-1 text-sm text-slate-600">
                Enter your username or email address to access your role dashboard.
              </p>

              {error && (
                <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
                  {error}
                </div>
              )}

              <form onSubmit={handleSubmit} className="mt-6 space-y-4">
                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                    Username or Email
                  </label>
                  <div className="relative">
                    <User className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                    <input
                      type="text"
                      required
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      placeholder="e.g. applicant or registrar"
                      className="input-field pl-9"
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                    Password
                  </label>
                  <div className="relative">
                    <Lock className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                    <input
                      type="password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Enter your password"
                      className="input-field pl-9"
                    />
                  </div>
                </div>

                <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
                  {submitting ? 'Signing in...' : 'Sign In to Portal'}
                  <ArrowRight className="h-4 w-4" />
                </button>
              </form>
            </div>

            <div className="mt-6 border-t border-slate-200 pt-4 text-center text-sm text-slate-600">
              New applicant?{' '}
              <Link to="/register" className="font-semibold text-gov-700 hover:underline">
                Create an Applicant Account
              </Link>
            </div>
          </div>

          {/* Right Demo Accounts Panel */}
          <div className="lg:col-span-6 rounded-2xl border border-white/15 bg-white/10 p-6 text-white backdrop-blur-sm flex flex-col">
            <h3 className="text-base font-bold text-amber-300">Demo Role Accounts (9 Roles)</h3>
            <p className="mt-1 text-xs text-blue-100">
              Click any role below to auto-fill credentials. Shared demo password:{' '}
              <code className="rounded bg-white/15 px-1.5 py-0.5 font-mono">Password123!</code>
            </p>
            <div className="mt-4 grid gap-2 sm:grid-cols-2 flex-1 content-start">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.username}
                  type="button"
                  onClick={() => quickFill(acc.username)}
                  className="rounded-xl border border-white/15 bg-white/10 p-3 text-left transition hover:bg-white/20"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-white">{acc.role}</span>
                    <span className="font-mono text-[10px] text-amber-200">{acc.username}</span>
                  </div>
                  <div className="mt-0.5 text-[11px] text-blue-100 truncate">{acc.desc}</div>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
