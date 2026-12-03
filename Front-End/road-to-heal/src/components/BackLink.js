import React from 'react';
import { ArrowLeft } from 'lucide-react';
import { COLORS } from '../constants/colors';

export function BackLink({ onClick, label }) {
  return (
    <button
      onClick={onClick}
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 6,
        background: 'none',
        border: 'none',
        color: COLORS.paper,
        opacity: 0.85,
        cursor: 'pointer',
        fontSize: 13,
        fontFamily: 'Manrope, sans-serif',
        padding: 0,
      }}
    >
      <ArrowLeft size={14} /> {label}
    </button>
  );
}
