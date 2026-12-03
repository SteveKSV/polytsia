import { API_BASE } from './config';
import { tokenStore } from './tokens';
import { ApiError, describeError } from './errors';

let onUnauthorized = null;
/** App реєструє обробник: коли токен недійсний і оновити його не вдалося — повертаємо на екран входу. */
export function setUnauthorizedHandler(fn) {
  onUnauthorized = fn;
}

let refreshPromise = null;

async function readBody(res) {
  const text = await res.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch (e) {
    return null;
  }
}

async function refreshTokens() {
  const tokens = tokenStore.get();
  if (!tokens?.refreshToken) return false;

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE}/api/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refreshToken: tokens.refreshToken }),
        });
        if (!res.ok) return false;
        const data = await readBody(res);
        if (!data?.accessToken || !data?.refreshToken) return false;
        tokenStore.update({ accessToken: data.accessToken, refreshToken: data.refreshToken });
        return true;
      } catch (e) {
        return false;
      } finally {
        refreshPromise = null; // один refresh на всі паралельні запити
      }
    })();
  }
  return refreshPromise;
}

/**
 * Запит до API. auth=false — для register/login. Повертає розібране JSON (або null для 204/порожньої відповіді).
 * Кидає ApiError з готовим для користувача повідомленням.
 */
export async function apiFetch(path, { method = 'GET', body, auth = true } = {}) {
  const send = () => {
    const headers = { Accept: 'application/json' };
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    const tokens = tokenStore.get();
    if (auth && tokens?.accessToken) headers.Authorization = `Bearer ${tokens.accessToken}`;
    return fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  };

  let res;
  try {
    res = await send();
  } catch (e) {
    throw new ApiError(0, describeError(0));
  }

  // Access-токен міг закінчитися: один раз оновлюємо і повторюємо запит.
  if (res.status === 401 && auth && tokenStore.get()?.refreshToken) {
    if (await refreshTokens()) {
      try {
        res = await send();
      } catch (e) {
        throw new ApiError(0, describeError(0));
      }
    }
  }

  const data = await readBody(res);
  if (res.ok) return data;

  if (res.status === 401 && auth && onUnauthorized) onUnauthorized();
  throw new ApiError(res.status, describeError(res.status, data), data);
}
