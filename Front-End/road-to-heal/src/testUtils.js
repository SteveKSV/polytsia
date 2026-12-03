// Допоміжне для тестів: імітація fetch з відповідями у форматі нашого бекенду (ReadToHeal.Api).
export function res(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => (body === undefined || body === null ? '' : JSON.stringify(body)),
  };
}

/** routes: { 'METHOD /path': (init, url) => res(...) }. Запити без маршруту → 404. Усі виклики лежать у calls. */
export function installFetch(routes) {
  const calls = [];
  global.fetch = jest.fn(async (url, init = {}) => {
    const u = new URL(url);
    const method = (init.method || 'GET').toUpperCase();
    const call = {
      method,
      path: u.pathname,
      search: u.search,
      headers: init.headers || {},
      body: init.body ? JSON.parse(init.body) : undefined,
    };
    calls.push(call);
    const handler = routes[`${method} ${u.pathname}`];
    return handler ? handler(call) : res(404, { error: 'not found' });
  });
  return calls;
}

export const MOOD = (a, s, f, e) => ({ anxiety: a, sadness: s, fatigue: f, energy: e });

export const MUSIC = {
  id: 7, title: 'Nocturne Op. 9 No. 2 in E-flat major', artist: 'Frédéric Chopin', category: 'Comfort', durationSeconds: null,
  audioUrl: 'https://archive.org/download/musopen-chopin/Nocturne%20Op.%209%20no.%202%20in%20E%20flat%20major.mp3',
  mimeType: 'audio/mpeg', license: 'CC0 1.0', licenseUrl: 'http://creativecommons.org/publicdomain/zero/1.0/',
  attribution: 'F. Chopin — запис Musopen, CC0 1.0', sourceUrl: 'https://archive.org/details/musopen-chopin',
};

export const SESSION_STARTED = (support = null) => ({
  sessionId: 's1',
  support,
  items: [
    { itemId: 'i1', title: "Кайдашева сім'я", author: 'Іван Нечуй-Левицький', genre: 'повість', setting: null, primaryTag: 'сад',
      tags: [{ slug: 'garden', name: 'сад', iconKey: 'garden' }], iconKey: 'garden', readingMinutes: 5, music: MUSIC },
    { itemId: 'i2', title: 'Contra spem spero!', author: 'Леся Українка', genre: 'поезія', setting: 'Кімната на другому поверсі', primaryTag: 'вікно',
      tags: [], iconKey: 'window', readingMinutes: 1, music: null },
    { itemId: 'i3', title: 'Невідомий твір', author: 'Автор', genre: 'оповідання', setting: null, primaryTag: null,
      tags: [], iconKey: 'щось-нове-з-бекенду', readingMinutes: 3, music: null },
  ],
});

export const READER_PROSE = {
  sessionId: 's1', itemId: 'i1', title: "Кайдашева сім'я", author: 'Іван Нечуй-Левицький', setting: null, format: 'prose',
  blocks: ['— Добрий день, Мотре!', 'Другий абзац тексту.'], wordCount: 8, readingMinutes: 5,
  sourceUrl: 'https://osvita.ua/school/literature/n/63590/', music: MUSIC,
};

export const SUPPORT = {
  message: 'Якщо зараз дуже важко — ти не мусиш справлятися сам(а). Можна поговорити з кимось просто зараз:',
  resources: [{ name: 'Lifeline Ukraine', phone: '7333', hours: 'цілодобово' }],
};

export const RESULT = (before, after, outcome = 'Improved', support = null) => ({
  sessionId: 's1', title: "Кайдашева сім'я", readSeconds: 0, readMinutes: 1, before, after, outcome, support,
  changes: ['anxiety', 'sadness', 'fatigue', 'energy'].map((k) => ({ key: k, before: before[k], after: after[k], delta: after[k] - before[k] })),
});

// Історія: sessions — від нових до старих, series — від старих до нових (як віддає бекенд). Дати без «Z», як з SQL Server.
export const HISTORY = {
  totalSessions: 2,
  averages: {},
  series: [
    { index: 1, dateUtc: '2026-09-12T20:00:00', before: MOOD(5, 4, 6, 4), after: MOOD(5, 4, 6, 4) },
    { index: 2, dateUtc: '2026-10-09T21:30:00', before: MOOD(5, 4, 6, 4), after: MOOD(7, 4, 6, 4) },
  ],
  sessions: [
    { id: 'h2', title: 'Ранок біля вікна', author: 'Автор Б', dateUtc: '2026-10-09T21:30:00', readSeconds: 5, readMinutes: 1, outcome: 'Worse' },
    { id: 'h1', title: 'Тиша перед сном', author: 'Автор А', dateUtc: '2026-09-12T20:00:00', readSeconds: 60, readMinutes: 1, outcome: 'Unchanged' },
  ],
};

export const ME = { email: 'olena@example.com', displayName: 'Олена', createdAtUtc: '2026-09-01T10:00:00Z', readerFontSize: 1, soundEnabled: false, totalSessions: 2 };
export const TOKENS = { tokenType: 'Bearer', accessToken: 'tok-a', refreshToken: 'tok-r', expiresIn: 3600 };
