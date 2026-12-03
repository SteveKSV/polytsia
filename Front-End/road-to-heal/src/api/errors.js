export class ApiError extends Error {
  constructor(status, message, details) {
    super(message);
    this.name = 'ApiError';
    this.status = status; // 0 — немає зв'язку з сервером
    this.details = details;
  }
}

// Коди помилок ASP.NET Identity → зрозумілі повідомлення.
const IDENTITY_MESSAGES = {
  DuplicateUserName: 'Цей email уже зареєстровано.',
  DuplicateEmail: 'Цей email уже зареєстровано.',
  InvalidEmail: 'Вкажіть коректний email.',
  InvalidUserName: 'Вкажіть коректний email.',
  PasswordTooShort: 'Пароль закороткий: потрібно щонайменше 8 символів.',
  PasswordRequiresDigit: 'Додайте до пароля хоча б одну цифру.',
  PasswordRequiresLower: 'Додайте до пароля хоча б одну маленьку літеру.',
  PasswordRequiresUpper: 'Додайте до пароля хоча б одну велику літеру.',
  PasswordRequiresNonAlphanumeric: 'Додайте до пароля спеціальний символ.',
  PasswordRequiresUniqueChars: 'У паролі має бути більше різних символів.',
};

const STATUS_MESSAGES = {
  0: 'Не вдалося зʼєднатися із сервером. Перевірте інтернет і спробуйте ще раз.',
  401: 'Потрібно увійти в акаунт.',
  403: 'Недостатньо прав для цієї дії.',
  404: 'Нічого не знайдено.',
  409: 'Ця дія вже виконана.',
  429: 'Забагато запитів. Зачекайте хвилину й спробуйте ще раз.',
  500: 'На сервері сталася помилка. Спробуйте пізніше.',
};

/** Перетворює відповідь сервера на текст для користувача. */
export function describeError(status, data) {
  if (data && typeof data.error === 'string') return data.error; // { error: "..." } з наших контролерів

  if (data && data.errors && typeof data.errors === 'object') {
    // ProblemDetails з валідацією: { errors: { PasswordTooShort: [...], Anxiety: [...] } }
    const messages = Object.keys(data.errors).map((code) => IDENTITY_MESSAGES[code] || null).filter(Boolean);
    if (messages.length) return [...new Set(messages)].join(' ');
    if (status === 400) return 'Перевірте введені дані й спробуйте ще раз.';
  }

  if (status === 401 && data && data.detail === 'LockedOut') return 'Забагато невдалих спроб. Спробуйте пізніше.';
  return STATUS_MESSAGES[status] || (status >= 500 ? STATUS_MESSAGES[500] : 'Сталася помилка. Спробуйте ще раз.');
}
