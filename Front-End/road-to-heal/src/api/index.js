import { apiFetch } from './client';
import { tokenStore } from './tokens';

export { setUnauthorizedHandler } from './client';
export { ApiError } from './errors';
export { tokenStore };

// Бекенд очікує рівно чотири цілі числа 0..10.
const moodBody = (m) => ({
  anxiety: Math.round(m.anxiety),
  sadness: Math.round(m.sadness),
  fatigue: Math.round(m.fatigue),
  energy: Math.round(m.energy),
});

// ── акаунт ──
export async function register({ email, password }) {
  await apiFetch('/api/auth/register', { method: 'POST', body: { email, password }, auth: false });
}

export async function login({ email, password, remember = true }) {
  const data = await apiFetch('/api/auth/login', { method: 'POST', body: { email, password }, auth: false });
  tokenStore.set({ accessToken: data.accessToken, refreshToken: data.refreshToken }, remember);
}

export function logout() {
  tokenStore.clear();
}

export const getMe = () => apiFetch('/api/me');
export const updateMe = (patch) => apiFetch('/api/me', { method: 'PUT', body: patch });

// ── сесія читання ──
export const startSession = (mood) => apiFetch('/api/sessions', { method: 'POST', body: moodBody(mood) });

export const getReader = (sessionId, itemId) => apiFetch(`/api/sessions/${sessionId}/items/${itemId}`);

export const completeSession = (sessionId, { itemId, readSeconds, after }) =>
  apiFetch(`/api/sessions/${sessionId}/complete`, {
    method: 'POST',
    body: { itemId, readSeconds: Math.max(0, Math.round(readSeconds)), after: moodBody(after) },
  });

// ── історія ──
export const getHistory = (take = 100) => apiFetch(`/api/history?take=${take}`);
export const clearHistory = () => apiFetch('/api/history', { method: 'DELETE' });
