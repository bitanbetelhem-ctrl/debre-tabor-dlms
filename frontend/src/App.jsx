import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { roleHomePath } from './api';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import PublicApplyPage from './pages/PublicApplyPage';
import ApplicantDashboard from './pages/ApplicantDashboard';
import RegistrarDashboard from './pages/RegistrarDashboard';
import SchoolManagerDashboard from './pages/SchoolManagerDashboard';
import InstructorDashboard from './pages/InstructorDashboard';
import ExaminerDashboard from './pages/ExaminerDashboard';
import AccountantDashboard from './pages/AccountantDashboard';
import OfficerDashboard from './pages/OfficerDashboard';
import AdminDashboard from './pages/AdminDashboard';
import TrafficPoliceDashboard from './pages/TrafficPoliceDashboard';

function ProtectedRoute({ allowedRoles, children }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-600">
        Loading Debre Tabor Transport Office Portal...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to={roleHomePath(user.role)} replace />;
  }
  return children;
}

function HomeRedirect() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={roleHomePath(user.role)} replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<HomeRedirect />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/apply" element={<PublicApplyPage />} />
          <Route path="/register" element={<RegisterPage />} />

          <Route
            path="/applicant"
            element={
              <ProtectedRoute allowedRoles={['APPLICANT', 'ADMIN']}>
                <ApplicantDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/registrar"
            element={
              <ProtectedRoute allowedRoles={['REGISTRAR', 'ADMIN']}>
                <RegistrarDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/school-manager"
            element={
              <ProtectedRoute allowedRoles={['SCHOOL_MANAGER', 'ADMIN']}>
                <SchoolManagerDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/instructor"
            element={
              <ProtectedRoute allowedRoles={['INSTRUCTOR', 'ADMIN']}>
                <InstructorDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/examiner"
            element={
              <ProtectedRoute allowedRoles={['EXAMINER', 'ADMIN']}>
                <ExaminerDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/officer"
            element={
              <ProtectedRoute allowedRoles={['LICENSE_OFFICER', 'ADMIN']}>
                <OfficerDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/accountant"
            element={
              <ProtectedRoute allowedRoles={['ACCOUNTANT', 'ADMIN']}>
                <AccountantDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/police"
            element={
              <ProtectedRoute allowedRoles={['TRAFFIC_POLICE', 'ADMIN']}>
                <TrafficPoliceDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin"
            element={
              <ProtectedRoute allowedRoles={['ADMIN']}>
                <AdminDashboard />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
