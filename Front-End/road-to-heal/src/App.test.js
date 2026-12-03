import React from 'react';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from './App';
import { installFetch, res, MOOD, MUSIC, SESSION_STARTED, READER_PROSE, RESULT, HISTORY, ME, TOKENS, SUPPORT } from './testUtils';

const audios = [];
beforeAll(() => {
  window.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
  global.Audio = class {
    constructor() {
      this.play = jest.fn(() => Promise.resolve());
      this.pause = jest.fn();
      this.load = jest.fn();
      this.removeAttribute = jest.fn();
      this.addEventListener = jest.fn();
      this.removeEventListener = jest.fn();
      audios.push(this);
    }
  };
});

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  audios.length = 0;
});

const baseRoutes = (over = {}) => ({
  'POST /api/auth/login': () => res(200, TOKENS),
  'GET /api/me': () => res(200, ME),
  'PUT /api/me': () => res(200, ME),
  'POST /api/sessions': () => res(200, SESSION_STARTED()),
  'GET /api/sessions/s1/items/i1': () => res(200, READER_PROSE),
  'POST /api/sessions/s1/complete': (c) => res(200, RESULT(MOOD(7, 5, 5, 5), c.body.after, 'Worse', SUPPORT)),
  'GET /api/history': () => res(200, HISTORY),
  'DELETE /api/history': () => res(204, null),
  ...over,
});

async function logIn() {
  render(<App />);
  await screen.findByText('Ласкаво просимо назад');
  await userEvent.type(screen.getByPlaceholderText('you@example.com'), 'olena@example.com');
  await userEvent.type(document.querySelector('input[type="password"]'), 'Secret123');
  await userEvent.click(screen.getByRole('button', { name: 'Увійти' }));
  await screen.findByText('Як ти почуваєшся зараз?');
}

test('невірний пароль → зрозуміле повідомлення, лишаємось на екрані входу', async () => {
  installFetch(baseRoutes({ 'POST /api/auth/login': () => res(401, { title: 'Unauthorized', status: 401, detail: 'Failed' }) }));
  render(<App />);
  await screen.findByText('Ласкаво просимо назад');
  await userEvent.type(screen.getByPlaceholderText('you@example.com'), 'a@b.c');
  await userEvent.type(document.querySelector('input[type="password"]'), 'wrong');
  await userEvent.click(screen.getByRole('button', { name: 'Увійти' }));
  expect(await screen.findByText('Невірний email або пароль.')).toBeInTheDocument();
  expect(localStorage.getItem('polychka-auth')).toBeNull();
});

