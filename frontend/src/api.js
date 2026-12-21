import axios from 'axios';

const rawApiBase =
  import.meta.env.VITE_API_BASE_URL ||
  import.meta.env.VITE_API_URL ||
  'http://127.0.0.1:8000/api';

const API_BASE_URL = rawApiBase.replace(/\/+$/, '');

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('dt_access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

let isRefreshing = false;
let failedQueue = [];

const processQueue = (error, token = null) => {
  failedQueue.forEach((prom) => {
    if (error) prom.reject(error);
    else prom.resolve(token);
  });
  failedQueue = [];
};

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (error.response?.status === 401 && !originalRequest._retry) {
      const refresh = localStorage.getItem('dt_refresh_token');
      if (!refresh) {
        localStorage.removeItem('dt_access_token');
        localStorage.removeItem('dt_user');
        return Promise.reject(error);
      }

      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            originalRequest.headers.Authorization = `Bearer ${token}`;
            return api(originalRequest);
          })
          .catch((err) => Promise.reject(err));
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const res = await axios.post(`${API_BASE_URL}/auth/refresh/`, { refresh });
        const newAccess = res.data.access;
        localStorage.setItem('dt_access_token', newAccess);
        if (res.data.refresh) {
          localStorage.setItem('dt_refresh_token', res.data.refresh);
        }
        processQueue(null, newAccess);
        originalRequest.headers.Authorization = `Bearer ${newAccess}`;
        return api(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError, null);
        localStorage.removeItem('dt_access_token');
        localStorage.removeItem('dt_refresh_token');
        localStorage.removeItem('dt_user');
        window.location.href = '/login';
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }
    return Promise.reject(error);
  }
);

export const roleHomePath = (role) => {
  const map = {
    APPLICANT: '/applicant',
    REGISTRAR: '/registrar',
    SCHOOL_MANAGER: '/school-manager',
    INSTRUCTOR: '/instructor',
    EXAMINER: '/examiner',
    LICENSE_OFFICER: '/officer',
    ACCOUNTANT: '/accountant',
    TRAFFIC_POLICE: '/police',
    ADMIN: '/admin',
  };
  return map[role] || '/login';
};

export const extractError = (err) => {
  const data = err?.response?.data;
  if (!data) return err?.message || 'Network error occurred.';
  if (typeof data === 'string') return data;
  if (data.detail) return data.detail;
  if (data.eligibility && Array.isArray(data.eligibility)) return data.eligibility.join(' ');
  const firstKey = Object.keys(data)[0];
  if (!firstKey) return 'Request failed.';
  const val = data[firstKey];
  return `${firstKey}: ${Array.isArray(val) ? val.join(', ') : JSON.stringify(val)}`;
};

export default api;
