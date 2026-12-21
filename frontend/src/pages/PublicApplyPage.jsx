import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  CreditCard,
  FilePlus2,
  Lock,
  ShieldCheck,
  User,
} from 'lucide-react';
import api, { extractError, roleHomePath } from '../api';
import { useAuth } from '../context/AuthContext';

/**
 * Clean public-facing Applicant portal (/apply).
 * Intentionally hides all internal staff quick-login buttons and demo credentials.
 */
export default function PublicApplyPage() {
  const { login, user } = useAuth();
  const navigate = useNavigate();

  const [schools, setSchools] = useState([]);
  const [categories, setCategories] = useState([]);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    Promise.all([api.get('/driving-schools/'), api.get('/categories/')])
      .then(([sRes, cRes]) => {
        setSchools(sRes.data.results || sRes.data);
        setCategories(cRes.data.results || cRes.data);
      })
      .catch(() => {
        // Keep page usable even while a free-tier backend wakes up
      });
  }, []);

  const handleApplicantLogin = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const signedIn = await login(username.trim(), password);
      navigate(roleHomePath(signedIn.role));
    } catch (err) {
      setError(extractError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Ethiopian tricolor top accent */}
      <div className="h-1.5 w-full flex">
        <div className="flex-1 bg-eth-green" />
        <div className="flex-1 bg-eth-gold" />
        <div className="flex-1 bg-eth-red" />
      </div>

      {/* Header */}
      <header className="bg-gov-900 text-white shadow-sm">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-white/10 ring-1 ring-white/20">
              <ShieldCheck className="h-6 w-6 text-amber-300" />
            </div>
            <div>
              <div className="text-sm sm:text-base font-bold leading-tight">
                Debre Tabor City Transport Office
              </div>
              <div className="text-[11px] text-blue-200">
                Public Online Driving License Application &amp; Renewal Portal
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {user ? (
              <Link to={roleHomePath(user.role)} className="rounded-lg bg-amber-400 px-3.5 py-2 text-xs font-bold text-gov-900 hover:bg-amber-300">
                Open Dashboard
              </Link>
            ) : (
              <Link
                to="/register"
                className="rounded-lg bg-amber-400 px-3.5 py-2 text-xs font-bold text-gov-900 hover:bg-amber-300"
              >
                Register Now
              </Link>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl flex-1 px-4 py-8 sm:px-6 space-y-8 w-full">
        {/* Hero + Clean Applicant Sign-In */}
        <div className="grid gap-6 lg:grid-cols-12 items-start">
          <div className="lg:col-span-7 space-y-5">
            <div className="inline-flex items-center gap-2 rounded-full bg-blue-100 px-3 py-1 text-xs font-semibold text-gov-800">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Official Online Service — Open 24/7
            </div>
            <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-slate-900">
              Apply or Renew Your Driving License Online
            </h1>
            <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
              Submit your new driving license application or renew an expired license from your phone
              or computer. Upload your documents, choose an accredited Debre Tabor driving school,
              pay fees online via Chapa or bank receipt, track your training and exam schedule, and
              download your QR-coded Digital Driving License.
            </p>

            <div className="flex flex-wrap gap-3 pt-1">
              <Link to="/register" className="btn-primary py-3 px-6 text-sm">
                <FilePlus2 className="h-4 w-4" />
                Start New Application (Register)
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>

            <div className="grid gap-3 sm:grid-cols-3 pt-2">
              {[
                { icon: FilePlus2, title: '1. Register & Apply', desc: 'Upload ID, Education & Medical clearance.' },
                { icon: CreditCard, title: '2. Pay & Train', desc: 'Chapa or bank receipt + accredited school.' },
                { icon: ShieldCheck, title: '3. QR Digital License', desc: 'Download PDF card verified by Traffic Police.' },
              ].map(({ icon: Icon, title, desc }) => (
                <div key={title} className="card p-4">
                  <Icon className="h-5 w-5 text-gov-700 mb-2" />
                  <div className="text-xs font-bold text-slate-900">{title}</div>
                  <div className="text-[11px] text-slate-500 mt-0.5">{desc}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Clean Applicant Sign-In Card (NO staff demo buttons) */}
          <div className="lg:col-span-5 card p-6 sm:p-7">
            <h2 className="text-lg font-bold text-slate-900">Already Have an Account?</h2>
            <p className="mt-1 text-xs text-slate-500">
              Sign in to check your application status, training schedule, exam scores, or digital license.
            </p>

            {error && (
              <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-xs text-red-700">
                {error}
              </div>
            )}

            <form onSubmit={handleApplicantLogin} className="mt-5 space-y-4">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  Username or Email
                </label>
                <div className="relative">
                  <User className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <input
                    type="text"
                    required
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    placeholder="Enter your username or email"
                    className="input-field pl-9"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">Password</label>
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
                {submitting ? 'Signing in...' : 'Sign In'}
              </button>
            </form>

            <div className="mt-5 border-t border-slate-100 pt-4 text-center text-xs text-slate-600">
              First time applying?{' '}
              <Link to="/register" className="font-bold text-gov-700 hover:underline">
                Create Applicant Account
              </Link>
            </div>
          </div>
        </div>

        {/* Accredited Driving Schools */}
        {schools.length > 0 && (
          <section className="space-y-3">
            <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
              <Building2 className="h-5 w-5 text-gov-700" />
              Accredited Driving Schools in Debre Tabor
            </h2>
            <div className="grid gap-4 md:grid-cols-3">
              {schools.map((s) => (
                <div key={s.id} className="card p-4">
                  <div className="text-[11px] font-mono font-semibold text-gov-700">
                    {s.accreditation_code}
                  </div>
                  <div className="mt-1 text-sm font-bold text-slate-900">{s.name}</div>
                  <div className="mt-1 text-xs text-slate-500">{s.address}</div>
                  {s.phone && <div className="mt-1 text-xs text-slate-600">{s.phone}</div>}
                </div>
              ))}
            </div>
          </section>
        )}

        {/* License Categories */}
        {categories.length > 0 && (
          <section className="space-y-3">
            <h2 className="text-lg font-bold text-slate-900">License Categories &amp; Standard Fees</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {categories.map((c) => (
                <div key={c.id} className="card p-4 flex items-center justify-between gap-3">
                  <div>
                    <div className="text-xs font-bold text-slate-900">
                      {c.code} — {c.name}
                    </div>
                    <div className="text-[11px] text-slate-500 mt-0.5">
                      Min Age {c.min_age} &bull; {c.min_education_display}
                    </div>
                  </div>
                  <div className="text-right font-mono text-xs shrink-0">
                    <div className="font-bold text-gov-700">{c.base_fee} ETB</div>
                    <div className="text-[10px] text-slate-500">Renew: {c.renewal_fee}</div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}
      </main>

      <footer className="border-t border-slate-200 bg-white py-4 text-center text-xs text-slate-500">
        &copy; {new Date().getFullYear()} Debre Tabor City Transport Office &bull; Amhara Region, Ethiopia
      </footer>
    </div>
  );
}
