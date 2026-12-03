import React, { useState } from 'react';
import { AuthScreen, authFieldStyle } from './AuthScreen';

export function LoginScreen({ onLogin, onSwitchToRegister, notice }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [remember, setRemember] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    if (!email.trim() || !password) {
      setError('Введіть email і пароль.');
      return;
    }
    setBusy(true);
    try {
      await onLogin({ email: email.trim(), password, remember });
    } catch (err) {
      // 401 від /login — це завжди «невірні дані» (або блокування, його текст приходить з сервера)
      setError(err.status === 401 && !/спроб/i.test(err.message) ? 'Невірний email або пароль.' : err.message);
      setBusy(false);
    }
  }

  return (
    <AuthScreen
      title="Ласкаво просимо назад"
      subtitle="Увійдіть, щоб продовжити свій шлях до спокою й самопізнання."
      buttonLabel="Увійти"
      secondaryText="Ще немає акаунта?"
      secondaryActionLabel="Створити обліковий запис"
      onSubmit={handleSubmit}
      onSecondaryAction={onSwitchToRegister}
      error={error || notice}
      busy={busy}
    >
      <label className="field-group">
        <span className="field-label">Email</span>
        <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" style={authFieldStyle} />
      </label>

      <label className="field-group">
        <span className="field-label">Пароль</span>
        <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} style={authFieldStyle} />
      </label>

      <div className="field-row space-between">
        <label className="checkbox-row">
          <input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
          <span>Запам’ятати мене</span>
        </label>
        <button type="button" className="link-button muted-link">Забули пароль?</button>
      </div>
    </AuthScreen>
  );
}
