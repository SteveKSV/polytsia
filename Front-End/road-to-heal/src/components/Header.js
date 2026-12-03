import React from 'react';
import { History, User, LogOut } from 'lucide-react';
import { LogoMark } from './Logo';
import { COLORS } from '../constants/colors';

export function Header({ screen, onHome, onHistory, onProfile, onLogout }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 28, gap: 12 }}>
      <button
        onClick={onHome}
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          background: 'none',
          border: 'none',
          cursor: 'pointer',
          padding: 0,
        }}
      >
        <LogoMark size={30} variant="dark" aria-hidden="true" />
        <span
          style={{
            fontFamily: 'Lora, serif',
            fontStyle: 'italic',
            fontSize: 22,
            color: COLORS.paper,
            letterSpacing: 0.2,
          }}
        >
          Полиця
        </span>
      </button>

      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        <button
          onClick={onProfile}
          aria-label="Профіль користувача"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 6,
            background: screen === 'profile' ? 'rgba(217,162,76,0.16)' : 'transparent',
            border: `1px solid ${COLORS.darkLine}`,
            borderRadius: 999,
            padding: '8px 12px',
            cursor: 'pointer',
            color: COLORS.paper,
            fontFamily: 'Manrope, sans-serif',
            fontSize: 13,
            fontWeight: 600,
          }}
        >
          <User size={15} /> Профіль
        </button>

        <button
          onClick={onHistory}
          aria-label="Історія читань"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 6,
            background: screen === 'history' ? 'rgba(217,162,76,0.16)' : 'transparent',
            border: `1px solid ${COLORS.darkLine}`,
            borderRadius: 999,
            padding: '8px 12px',
            cursor: 'pointer',
            color: COLORS.paper,
            fontFamily: 'Manrope, sans-serif',
            fontSize: 13,
            fontWeight: 600,
          }}
        >
          <History size={15} /> Історія
        </button>

        {onLogout && (
          <button
            onClick={onLogout}
            aria-label="Вийти з акаунта"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 6,
              background: 'transparent',
              border: `1px solid ${COLORS.darkLine}`,
              borderRadius: 999,
              padding: '8px 12px',
              cursor: 'pointer',
              color: COLORS.paper,
              fontFamily: 'Manrope, sans-serif',
              fontSize: 13,
              fontWeight: 600,
            }}
          >
            <LogOut size={15} /> Вийти
          </button>
        )}
      </div>
    </div>
  );
}
