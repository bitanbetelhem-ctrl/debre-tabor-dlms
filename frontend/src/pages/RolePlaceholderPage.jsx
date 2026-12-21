import React from 'react';
import { Clock } from 'lucide-react';
import Layout from '../components/Layout';

export default function RolePlaceholderPage({ roleTitle, phase, features }) {
  return (
    <Layout title={roleTitle} subtitle={`Scheduled for Phase ${phase} of the build roadmap.`}>
      <div className="card p-8 max-w-2xl">
        <div className="flex items-center gap-3 text-gov-700 mb-3">
          <Clock className="h-6 w-6" />
          <span className="text-sm font-bold uppercase tracking-wider">Phase {phase} Module</span>
        </div>
        <p className="text-sm text-slate-600 mb-4">
          Authentication and RBAC protection for <strong>{roleTitle}</strong> are active. Full UI &amp; workflows planned next:
        </p>
        <ul className="list-disc pl-5 space-y-1 text-sm text-slate-700">
          {features.map((f) => (
            <li key={f}>{f}</li>
          ))}
        </ul>
      </div>
    </Layout>
  );
}
