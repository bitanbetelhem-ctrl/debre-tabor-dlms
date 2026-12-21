import React, { createContext, useContext, useEffect, useState } from 'react';
import api from '../api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem('dt_user');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem('dt_access_token');
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get('/auth/me/')
      .then((res) => {
        setUser(res.data);
        localStorage.setItem('dt_user', JSON.stringify(res.data));
      })
      .catch(() => {
        localStorage.removeItem('dt_access_token');
        localStorage.removeItem('dt_refresh_token');
        localStorage.removeItem('dt_user');
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (username, password) => {
    const res = await api.post('/auth/login/', { username, password });
    localStorage.setItem('dt_access_token', res.data.access);
    localStorage.setItem('dt_refresh_token', res.data.refresh);
    localStorage.setItem('dt_user', JSON.stringify(res.data.user));
    setUser(res.data.user);
    return res.data.user;
  };

  const register = async (payload) => {
    const res = await api.post('/auth/register/', payload);
    localStorage.setItem('dt_access_token', res.data.access);
    localStorage.setItem('dt_refresh_token', res.data.refresh);
    localStorage.setItem('dt_user', JSON.stringify(res.data.user));
    setUser(res.data.user);
    return res.data.user;
  };

  const logout = async () => {
    const refresh = localStorage.getItem('dt_refresh_token');
    try {
      await api.post('/auth/logout/', { refresh });
    } catch {
      // ignore logout network errors
    }
    localStorage.removeItem('dt_access_token');
    localStorage.removeItem('dt_refresh_token');
    localStorage.removeItem('dt_user');
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, setUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