test('повний сценарій: вхід → повзунки → 3 картки → читалка з музикою → результат → історія → очищення', async () => {
  const calls = installFetch(baseRoutes());
  await logIn();

  // токен збережено й підставляється в запити
  expect(JSON.parse(localStorage.getItem('polychka-auth')).accessToken).toBe('tok-a');
  expect(calls.find((c) => c.path === '/api/me').headers.Authorization).toBe('Bearer tok-a');

  // 1. повзунки → «Підібрати текст»
  fireEvent.change(screen.getByLabelText('Тривога'), { target: { value: '7' } });
  await userEvent.click(screen.getByRole('button', { name: 'Підібрати текст' }));
  await screen.findByText('Ми підібрали три тексти');
  expect(calls.find((c) => c.path === '/api/sessions' && c.method === 'POST').body).toEqual(MOOD(7, 5, 5, 5));

  // 2. картки з даних бекенду
  expect(screen.getByText("Кайдашева сім'я")).toBeInTheDocument();
  expect(screen.getByText('Іван Нечуй-Левицький · сад · 5 хв')).toBeInTheDocument();
  expect(screen.getByText('Кімната на другому поверсі · вікно · 1 хв')).toBeInTheDocument();
  expect(screen.getByText('Автор · текст · 3 хв')).toBeInTheDocument(); // невідома іконка → «book»

  // 3. читалка: абзаци з API, посилання на джерело, подяка за музику
  await userEvent.click(screen.getByText("Кайдашева сім'я"));
  await screen.findByText('Другий абзац тексту.');
  expect(calls.some((c) => c.method === 'GET' && c.path === '/api/sessions/s1/items/i1')).toBe(true);
  expect(screen.getByText('— Добрий день, Мотре!')).toBeInTheDocument();
  expect(screen.getByText('джерело тексту')).toHaveAttribute('href', 'https://osvita.ua/school/literature/n/63590/');
  expect(screen.getByText(/♪ Nocturne Op. 9 No. 2 in E-flat major — Frédéric Chopin · CC0 1.0/)).toBeInTheDocument();
  expect(audios).toHaveLength(0); // звук не грає, поки користувач не ввімкне

  // 4. «Увімкнути звук» → прямий mp3 з archive.org
  await userEvent.click(screen.getByRole('button', { name: /Увімкнути звук/ }));
  await waitFor(() => expect(audios).toHaveLength(1));
  expect(audios[0].src).toBe(MUSIC.audioUrl);
  expect(audios[0].loop).toBe(true);
  expect(audios[0].play).toHaveBeenCalled();

  // 5. «Завершити читання» → оцінка «після»
  await userEvent.click(screen.getByRole('button', { name: 'Завершити читання' }));
  await screen.findByText('А як ти почуваєшся тепер?');
  expect(audios[0].pause).toHaveBeenCalled(); // звук зупинено
  expect(screen.getByText(/Ти читав\(ла\) «Кайдашева сім'я» 1 хв/)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Тривога'), { target: { value: '9' } });
  await userEvent.click(screen.getByRole('button', { name: 'Зберегти результат' }));

  // 6. результат від сервера: зміни, примітка, блок підтримки
  await screen.findByText('Твоя оцінка стану змінилася');
  const complete = calls.find((c) => c.path === '/api/sessions/s1/complete');
  expect(complete.body).toEqual({ itemId: 'i1', readSeconds: 0, after: MOOD(9, 5, 5, 5) });
  expect(screen.getByText('7 → 9 (+2)')).toBeInTheDocument();
  expect(screen.getByText(/Іноді після читання/)).toBeInTheDocument();
  expect(screen.getByText('Lifeline Ukraine')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: '7333' })).toHaveAttribute('href', 'tel:7333');

  // 7. «Історія»
  await userEvent.click(screen.getByRole('button', { name: 'Історія читань' }));
  await screen.findByText('Усього сесій: 2');
  expect(calls.some((c) => c.method === 'GET' && c.path === '/api/history' && c.search === '?take=100')).toBe(true);
  expect(screen.getByText('Ранок біля вікна')).toBeInTheDocument();
  expect(screen.getByText('Тиша перед сном')).toBeInTheDocument();
  expect(screen.getByText('5.0 → 6.0')).toBeInTheDocument(); // середнє «до» → «після» для тривоги (5,5 → 5,7)

  // 8. «Очистити історію»
  await userEvent.click(screen.getByText(/Очистити історію/));
  await userEvent.click(screen.getByRole('button', { name: 'Так' }));
  await screen.findByText('Ще немає жодного запису — почни з першого читання.');
  expect(calls.some((c) => c.method === 'DELETE' && c.path === '/api/history')).toBe(true);
});

