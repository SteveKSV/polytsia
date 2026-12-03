import React from 'react';

// Знак «Полиця»: полиця з чотирма книжками в кольорах повзунків
// (тривога, смуток, втома, енергія). variant: "dark" — для темного тла, "light" — для світлого.
const PALETTE = {
  dark: { second: '#F2E8D3', shelf: '#F2E8D3' },
  light: { second: '#5B4F3D', shelf: '#2B2318' },
};
const BAND = 'rgba(27,36,32,0.28)';

export function LogoMark({ size = 28, variant = 'dark', title = 'Полиця', ...rest }) {
  const p = PALETTE[variant] || PALETTE.dark;
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" role="img" aria-label={title} {...rest}>
      <rect x="11" y="17" width="8.5" height="29" rx="1.6" fill="#C4633F" />
      <rect x="11" y="21" width="8.5" height="1.6" fill={BAND} />
      <rect x="11" y="40" width="8.5" height="1.6" fill={BAND} />
      <rect x="21.5" y="11" width="9.5" height="35" rx="1.6" fill={p.second} />
      <rect x="21.5" y="15" width="9.5" height="1.6" fill={BAND} />
      <rect x="21.5" y="40" width="9.5" height="1.6" fill={BAND} />
      <rect x="33" y="20" width="7.5" height="26" rx="1.6" fill="#D9A24C" />
      <rect x="33" y="24" width="7.5" height="1.6" fill={BAND} />
      <rect x="33" y="40" width="7.5" height="1.6" fill={BAND} />
      <g transform="rotate(20 41.5 46)">
        <rect x="41.5" y="18" width="8" height="28" rx="1.6" fill="#8FA688" />
        <rect x="41.5" y="22" width="8" height="1.6" fill={BAND} />
        <rect x="41.5" y="38.4" width="8" height="1.6" fill={BAND} />
      </g>
      <rect x="6" y="46" width="52" height="4.2" rx="2.1" fill={p.shelf} />
    </svg>
  );
}
