import { themeFor, ambienceFor } from '../constants/icons';

/** Сервер віддає UTC. Якщо в рядку немає «Z»/зсуву, браузер вважав би час локальним — додаємо «Z». */
export function parseUtc(value) {
  if (!value) return new Date(NaN);
  const s = String(value);
  return new Date(/(Z|[+-]\d{2}:?\d{2})$/i.test(s) ? s : `${s}Z`);
}

export const readMinutes = (seconds) => Math.max(1, Math.ceil((seconds || 0) / 60)); // так само, як на сервері

/** Картка з POST /api/sessions → форма, яку очікують екрани. */
export function adaptCard(item) {
  return {
    id: item.itemId,
    title: item.title,
    author: item.author,
    genre: item.genre,
    place: item.setting || item.author,
    tag: item.primaryTag || null,
    tags: item.tags || [],
    iconKey: item.iconKey,
    theme: themeFor(item.iconKey),
    ambience: ambienceFor(item.iconKey),
    minutes: item.readingMinutes,
    music: item.music || null,
  };
}

/** Додає до картки текст із GET /api/sessions/{id}/items/{itemId}. */
export function adaptReader(card, reader) {
  return {
    ...card,
    title: reader.title || card.title,
    author: reader.author || card.author,
    place: reader.setting || reader.author || card.place,
    format: reader.format,          // "prose" | "verse"
    blocks: reader.blocks || [],
    wordCount: reader.wordCount,
    minutes: reader.readingMinutes,
    sourceUrl: reader.sourceUrl,
    music: reader.music || card.music || null,
  };
}

/**
 * GET /api/history → масив сесій у хронологічному порядку (як очікують HistoryScreen/ProfileScreen).
 * Сервер віддає `sessions` від нових до старих, а `series` — від старих до нових; обидва з тих самих рядків.
 */
export function adaptHistory(dto) {
  const series = dto?.series || [];
  const chronological = [...(dto?.sessions || [])].reverse();
  return chronological.map((s, i) => ({
    id: s.id,
    date: parseUtc(s.dateUtc).toISOString(),
    textTitle: s.title,
    author: s.author,
    minutes: s.readMinutes,
    outcome: s.outcome,
    before: series[i]?.before || { anxiety: 0, sadness: 0, fatigue: 0, energy: 0 },
    after: series[i]?.after || { anxiety: 0, sadness: 0, fatigue: 0, energy: 0 },
  }));
}
