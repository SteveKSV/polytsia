import React from 'react';
import { COLORS } from '../constants/colors';

export function IconToggle({ active, onClick, icon, label, accent }) {
  return (
    <button
      onClick={onClick}
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 6,
        padding: '7px 12px',
        borderRadius: 999,
        border: `1px solid ${active ? accent : COLORS.paperLine}`,
        background: active ? 'rgba(143,166,136,0.16)' : 'transparent',
        cursor: 'pointer',
        fontSize: 12.5,
        color: COLORS.ink,
        fontFamily: 'Manrope, sans-serif',
        fontWeight: 600,
      }}
    >
      {icon} {label}
    </button>
  );
}
