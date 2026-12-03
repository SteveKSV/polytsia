// Ключ іконки з бекенду (Tag.IconKey) → тема малюнка (ThemeArt) і фоновий звук.
const ICON_TO_THEME = {
  window: 'window', sun: 'window', hope: 'window', bird: 'window',
  garden: 'garden', spring: 'garden',
  moon: 'quiet', silence: 'quiet', lonely: 'quiet', candle: 'quiet', loss: 'quiet',
  water: 'river', music: 'river',
  rain: 'rain',
  field: 'field', autumn: 'field', summer: 'field', road: 'field',
  winter: 'snow',
  city: 'city', war: 'city',
  forest: 'forest',
  mountains: 'mountains',
  home: 'home',
  heart: 'heart', mother: 'heart', children: 'heart',
  book: 'book',
};

const ICON_TO_AMBIENCE = {
  rain: 'rain',
  water: 'water',
  forest: 'wind', field: 'wind', mountains: 'wind', autumn: 'wind', winter: 'wind', road: 'wind',
};

export const themeFor = (iconKey) => ICON_TO_THEME[iconKey] || 'book';
export const ambienceFor = (iconKey) => ICON_TO_AMBIENCE[iconKey] || 'quiet';
