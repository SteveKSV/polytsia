// Токени доступу. «Запам'ятати мене» → localStorage (переживає закриття браузера), інакше → sessionStorage (лише поточна вкладка).
const KEY = 'polychka-auth';

function read(storage) {
  try {
    const raw = storage.getItem(KEY);
    return raw ? JSON.parse(raw) : null;
  } catch (e) {
    return null;
  }
}

export const tokenStore = {
  get() {
    return read(sessionStorage) || read(localStorage);
  },

  set(tokens, remember = true) {
    this.clear();
    try {
      (remember ? localStorage : sessionStorage).setItem(KEY, JSON.stringify(tokens));
    } catch (e) {
      /* сховище недоступне — працюємо без збереження */
    }
  },

  /** Оновлення після refresh — лишаємо у тому ж сховищі, де токени вже були. */
  update(tokens) {
    const storage = read(sessionStorage) ? sessionStorage : localStorage;
    try {
      storage.setItem(KEY, JSON.stringify(tokens));
    } catch (e) {
      /* ignore */
    }
  },

  clear() {
    try { sessionStorage.removeItem(KEY); } catch (e) { /* ignore */ }
    try { localStorage.removeItem(KEY); } catch (e) { /* ignore */ }
  },
};
