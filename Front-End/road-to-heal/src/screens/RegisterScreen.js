import React, { useState } from 'react';
import { AuthScreen, authFieldStyle } from './AuthScreen';

export function RegisterScreen({ onRegister, onSwitchToLogin }) {
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    if (!email.trim()) return setError('Вкажіть email.');
    if (password.length < 8) return setError('Пароль має містити щонайменше 8 символів.');
    if (!/\d/.test(password)) return setError('Додайте до пароля хоча б одну цифру.');
    if (password !== confirm) return setError('Паролі не збігаються.');

    setBusy(true);
    try {
      await onRegister({ name: name.trim(), email: email.trim(), password });
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <AuthScreen
      title="Створіть акаунт"
      subtitle="Зберігайте свої сесії, історію та прогрес у читанні в одному місці."
      buttonLabel="Зареєструватися"
      secondaryText="Вже маєте обліковий запис?"
      secondaryActionLabel="Увійти"
      onSubmit={handleSubmit}
      onSecondaryAction={onSwitchToLogin}
      error={error}
      busy={busy}
    >
      <label className="field-group">
        <span className="field-label">Ім’я</span>
        <input type="text" autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Як до вас звертатися" style={authFieldStyle} />
      </label>

      <label className="field-group">
        <span className="field-label">Email</span>
        <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" style={authFieldStyle} />
      </label>

      <label className="field-group">
        <span className="field-label">Пароль</span>
        <input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Щонайменше 8 символів, з цифрою" style={authFieldStyle} />
      </label>

      <label className="field-group">
        <span className="field-label">Підтвердження пароля</span>
        <input type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} placeholder="Повторіть пароль" style={authFieldStyle} />
      </label>
    </AuthScreen>
  );
}