test('«Читати ще» починає нову перевірку зі стану «після»', async () => {
  installFetch(baseRoutes({ 'POST /api/sessions/s1/complete': (c) => res(200, RESULT(MOOD(5, 5, 5, 5), MOOD(3, 4, 5, 6), 'Improved')) }));
  await logIn();
  await userEvent.click(screen.getByRole('button', { name: 'Підібрати текст' }));
  await userEvent.click(await screen.findByText("Кайдашева сім'я"));
  await userEvent.click(await screen.findByRole('button', { name: 'Завершити читання' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Зберегти результат' }));
  await screen.findByText('Твоя оцінка стану змінилася');
  expect(screen.queryByText(/Іноді після читання/)).not.toBeInTheDocument(); // покращення — без примітки
  await userEvent.click(screen.getByRole('button', { name: 'Читати ще' }));
  await screen.findByText('Як ти почуваєшся зараз?');
  expect(screen.getByLabelText('Тривога')).toHaveValue('3');
  expect(screen.getByLabelText('Енергія')).toHaveValue('6');
});

test('блок підтримки показується на екрані підбору, якщо бекенд його повернув', async () => {
  installFetch(baseRoutes({ 'POST /api/sessions': () => res(200, SESSION_STARTED(SUPPORT)) }));
  await logIn();
  await userEvent.click(screen.getByRole('button', { name: 'Підібрати текст' }));
  await screen.findByText('Ми підібрали три тексти');
  expect(screen.getByText(/ти не мусиш справлятися сам\(а\)/)).toBeInTheDocument();
  expect(screen.getByRole('link', { name: '7333' })).toBeInTheDocument();
});

test('помилка підбору (429) показується над кнопкою, повзунки не втрачаються', async () => {
  installFetch(baseRoutes({ 'POST /api/sessions': () => res(429, null) }));
  await logIn();
  fireEvent.change(screen.getByLabelText('Смуток'), { target: { value: '8' } });
  await userEvent.click(screen.getByRole('button', { name: 'Підібрати текст' }));
  expect(await screen.findByText(/Забагато запитів/)).toBeInTheDocument();
  expect(screen.getByLabelText('Смуток')).toHaveValue('8');
  expect(screen.getByRole('button', { name: 'Підібрати текст' })).toBeEnabled();
});

test('музика не відтворилась → повідомлення, читати можна далі', async () => {
  installFetch(baseRoutes());
  await logIn();
  await userEvent.click(screen.getByRole('button', { name: 'Підібрати текст' }));
  await userEvent.click(await screen.findByText("Кайдашева сім'я"));
  await screen.findByText('Другий абзац тексту.');
  global.Audio = class {
    constructor() {
      this.play = jest.fn(() => Promise.reject(Object.assign(new Error('blocked'), { name: 'NotAllowedError' })));
      this.pause = jest.fn(); this.load = jest.fn(); this.removeAttribute = jest.fn();
      this.addEventListener = jest.fn(); this.removeEventListener = jest.fn();
    }
  };
  await userEvent.click(screen.getByRole('button', { name: /Увімкнути звук/ }));
  expect(await screen.findByText(/Не вдалося відтворити звук/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /Увімкнути звук/ })).toBeInTheDocument(); // перемикач повернувся в «вимкнено»
  expect(screen.getByText('Другий абзац тексту.')).toBeInTheDocument();
});

test('вірш: один блок із переносами рядків (pre-line)', async () => {
  const poem = { ...READER_PROSE, itemId: 'i2', title: 'Contra spem spero!', format: 'verse', music: null,
    blocks: ['Ні, я хочу крізь сльози сміятись,\nСеред лиха співати пісні'] };
  installFetch(baseRoutes({ 'GET /api/sessions/s1/items/i2': () => res(200, poem) }));
  await logIn();
  await userEvent.click(screen.getByRole('button', { name: 'Підібрати текст' }));
  await userEvent.click(await screen.findByText('Contra spem spero!'));
  const p = await screen.findByText(/Ні, я хочу крізь сльози сміятись/);
  expect(p).toHaveStyle({ whiteSpace: 'pre-line' });
  expect(screen.queryByText(/♪/)).not.toBeInTheDocument(); // без музики — без подяки
});

test('збережений вхід: одразу екран повзунків; прострочений токен → екран входу з поясненням', async () => {
  localStorage.setItem('polychka-auth', JSON.stringify({ accessToken: 'tok-a', refreshToken: 'tok-r' }));
  installFetch(baseRoutes());
  const { unmount } = render(<App />);
  await screen.findByText('Як ти почуваєшся зараз?');
  unmount();

  localStorage.setItem('polychka-auth', JSON.stringify({ accessToken: 'dead', refreshToken: 'dead' }));
  installFetch(baseRoutes({ 'GET /api/me': () => res(401, null), 'POST /api/auth/refresh': () => res(401, null) }));
  render(<App />);
  await screen.findByText('Ласкаво просимо назад');
  expect(localStorage.getItem('polychka-auth')).toBeNull();
});

test('«Вийти» очищає токени й повертає на вхід', async () => {
  installFetch(baseRoutes());
  await logIn();
  await userEvent.click(screen.getByRole('button', { name: 'Вийти з акаунта' }));
  await screen.findByText('Ласкаво просимо назад');
  expect(localStorage.getItem('polychka-auth')).toBeNull();
});

test('реєстрація: перевірка пароля на клієнті, потім register → login → ім’я в профіль', async () => {
  const calls = installFetch(baseRoutes({ 'POST /api/auth/register': () => res(200, null) }));
  render(<App />);
  await screen.findByText('Ласкаво просимо назад');
  await userEvent.click(screen.getByText('Створити обліковий запис'));
  await screen.findByText('Створіть акаунт');
  await userEvent.type(screen.getByPlaceholderText('Як до вас звертатися'), 'Олена');
  await userEvent.type(screen.getByPlaceholderText('you@example.com'), 'olena@example.com');
  await userEvent.type(screen.getByPlaceholderText(/Щонайменше 8 символів/), 'short');
  await userEvent.click(screen.getByRole('button', { name: 'Зареєструватися' }));
  expect(await screen.findByText(/щонайменше 8 символів/)).toBeInTheDocument();
  expect(calls.some((c) => c.path === '/api/auth/register')).toBe(false); // на сервер не пішло

  await userEvent.clear(screen.getByPlaceholderText(/Щонайменше 8 символів/));
  await userEvent.type(screen.getByPlaceholderText(/Щонайменше 8 символів/), 'Secret123');
  await userEvent.type(screen.getByPlaceholderText('Повторіть пароль'), 'Other123');
  await userEvent.click(screen.getByRole('button', { name: 'Зареєструватися' }));
  expect(await screen.findByText('Паролі не збігаються.')).toBeInTheDocument();

  await userEvent.clear(screen.getByPlaceholderText('Повторіть пароль'));
  await userEvent.type(screen.getByPlaceholderText('Повторіть пароль'), 'Secret123');
  await userEvent.click(screen.getByRole('button', { name: 'Зареєструватися' }));
  await screen.findByText('Як ти почуваєшся зараз?');
  expect(calls.filter((c) => c.method !== 'GET').map((c) => `${c.method} ${c.path}`)).toEqual(['POST /api/auth/register', 'POST /api/auth/login', 'PUT /api/me']);
  expect(calls.find((c) => c.path === '/api/auth/register').body).toEqual({ email: 'olena@example.com', password: 'Secret123' });
  expect(calls.find((c) => c.method === 'PUT').body).toEqual({ displayName: 'Олена' });
});

test('розмір шрифту зберігається в профілі (0/1/2)', async () => {
  const calls = installFetch(baseRoutes());
  await logIn();
  await userEvent.click(screen.getByRole('button', { name: 'Підібрати текст' }));
  await userEvent.click(await screen.findByText("Кайдашева сім'я"));
  await screen.findByText('Другий абзац тексту.');
  await userEvent.click(screen.getByRole('button', { name: 'Розмір шрифту 1.2' }));
  await waitFor(() => expect(calls.some((c) => c.method === 'PUT' && c.path === '/api/me' && c.body.readerFontSize === 2)).toBe(true));
  expect(within(document.body).getByText('Другий абзац тексту.')).toHaveStyle({ fontSize: `${17 * 1.2}px` });
});
