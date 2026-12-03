import React from 'react';
import { COLORS } from '../constants/colors';
import { THEME_META } from '../constants/texts';
import { BackLink } from '../components/BackLink';
import { PageCard } from '../components/PageCard';
import { ThemeArt } from '../components/ThemeArt';
import { SupportNotice } from '../components/SupportNotice';

export function RecommendationsScreen({ candidates, support, busy = false, error = '', onPick, onBack }) {
  return (
    <div>
      <BackLink onClick={onBack} label="Змінити оцінку стану" />
      <PageCard style={{ marginTop: 12 }}>
        <h2 style={{ fontFamily: 'Lora, serif', fontSize: 22, margin: '0 0 6px', fontWeight: 600 }}>
          Ми підібрали {candidates.length === 3 ? 'три тексти' : candidates.length === 1 ? 'текст' : 'тексти'}
        </h2>
        <p style={{ fontSize: 14, color: COLORS.inkSoft, margin: '0 0 22px' }}>
          Обери той, що відгукується зараз найбільше.
        </p>

        <SupportNotice support={support} />
        {error && <div className="form-error" role="alert">{error}</div>}

        <div style={{ display: 'flex', flexDirection: 'column', gap: 14, opacity: busy ? 0.6 : 1 }} aria-busy={busy}>
          {candidates.map((t, i) => (
            <button
              key={t.id}
              onClick={() => onPick(t)}
              disabled={busy}
              style={{
                display: 'flex',
                gap: 14,
                alignItems: 'center',
                textAlign: 'left',
                background: 'rgba(43,35,24,0.04)',
                border: `1px solid ${COLORS.paperLine}`,
                borderRadius: 14,
                padding: 14,
                cursor: busy ? 'progress' : 'pointer',
                animation: `fadeSlide 0.4s ease ${i * 0.08}s both`,
              }}
            >
              <ThemeArt theme={t.theme} size={56} />
              <div style={{ flex: 1 }}>
                <div style={{ fontFamily: 'Lora, serif', fontSize: 17, fontWeight: 600 }}>{t.title}</div>
                <div style={{ fontSize: 12.5, color: COLORS.inkSoft, marginTop: 2 }}>
                  {[t.place, t.tag || (THEME_META[t.theme] || THEME_META.book).label, `${t.minutes} хв`].filter(Boolean).join(' · ')}
                </div>
              </div>
            </button>
          ))}
        </div>

        {busy && <p className="loading-note">Відкриваємо текст…</p>}
      </PageCard>
    </div>
  );
}
