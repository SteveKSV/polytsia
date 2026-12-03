import { COLORS } from './colors';

export const THEME_META = {
  rain: { label: "дощ", accent: COLORS.sage },
  window: { label: "вікно", accent: COLORS.amber },
  garden: { label: "сад", accent: COLORS.sage },
  river: { label: "ріка", accent: COLORS.sage },
  city: { label: "місто", accent: COLORS.rust },
  snow: { label: "сніг", accent: COLORS.paper },
  field: { label: "поле", accent: COLORS.amber },
  quiet: { label: "тиша", accent: COLORS.inkSoft },
  forest: { label: "ліс", accent: COLORS.sage },
  mountains: { label: "гори", accent: COLORS.inkSoft },
  home: { label: "дім", accent: COLORS.rust },
  heart: { label: "серце", accent: COLORS.rust },
  book: { label: "текст", accent: COLORS.amber },
};

export const MOOD_METRICS = [
  { key: "anxiety", label: "Тривога", positive: "down" },
  { key: "sadness", label: "Смуток", positive: "down" },
  { key: "fatigue", label: "Втома", positive: "down" },
  { key: "energy", label: "Енергія", positive: "up" },
];