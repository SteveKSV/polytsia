// Адреса бекенду. Задається у .env (REACT_APP_API_URL), типово — локальний запуск `dotnet run` (порт 5080).
export const API_BASE = (process.env.REACT_APP_API_URL || 'http://localhost:5080').replace(/\/+$/, '');
