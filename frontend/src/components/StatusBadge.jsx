import React from 'react';

const STATUS_STYLES = {
  SUBMITTED: 'bg-blue-50 text-blue-700 ring-blue-600/20',
  DOC_VERIFIED: 'bg-indigo-50 text-indigo-700 ring-indigo-600/20',
  IN_TRAINING: 'bg-cyan-50 text-cyan-700 ring-cyan-600/20',
  TRAINING_COMPLETED: 'bg-teal-50 text-teal-700 ring-teal-600/20',
  UNDER_REVIEW: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  PAYMENT_PENDING: 'bg-orange-50 text-orange-700 ring-orange-600/20',
  PAYMENT_VERIFIED: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  EXAM_SCHEDULED: 'bg-purple-50 text-purple-700 ring-purple-600/20',
  EXAM_PASSED: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20',
  EXAM_FAILED: 'bg-red-50 text-red-700 ring-red-600/20',
  ALCOHOL_BLOCKED: 'bg-red-100 text-red-800 ring-red-700/30',
  LICENSE_ISSUED: 'bg-green-100 text-green-800 ring-green-700/30',
  REJECTED: 'bg-red-50 text-red-700 ring-red-600/20',
  ACTIVE: 'bg-emerald-100 text-emerald-800 ring-emerald-600/30',
  EXPIRED: 'bg-amber-100 text-amber-800 ring-amber-600/30',
  SUSPENDED: 'bg-orange-100 text-orange-800 ring-orange-600/30',
  REVOKED: 'bg-red-100 text-red-800 ring-red-600/30',
  VERIFIED: 'bg-emerald-100 text-emerald-800 ring-emerald-600/30',
  PENDING: 'bg-slate-100 text-slate-700 ring-slate-500/20',
  AWAITING_VERIFICATION: 'bg-amber-50 text-amber-700 ring-amber-600/20',
  PASS: 'bg-emerald-100 text-emerald-800 ring-emerald-600/30',
  FAIL: 'bg-red-100 text-red-800 ring-red-600/30',
  PASSED: 'bg-emerald-100 text-emerald-800 ring-emerald-600/30',
  FAILED: 'bg-red-100 text-red-800 ring-red-600/30',
  BLOCKED_ALCOHOL: 'bg-red-100 text-red-800 ring-red-700/30',
};

export default function StatusBadge({ status, label }) {
  const cls = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700 ring-slate-500/20';
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${cls}`}
    >
      {label || String(status || '').replace(/_/g, ' ')}
    </span>
  );
}
