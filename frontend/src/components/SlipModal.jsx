import React from 'react';
import { QRCodeCanvas } from 'qrcode.react';
import { Printer, X } from 'lucide-react';
import StatusBadge from './StatusBadge';

export default function SlipModal({ slip, onClose }) {
  if (!slip) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
      <div className="w-full max-w-lg rounded-2xl bg-white shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between bg-gov-900 px-6 py-4 text-white no-print">
          <h3 className="text-base font-bold">QR-Coded Applicant Slip</h3>
          <button onClick={onClose} className="rounded-lg p-1 hover:bg-white/10">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="p-6" id="printable-slip">
          <div className="text-center border-b border-dashed border-slate-300 pb-4">
            <div className="text-xs font-bold uppercase tracking-widest text-gov-700">
              Federal Democratic Republic of Ethiopia
            </div>
            <div className="mt-0.5 text-lg font-extrabold text-slate-900">{slip.office_name}</div>
            <div className="text-xs text-slate-500">
              {slip.office_address} &bull; {slip.contact_phone}
            </div>
          </div>

          <div className="mt-5 flex flex-col items-center gap-4 sm:flex-row sm:items-start">
            <div className="rounded-xl border-2 border-slate-200 bg-white p-2">
              <QRCodeCanvas value={slip.qr_payload || slip.application_number} size={136} level="H" />
            </div>

            <div className="flex-1 space-y-2 text-sm w-full">
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Application #</span>
                <span className="font-mono font-bold text-slate-900">{slip.application_number}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Type</span>
                <span className="font-medium">{slip.application_type_display}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Applicant</span>
                <span className="font-semibold text-slate-900">{slip.applicant_name}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Phone</span>
                <span>{slip.applicant_phone || '—'}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">National ID</span>
                <span className="font-mono text-xs">{slip.applicant_national_id || '—'}</span>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-500">Category</span>
                <span className="font-semibold text-gov-700">
                  {slip.category_code} — {slip.category_name}
                </span>
              </div>
              {slip.driving_school_name && (
                <div className="flex justify-between gap-2">
                  <span className="text-slate-500">Driving School</span>
                  <span className="text-right text-xs font-medium">{slip.driving_school_name}</span>
                </div>
              )}
              <div className="flex justify-between items-center gap-2 pt-1">
                <span className="text-slate-500">Status</span>
                <StatusBadge status={slip.status} label={slip.status_display} />
              </div>
            </div>
          </div>

          <div className="mt-5 rounded-lg bg-slate-50 p-3 text-xs text-slate-700 border border-slate-200">
            <div className="flex justify-between font-semibold">
              <span>Service Fee Estimate:</span>
              <span>{slip.base_fee} ETB</span>
            </div>
            {slip.penalty && Number(slip.penalty.late_penalty_fee) > 0 && (
              <div className="mt-1 flex justify-between text-amber-800 font-semibold">
                <span>Late Renewal Penalty ({slip.penalty.days_overdue} days overdue):</span>
                <span>{slip.penalty.late_penalty_fee} ETB</span>
              </div>
            )}
            <div className="mt-1 text-[11px] text-slate-500 font-mono truncate">
              Token: {slip.slip_token}
            </div>
          </div>

          <div className="mt-5 flex justify-end gap-2 no-print">
            <button onClick={onClose} className="btn-secondary">
              Close
            </button>
            <button onClick={() => window.print()} className="btn-primary">
              <Printer className="h-4 w-4" />
              Print Slip
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
