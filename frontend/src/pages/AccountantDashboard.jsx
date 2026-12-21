import React, { useEffect, useState } from 'react';
import { CheckCircle2, ExternalLink, Receipt, XCircle } from 'lucide-react';
import api, { extractError } from '../api';
import Layout from '../components/Layout';
import StatusBadge from '../components/StatusBadge';

export default function AccountantDashboard() {
  const [payments, setPayments] = useState([]);
  const [summary, setSummary] = useState(null);
  const [filter, setFilter] = useState('');
  const [rejectReasons, setRejectReasons] = useState({});
  const [msg, setMsg] = useState({ type: '', text: '' });

  const loadAll = async () => {
    try {
      const url = filter ? `/payments/?status=${filter}` : '/payments/';
      const [pRes, sRes] = await Promise.all([api.get(url), api.get('/reports/summary/')]);
      setPayments(pRes.data.results || pRes.data);
      setSummary(sRes.data);
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filter]);

  const decide = async (paymentId, decision) => {
    try {
      await api.post(`/payments/${paymentId}/verify/`, {
        decision,
        rejection_reason: rejectReasons[paymentId] || '',
      });
      setMsg({
        type: 'success',
        text: `Payment ${decision === 'APPROVE' ? 'approved and cleared' : 'rejected'}. Applicant notified.`,
      });
      await loadAll();
    } catch (err) {
      setMsg({ type: 'error', text: extractError(err) });
    }
  };

  return (
    <Layout
      title="Accountant Financial Portal"
      subtitle="Inspect Chapa sandbox transactions and bank deposit receipts, audit automatic late renewal penalties, and approve or reject clearances."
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

      {/* KPI Strip */}
      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <div className="card p-4">
          <div className="text-xs font-semibold uppercase text-slate-500">Verified Revenue</div>
          <div className="mt-1 text-2xl font-extrabold text-emerald-700">
            {summary?.verified_revenue_etb || '0.00'} ETB
          </div>
        </div>
        <div className="card p-4">
          <div className="text-xs font-semibold uppercase text-slate-500">Late Penalty Collected</div>
          <div className="mt-1 text-2xl font-extrabold text-amber-600">
            {summary?.late_penalty_revenue_etb || '0.00'} ETB
          </div>
        </div>
        <div className="card p-4">
          <div className="text-xs font-semibold uppercase text-slate-500">Awaiting Verification</div>
          <div className="mt-1 text-2xl font-extrabold text-gov-700">
            {summary?.pending_payments ?? 0}
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="mb-4 flex flex-wrap gap-2">
        {[
          { v: '', l: 'All Payments' },
          { v: 'AWAITING_VERIFICATION', l: 'Awaiting Verification' },
          { v: 'VERIFIED', l: 'Verified' },
          { v: 'PENDING', l: 'Pending Chapa' },
          { v: 'REJECTED', l: 'Rejected' },
        ].map((f) => (
          <button
            key={f.v}
            onClick={() => setFilter(f.v)}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
              filter === f.v ? 'bg-gov-700 text-white' : 'border border-slate-200 bg-white text-slate-700'
            }`}
          >
            {f.l}
          </button>
        ))}
      </div>

      <div className="space-y-4">
        {payments.length === 0 ? (
          <div className="card p-10 text-center text-slate-500">No payments match the selected filter.</div>
        ) : (
          payments.map((p) => (
            <div key={p.id} className="card p-5">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Receipt className="h-4 w-4 text-gov-700" />
                    <span className="font-mono font-bold text-slate-900">{p.tx_ref}</span>
                    <StatusBadge status={p.status} label={p.status_display} />
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                      {p.payment_method_display}
                    </span>
                  </div>
                  <div className="mt-1 text-sm text-slate-700">
                    Applicant: <strong>{p.applicant_detail?.full_name}</strong> &bull; App:{' '}
                    <span className="font-mono text-xs">{p.application_number}</span>
                  </div>
                  <div className="mt-1 text-xs text-slate-600">
                    Base Fee: <strong>{p.base_fee} ETB</strong>
                    {Number(p.late_penalty_fee) > 0 && (
                      <>
                        {' '}+ Late Penalty ({p.days_overdue}d overdue):{' '}
                        <strong className="text-red-700">{p.late_penalty_fee} ETB</strong>
                      </>
                    )}
                    {' '}= <strong className="text-slate-900">{p.total_amount} {p.currency}</strong>
                  </div>
                  {p.bank_name && (
                    <div className="mt-1 text-xs text-slate-500">
                      Bank: {p.bank_name} &bull; Ref: <code className="font-mono">{p.bank_reference_number}</code>{' '}
                      &bull; Deposit Date: {p.deposit_date || '—'}
                    </div>
                  )}
                  {p.receipt_file && (
                    <a
                      href={p.receipt_file}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-gov-700 hover:underline"
                    >
                      <ExternalLink className="h-3.5 w-3.5" /> Inspect Uploaded Bank Receipt
                    </a>
                  )}
                  {p.rejection_reason && (
                    <div className="mt-2 text-xs text-red-700">
                      Rejection reason: <strong>{p.rejection_reason}</strong>
                    </div>
                  )}
                </div>

                {p.status !== 'VERIFIED' && (
                  <div className="flex flex-col gap-2 w-full sm:w-64">
                    <input
                      value={rejectReasons[p.id] || ''}
                      onChange={(e) => setRejectReasons({ ...rejectReasons, [p.id]: e.target.value })}
                      placeholder="Rejection reason (if rejecting)"
                      className="input-field text-xs py-1.5"
                    />
                    <div className="flex gap-2">
                      <button onClick={() => decide(p.id, 'APPROVE')} className="btn-success flex-1 text-xs py-1.5">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                      </button>
                      <button onClick={() => decide(p.id, 'REJECT')} className="btn-danger flex-1 text-xs py-1.5">
                        <XCircle className="h-3.5 w-3.5" /> Reject
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </Layout>
  );
}
