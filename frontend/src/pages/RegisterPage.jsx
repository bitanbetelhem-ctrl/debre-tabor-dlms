import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ShieldCheck, ArrowLeft } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { extractError } from '../api';

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    username: '',
    email: '',
    first_name: '',
    last_name: '',
    phone: '+2519',
    national_id: '',
    date_of_birth: '',
    gender: 'MALE',
    address: 'Debre Tabor, Amhara',
    kebele: '',
    education_level: 'GRADE_10',
    password: '',
    password_confirm: '',
  });
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleChange = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await register(form);
      navigate('/applicant');
    } catch (err) {
      setError(extractError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="h-1.5 w-full flex">
        <div className="flex-1 bg-eth-green" />
        <div className="flex-1 bg-eth-gold" />
        <div className="flex-1 bg-eth-red" />
      </div>

      <div className="mx-auto max-w-2xl px-4 py-8">
        <Link to="/apply" className="inline-flex items-center gap-1.5 text-sm font-semibold text-gov-700 hover:underline mb-4">
          <ArrowLeft className="h-4 w-4" />
          Back to Applicant Portal
        </Link>

        <div className="card p-6 sm:p-8">
          <div className="flex items-center gap-3 mb-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-gov-900 text-amber-300">
              <ShieldCheck className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900">Applicant Account Registration</h1>
              <p className="text-xs text-slate-500">Debre Tabor City Transport Office Digital Portal</p>
            </div>
          </div>

          {error && (
            <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">First Name *</label>
              <input name="first_name" required value={form.first_name} onChange={handleChange} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Last Name *</label>
              <input name="last_name" required value={form.last_name} onChange={handleChange} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Username *</label>
              <input name="username" required value={form.username} onChange={handleChange} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Email *</label>
              <input name="email" type="email" required value={form.email} onChange={handleChange} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Phone Number *</label>
              <input name="phone" required value={form.phone} onChange={handleChange} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">National / Kebele ID</label>
              <input name="national_id" value={form.national_id} onChange={handleChange} placeholder="ET-AMH-DT-..." className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Date of Birth *</label>
              <input name="date_of_birth" type="date" required value={form.date_of_birth} onChange={handleChange} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Gender</label>
              <select name="gender" value={form.gender} onChange={handleChange} className="input-field">
                <option value="MALE">Male</option>
                <option value="FEMALE">Female</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Education Level *</label>
              <select name="education_level" value={form.education_level} onChange={handleChange} className="input-field">
                <option value="GRADE_4">Grade 4</option>
                <option value="GRADE_8">Grade 8</option>
                <option value="GRADE_10">Grade 10</option>
                <option value="GRADE_12">Grade 12</option>
                <option value="DIPLOMA">Diploma / TVET</option>
                <option value="DEGREE">Bachelor's Degree</option>
                <option value="MASTERS">Master's Degree or Higher</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Kebele</label>
              <input name="kebele" value={form.kebele} onChange={handleChange} placeholder="e.g. 03" className="input-field" />
            </div>
            <div className="sm:col-span-2">
              <label className="mb-1 block text-xs font-semibold text-slate-700">Residential Address</label>
              <input name="address" value={form.address} onChange={handleChange} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Password *</label>
              <input name="password" type="password" required minLength={6} value={form.password} onChange={handleChange} className="input-field" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Confirm Password *</label>
              <input name="password_confirm" type="password" required minLength={6} value={form.password_confirm} onChange={handleChange} className="input-field" />
            </div>
            <div className="sm:col-span-2 pt-2">
              <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
                {submitting ? 'Creating Account...' : 'Register Account'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
}
