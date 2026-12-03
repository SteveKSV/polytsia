import React from 'react';
import { COLORS } from '../constants/colors';
import { LogoMark } from '../components/Logo';

export function AuthScreen({
  title,
  subtitle,
  buttonLabel,
  secondaryText,
  secondaryActionLabel,
  onSubmit,
  onSecondaryAction,
  error,
  busy,
  children,
}) {
  return (
    <div className="auth-shell">
      <div className="auth-card">
        <div className="auth-brand">
          <LogoMark size={36} variant="light" aria-hidden="true" />
          <span>Полиця</span>
        </div>

        <h1 className="auth-title">{title}</h1>
        <p className="auth-subtitle">{subtitle}</p>

        <form className="auth-form" onSubmit={onSubmit}>
          {children}

          {error && <div className="form-error" role="alert">{error}</div>}

          <button type="submit" className="primary-button auth-submit" disabled={busy}>
            {busy ? 'Зачекайте…' : buttonLabel}
          </button>
        </form>

        {secondaryText && (
          <p className="auth-toggle">
            {secondaryText}{' '}
            <button type="button" className="link-button" onClick={onSecondaryAction}>
              {secondaryActionLabel}
            </button>
          </p>
        )}
      </div>
    </div>
  );
}

export const authFieldStyle = {
  width: '100%',
  padding: '14px 16px',
  borderRadius: 14,
  border: `1px solid ${COLORS.paperLine}`,
  background: 'rgba(255,255,255,0.35)',
  color: COLORS.ink,
  fontSize: 14,
  fontFamily: 'Manrope, sans-serif',
  outline: 'none',
  transition: 'border-color 0.2s ease, box-shadow 0.2s ease',
};
