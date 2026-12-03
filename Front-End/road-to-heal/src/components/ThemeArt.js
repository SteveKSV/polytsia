import React from 'react';
import { COLORS } from '../constants/colors';

export function ThemeArt({ theme, size = 96 }) {
  const s = size;
  const stroke = COLORS.ink;
  const common = { width: s, height: s, viewBox: '0 0 96 96' };

  switch (theme) {
    case 'rain':
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.sage} opacity="0.18" />
          {[14, 30, 46, 62, 78].map((x, i) => (
            <line
              key={x}
              x1={x}
              y1={16 + (i % 2) * 6}
              x2={x - 8}
              y2={72 + (i % 2) * 6}
              stroke={COLORS.sage}
              strokeWidth="2.5"
              strokeLinecap="round"
              opacity="0.85"
            />
          ))}
          <circle cx="48" cy="20" r="10" fill={COLORS.amber} opacity="0.5" />
        </svg>
      );
    case 'window':
      return (
        <svg {...common}>
          <rect x="10" y="10" width="76" height="76" rx="8" fill={COLORS.amber} opacity="0.16" />
          <line x1="48" y1="10" x2="48" y2="86" stroke={stroke} strokeWidth="2" opacity="0.5" />
          <line x1="10" y1="48" x2="86" y2="48" stroke={stroke} strokeWidth="2" opacity="0.5" />
          <circle cx="66" cy="30" r="10" fill={COLORS.amber} opacity="0.7" />
        </svg>
      );
    case 'garden':
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.sage} opacity="0.16" />
          {[20, 40, 60, 78].map((x, i) => (
            <g key={x}>
              <line x1={x} y1="78" x2={x} y2="46" stroke={COLORS.sage} strokeWidth="2.5" />
              <circle cx={x} cy="40" r={7 - (i % 2)} fill={COLORS.rust} opacity="0.6" />
            </g>
          ))}
        </svg>
      );
    case 'river':
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.bgDeep} opacity="0.9" />
          {[30, 46, 62, 78].map((y, i) => (
            <path
              key={y}
              d={`M8 ${y} Q 28 ${y - 8}, 48 ${y} T 88 ${y}`}
              stroke={COLORS.amber}
              strokeWidth="2"
              fill="none"
              opacity={0.35 + i * 0.1}
            />
          ))}
        </svg>
      );
    case 'city':
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.inkSoft} opacity="0.14" />
          {[[10, 40, 18], [32, 26, 24], [58, 44, 30], [80, 30, 20]].map(([x, h, w], i) => (
            <rect key={i} x={x} y={86 - h} width={16} height={h} fill={COLORS.ink} opacity="0.55" />
          ))}
          <circle cx="24" cy="20" r="6" fill={COLORS.amber} opacity="0.7" />
        </svg>
      );
    case 'snow':
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.inkSoft} opacity="0.18" />
          {[[16, 20], [34, 44], [52, 16], [68, 52], [82, 30], [24, 68], [60, 74]].map(([x, y], i) => (
            <circle key={i} cx={x} cy={y} r={i % 2 ? 2.4 : 3.4} fill={COLORS.paper} opacity="0.9" />
          ))}
        </svg>
      );
    case 'field':
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.amber} opacity="0.14" />
          {Array.from({ length: 9 }).map((_, i) => (
            <path
              key={i}
              d={`M${8 + i * 10} 86 Q ${12 + i * 10} 60, ${6 + i * 10} 34`}
              stroke={COLORS.amberDeep}
              strokeWidth="2"
              fill="none"
              opacity="0.65"
            />
          ))}
        </svg>
      );
    case 'forest':
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.sage} opacity="0.16" />
          {[22, 48, 74].map((x, i) => (
            <g key={x}>
              <polygon points={`${x},${22 + (i % 2) * 6} ${x - 13},${62 + (i % 2) * 6} ${x + 13},${62 + (i % 2) * 6}`} fill={COLORS.sage} opacity="0.8" />
              <line x1={x} y1={62 + (i % 2) * 6} x2={x} y2="80" stroke={stroke} strokeWidth="2.5" opacity="0.55" />
            </g>
          ))}
        </svg>
      );
    case 'mountains':
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.inkSoft} opacity="0.14" />
          <polygon points="6,80 34,34 56,66 68,46 90,80" fill={COLORS.inkSoft} opacity="0.55" />
          <circle cx="72" cy="22" r="7" fill={COLORS.amber} opacity="0.7" />
        </svg>
      );
    case 'home':
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.amber} opacity="0.14" />
          <polygon points="16,50 48,22 80,50" fill={COLORS.rust} opacity="0.6" />
          <rect x="26" y="50" width="44" height="28" fill={COLORS.ink} opacity="0.45" />
          <rect x="42" y="60" width="12" height="18" fill={COLORS.amber} opacity="0.85" />
        </svg>
      );
    case 'heart':
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.rust} opacity="0.12" />
          <path d="M48 74 C 18 52, 22 26, 40 28 C 46 29, 48 35, 48 35 C 48 35, 50 29, 56 28 C 74 26, 78 52, 48 74 Z" fill={COLORS.rust} opacity="0.65" />
        </svg>
      );
    case 'book':
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.amber} opacity="0.14" />
          <rect x="16" y="24" width="64" height="48" rx="4" fill={COLORS.amber} opacity="0.5" />
          <line x1="48" y1="24" x2="48" y2="72" stroke={stroke} strokeWidth="2" opacity="0.5" />
          {[34, 44, 54].map((y) => (
            <g key={y}>
              <line x1="22" y1={y} x2="43" y2={y} stroke={stroke} strokeWidth="1.6" opacity="0.4" />
              <line x1="53" y1={y} x2="74" y2={y} stroke={stroke} strokeWidth="1.6" opacity="0.4" />
            </g>
          ))}
        </svg>
      );
    case 'quiet':
    default:
      return (
        <svg {...common}>
          <rect width="96" height="96" rx="10" fill={COLORS.bgDeep} opacity="0.9" />
          <circle cx="60" cy="34" r="14" fill={COLORS.paper} opacity="0.85" />
          <circle cx="54" cy="30" r="14" fill={COLORS.bgDeep} />
        </svg>
      );
  }
}
