import React from 'react';
import { COLORS } from '../constants/colors';
import { MOOD_METRICS } from '../constants/texts';
import { PageCard } from '../components/PageCard';

export const primaryButtonStyle = {
  marginTop: 6,
  width: '100%',
  padding: '14px 20px',
  borderRadius: 12,
  border: 'none',
  background: COLORS.amber,
  color: COLORS.ink,
  fontFamily: 'Manrope, sans-serif',
  fontWeight: 700,
  fontSize: 15,
  cursor: 'pointer',
};

function MoodSlider({ label, value, onChange, accent }) {
  const pct = (value / 10) * 100;

  return (
    <div style={{ marginBottom: 22 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: 8 }}>
        <span style={{ fontFamily: 'Manrope, sans-serif', fontWeight: 600, fontSize: 15, color: COLORS.ink }}>
          {label}
        </span>
        <span style={{ fontFamily: 'Lora, serif', fontStyle: 'italic', fontSize: 18, color: accent }}>
          {value}
        </span>
      </div>
      <input
        type="range"
        aria-label={label}
        min={0}
        max={10}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        style={{
          width: '100%',
          height: 6,
          borderRadius: 999,
          appearance: 'none',
          background: `linear-gradient(90deg, ${accent} ${pct}%, ${COLORS.paperLine} ${pct}%)`,
          outline: 'none',
          accentColor: accent,
          cursor: 'pointer',
        }}
      />
    </div>
  );
}

export function CheckinScreen({ mood, setMood, onSubmit, title, subtitle, buttonLabel, busy = false, error = '' }) {
  const accents = {
    anxiety: COLORS.rust,
    sadness: COLORS.inkSoft,
    fatigue: COLORS.amberDeep,
    energy: COLORS.sage,
  };

  return (
    <PageCard>
      <h1 style={{ fontFamily: 'Lora, serif', fontSize: 26, margin: '0 0 8px', fontWeight: 600 }}>{title}</h1>
      <p style={{ fontSize: 14, color: COLORS.inkSoft, margin: '0 0 26px', lineHeight: 1.5 }}>{subtitle}</p>

      {MOOD_METRICS.map((m) => (
        <MoodSlider
          key={m.key}
          label={m.label}
          value={mood[m.key]}
          onChange={(v) => setMood({ ...mood, [m.key]: v })}
          accent={accents[m.key]}
        />
      ))}

      {error && <div className="form-error" role="alert">{error}</div>}

      <button onClick={onSubmit} disabled={busy} style={{ ...primaryButtonStyle, opacity: busy ? 0.65 : 1, cursor: busy ? 'progress' : 'pointer' }}>
        {busy ? 'Зачекайте…' : buttonLabel}
      </button>
    </PageCard>
  );
}
