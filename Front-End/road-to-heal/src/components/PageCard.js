import React from 'react';
import { COLORS } from '../constants/colors';

export function PageCard({ children, style, className = '' }) {
  return (
    <div
      className={`page-card ${className}`.trim()}
      style={{
        background: COLORS.paper,
        color: COLORS.ink,
        borderRadius: '18px 44px 18px 18px',
        padding: '30px 26px',
        boxShadow: '0 24px 60px rgba(0,0,0,0.35)',
        ...style,
      }}
    >
      {children}
    </div>
  );
}