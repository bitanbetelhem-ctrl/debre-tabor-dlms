import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { LogOut, ShieldCheck, UserCircle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function Layout({ title, subtitle, navItems = [], children }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Top Ethiopian government accent bar */}
      <div className="h-1 w-full flex no-print">
        <div className="flex-1 bg-eth-green" />
        <div className="flex-1 bg-eth-gold" />
        <div className="flex-1 bg-eth-red" />
      </div>

      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-gov-900 text-white shadow-sm no-print">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-white/10 ring-1 ring-white/20">
              <ShieldCheck className="h-6 w-6 text-amber-300" />
            </div>
            <div>
              <div className="text-sm font-bold leading-tight tracking-wide">
                Debre Tabor City Transport Office
              </div>
              <div className="text-xs text-blue-200">
                Driving License Registration, Renewal &amp; Management System
              </div>
            </div>
          </div>

          {user && (
            <div className="flex items-center gap-3">
              <div className="hidden text-right sm:block">
                <div className="flex items-center justify-end gap-1.5 text-sm font-semibold">
                  <UserCircle className="h-4 w-4 text-blue-200" />
                  <span>{user.full_name}</span>
                </div>
                <div className="text-[11px] font-medium uppercase tracking-wider text-amber-300">
                  {user.role_display}
                </div>
              </div>
              <button
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-lg bg-white/10 px-3 py-1.5 text-xs font-semibold text-white ring-1 ring-white/20 transition hover:bg-white/20"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </button>
            </div>
          )}
        </div>

        {navItems.length > 0 && (
          <div className="border-t border-white/10 bg-gov-800/70">
            <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-4 py-1.5 sm:px-6">
              {navItems.map((item) => (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-medium transition ${
                    item.active
                      ? 'bg-white text-gov-900 shadow-sm'
                      : 'text-blue-100 hover:bg-white/10 hover:text-white'
                  }`}
                >
                  {item.label}
                </Link>
              ))}
            </nav>
          </div>
        )}
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {(title || subtitle) && (
          <div className="mb-6 no-print">
            {title && <h1 className="text-2xl font-bold text-slate-900">{title}</h1>}
            {subtitle && <p className="mt-1 text-sm text-slate-600">{subtitle}</p>}
          </div>
        )}
        {children}
      </main>
    </div>
  );
}
