import React from 'react';
import { COLORS } from '../constants/colors';
import { MOOD_METRICS } from '../constants/texts';
import { PageCard } from '../components/PageCard';
import { SupportNotice } from '../components/SupportNotice';
import { primaryButtonStyle } from './CheckinScreen';

export function ResultScreen({ before, after, textTitle, outcome, support, onAgain, onHistory }) {
  return (
    <PageCard>
      <h2 style={{ fontFamily: 'Lora, serif', fontSize: 22, margin: '0 0 6px', fontWeight: 600 }}>
        Твоя оцінка стану змінилася
      </h2>
      <p style={{ fontSize: 13.5, color: COLORS.inkSoft, margin: '0 0 24px' }}>
        Після читання «{textTitle}» — ось як змінилися твої власні відповіді.
      </p>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 16, marginBottom: 26 }}>
        {MOOD_METRICS.map((m) => {
          const b = before[m.key];
          const a = after[m.key];
          const delta = a - b;
          const good = m.positive === 'down' ? delta < 0 : delta > 0;
          const neutral = delta === 0;

          return (
            <div key={m.key}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13.5, marginBottom: 6 }}>
                <span style={{ fontWeight: 600 }}>{m.label}</span>
                <span style={{ color: neutral ? COLORS.inkSoft : good ? '#4E7A52' : COLORS.rust, fontWeight: 700 }}>
                  {b} → {a} ({delta > 0 ? '+' : ''}{delta})
                </span>
              </div>
              <div style={{ position: 'relative', height: 6, borderRadius: 999, background: COLORS.paperLine }}>
                <div
                  style={{
                    position: 'absolute',
                    left: `${b * 10}%`,
                    top: -3,
                    width: 12,
                    height: 12,
                    borderRadius: '50%',
                    background: COLORS.inkSoft,
                    opacity: 0.5,
                  }}
                />
                <div
                  style={{
                    position: 'absolute',
                    left: `${a * 10}%`,
                    top: -3,
                    width: 12,
                    height: 12,
                    borderRadius: '50%',
                    background: neutral ? COLORS.inkSoft : good ? '#4E7A52' : COLORS.rust,
                  }}
                />
              </div>
            </div>
          );
        })}
      </div>

      <SupportNotice support={support} />
      {outcome === 'Worse' && (
        <p className="result-note">
          Іноді після читання тривога чи втома відчуваються сильніше — таке буває. Можна спробувати інший текст
          або просто зробити паузу.
        </p>
      )}

      <div style={{ display: 'flex', gap: 10 }}>
        <button onClick={onAgain} style={{ ...primaryButtonStyle, flex: 1 }}>
          Читати ще
        </button>
        <button
          onClick={onHistory}
          style={{
            ...primaryButtonStyle,
            flex: 1,
            background: 'transparent',
            border: `1px solid ${COLORS.ink}`,
            color: COLORS.ink,
          }}
        >
          Історія
        </button>
      </div>
    </PageCard>
  );
}
