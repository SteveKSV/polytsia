import * as api from './index';
import { ApiError } from './errors';
import { installFetch, res, TOKENS, ME, SESSION_STARTED } from '../testUtils';

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
});

test('login зберігає токени; «не запам’ятовувати» → sessionStorage', async () => {
  installFetch({ 'POST /api/auth/login': () => res(200, TOKENS) });
  await api.login({ email: 'a@b.c', password: 'x', remember: false });
  expect(JSON.parse(sessionStorage.getItem('polychka-auth'))).toEqual({ accessToken: 'tok-a', refreshToken: 'tok-r' });
  expect(localStorage.getItem('polychka-auth')).toBeNull();
});

test('запити з токеном: Authorization: Bearer; логін/реєстрація — без нього', async () => {
  const calls = installFetch({ 'POST /api/auth/login': () => res(200, TOKENS), 'GET /api/me': () => res(200, ME) });
  await api.login({ email: 'a@b.c', password: 'x' });
  await api.getMe();
  expect(calls[0].headers.Authorization).toBeUndefined();
  expect(calls[1].headers.Authorization).toBe('Bearer tok-a');
});

test('401 → один refresh → повтор запиту з новим токеном', async () => {
  localStorage.setItem('polychka-auth', JSON.stringify({ accessToken: 'old', refreshToken: 'tok-r' }));
  let meCalls = 0;
  const calls = installFetch({
    'GET /api/me': (c) => (++meCalls === 1 ? res(401, null) : res(200, ME)),
    'POST /api/auth/refresh': () => res(200, { accessToken: 'new', refreshToken: 'new-r', expiresIn: 3600 }),
  });
  const me = await api.getMe();
  expect(me.email).toBe(ME.email);
  expect(calls.map((c) => `${c.method} ${c.path}`)).toEqual(['GET /api/me', 'POST /api/auth/refresh', 'GET /api/me']);
  expect(calls[2].headers.Authorization).toBe('Bearer new');
  expect(calls[1].body).toEqual({ refreshToken: 'tok-r' });
  expect(JSON.parse(localStorage.getItem('polychka-auth'))).toEqual({ accessToken: 'new', refreshToken: 'new-r' });
});

test('паралельні запити з простроченим токеном роблять ОДИН refresh', async () => {
  localStorage.setItem('polychka-auth', JSON.stringify({ accessToken: 'old', refreshToken: 'tok-r' }));
  const calls = installFetch({
    'GET /api/me': (c) => (c.headers.Authorization === 'Bearer old' ? res(401, null) : res(200, ME)),
    'GET /api/history': (c) => (c.headers.Authorization === 'Bearer old' ? res(401, null) : res(200, { totalSessions: 0, sessions: [], series: [] })),
    'POST /api/auth/refresh': () => res(200, { accessToken: 'new', refreshToken: 'new-r' }),
  });
  await Promise.all([api.getMe(), api.getHistory()]);
  expect(calls.filter((c) => c.path === '/api/auth/refresh')).toHaveLength(1);
});

test('refresh не вдався → викликається обробник «вийти», помилка 401', async () => {
  localStorage.setItem('polychka-auth', JSON.stringify({ accessToken: 'old', refreshToken: 'bad' }));
  installFetch({ 'GET /api/me': () => res(401, null), 'POST /api/auth/refresh': () => res(401, null) });
  const handler = jest.fn();
  api.setUnauthorizedHandler(handler);
  await expect(api.getMe()).rejects.toMatchObject({ status: 401 });
  expect(handler).toHaveBeenCalledTimes(1);
  api.setUnauthorizedHandler(null);
});

test('помилки реєстрації Identity перекладаються українською', async () => {
  installFetch({
    'POST /api/auth/register': () => res(400, { title: 'One or more validation errors occurred.', status: 400,
      errors: { PasswordTooShort: ['…'], PasswordRequiresDigit: ['…'] } }),
  });
  await expect(api.register({ email: 'a@b.c', password: 'abc' })).rejects.toMatchObject({
    status: 400, message: expect.stringContaining('щонайменше 8 символів'),
  });
  installFetch({ 'POST /api/auth/register': () => res(400, { errors: { DuplicateUserName: ['x'] } }) });
  await expect(api.register({ email: 'a@b.c', password: 'abcdefg1' })).rejects.toMatchObject({ message: 'Цей email уже зареєстровано.' });
});

test('мережева помилка → ApiError зі status 0; 429 і { error } з контролерів', async () => {
  global.fetch = jest.fn(() => Promise.reject(new TypeError('Failed to fetch')));
  await expect(api.getMe()).rejects.toBeInstanceOf(ApiError);
  await expect(api.getMe()).rejects.toMatchObject({ status: 0, message: expect.stringContaining('зʼєднатися') });

  installFetch({ 'POST /api/sessions': () => res(429, null) });
  await expect(api.startSession({ anxiety: 1, sadness: 1, fatigue: 1, energy: 1 })).rejects.toMatchObject({ status: 429 });
  installFetch({ 'POST /api/sessions': () => res(404, { error: 'Немає доступних текстів.' }) });
  await expect(api.startSession({ anxiety: 1, sadness: 1, fatigue: 1, energy: 1 })).rejects.toMatchObject({ message: 'Немає доступних текстів.' });
});

test('startSession/completeSession надсилають рівно ті поля, які очікує бекенд', async () => {
  localStorage.setItem('polychka-auth', JSON.stringify({ accessToken: 'tok-a', refreshToken: 'tok-r' }));
  const calls = installFetch({
    'POST /api/sessions': () => res(200, SESSION_STARTED()),
    'POST /api/sessions/s1/complete': () => res(200, { ok: true }),
    'DELETE /api/history': () => res(204, null),
  });
  await api.startSession({ anxiety: 7, sadness: 5, fatigue: 5, energy: 5, extra: 'ігнорується' });
  await api.completeSession('s1', { itemId: 'i1', readSeconds: 12.4, after: { anxiety: 1, sadness: 2, fatigue: 3, energy: 4, x: 1 } });
  await api.clearHistory();
  expect(calls[0].body).toEqual({ anxiety: 7, sadness: 5, fatigue: 5, energy: 5 });
  expect(calls[1].body).toEqual({ itemId: 'i1', readSeconds: 12, after: { anxiety: 1, sadness: 2, fatigue: 3, energy: 4 } });
  expect(calls[2]).toMatchObject({ method: 'DELETE', path: '/api/history' });
});
