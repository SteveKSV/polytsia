import { parseUtc, readMinutes, adaptCard, adaptReader, adaptHistory } from './adapters';
import { SESSION_STARTED, READER_PROSE, HISTORY } from '../testUtils';

test('parseUtc: дата без «Z» (так віддає SQL Server) трактується як UTC, а не локальний час', () => {
  expect(parseUtc('2026-10-09T21:30:00').toISOString()).toBe('2026-10-09T21:30:00.000Z');
  expect(parseUtc('2026-10-09T21:30:00Z').toISOString()).toBe('2026-10-09T21:30:00.000Z');
  expect(parseUtc('2026-10-09T21:30:00+02:00').toISOString()).toBe('2026-10-09T19:30:00.000Z');
  expect(Number.isNaN(parseUtc(null).getTime())).toBe(true);
});

test('readMinutes збігається з сервером: округлення вгору, мінімум 1', () => {
  expect([0, 5, 60, 61, 125].map(readMinutes)).toEqual([1, 1, 1, 2, 3]);
});

test('adaptCard: місце = setting або автор; тема з iconKey; невідома іконка → «book»', () => {
  const [a, b, c] = SESSION_STARTED().items.map(adaptCard);
  expect(a).toMatchObject({ id: 'i1', place: 'Іван Нечуй-Левицький', tag: 'сад', theme: 'garden', minutes: 5 });
  expect(a.music.audioUrl).toMatch(/^https:\/\/archive\.org\/download\//);
  expect(b).toMatchObject({ place: 'Кімната на другому поверсі', theme: 'window', music: null });
  expect(c).toMatchObject({ theme: 'book', tag: null, ambience: 'quiet' });
});

test('adaptReader додає блоки та формат до картки', () => {
  const t = adaptReader(adaptCard(SESSION_STARTED().items[0]), READER_PROSE);
  expect(t).toMatchObject({ format: 'prose', blocks: ['— Добрий день, Мотре!', 'Другий абзац тексту.'], sourceUrl: expect.stringContaining('osvita.ua') });
  expect(t.music.title).toMatch(/Nocturne/);
});

test('adaptHistory: сесії у хронологічному порядку, настрій «до/після» з відповідної точки series', () => {
  const s = adaptHistory(HISTORY);
  expect(s.map((x) => x.textTitle)).toEqual(['Тиша перед сном', 'Ранок біля вікна']);
  expect(s[1].before.anxiety).toBe(5);
  expect(s[1].after.anxiety).toBe(7);
  expect(s[0].after.anxiety).toBe(5);
  expect(s[1].date).toBe('2026-10-09T21:30:00.000Z');
  expect(adaptHistory({ sessions: [], series: [] })).toEqual([]);
});
