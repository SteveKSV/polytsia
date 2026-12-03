import React from 'react';
import { RotateCcw } from 'lucide-react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { COLORS } from '../constants/colors';
import { MOOD_METRICS } from '../constants/texts';
import { BackLink } from '../components/BackLink';
import { PageCard } from '../components/PageCard';
import { primaryButtonStyle } from './CheckinScreen';

export function HistoryScreen({ sessions, total, loading, error = '', confirmReset, setConfirmReset, onClear, onBack }) {
  const chartData = sessions.map((s, i) => ({
    name: `#${i + 1}`,
    До: s.before.anxiety,
    Після: s.after.anxiety,
  }));

  const avg = (key, phase) => {
    if (!sessions.length) return '—';
    const sum = sessions.reduce((acc, s) => acc + s[phase][key], 0);
    return (sum / sessions.length).toFixed(1);
  };

  return (
    <div>
      <BackLink onClick={onBack} label="До сьогоднішнього читання" />
      <PageCard style={{ marginTop: 12 }}>
        <h2 style={{ fontFamily: 'Lora, serif', fontSize: 22, margin: '0 0 4px', fontWeight: 600 }}>
          Історія читань
        </h2>
        <p style={{ fontSize: 13.5, color: COLORS.inkSoft, margin: '0 0 22px' }}>
          {loading
            ? 'Завантаження…'
            : sessions.length
              ? `Усього сесій: ${total ?? sessions.length}`
              : 'Ще немає жодного запису — почни з першого читання.'}
        </p>

        {error && <div className="form-error" role="alert">{error}</div>}

        {!loading && sessions.length > 0 && (
          <>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 10, marginBottom: 24 }}>
              {MOOD_METRICS.map((m) => (
                <div key={m.key} style={{ background: 'rgba(43,35,24,0.04)', borderRadius: 10, padding: '10px 8px', textAlign: 'center' }}>
                  <div style={{ fontSize: 11, color: COLORS.inkSoft, marginBottom: 4 }}>{m.label}</div>
                  <div style={{ fontFamily: 'Lora, serif', fontSize: 15 }}>
                    {avg(m.key, 'before')} → {avg(m.key, 'after')}
                  </div>
                </div>
              ))}
            </div>

            <div style={{ height: 180, marginBottom: 24 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData} margin={{ top: 4, right: 8, left: -20, bottom: 0 }}>
                  <CartesianGrid stroke={COLORS.paperLine} vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: COLORS.inkSoft }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0, 10]} tick={{ fontSize: 11, fill: COLORS.inkSoft }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={{ fontSize: 12, borderRadius: 8, border: `1px solid ${COLORS.paperLine}` }} />
                  <Line type="monotone" dataKey="До" stroke={COLORS.rust} strokeWidth={2} dot={{ r: 3 }} />
                  <Line type="monotone" dataKey="Після" stroke={COLORS.sage} strokeWidth={2} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
              <div style={{ fontSize: 11, color: COLORS.inkSoft, textAlign: 'center', marginTop: 2 }}>Тривога за сесіями</div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 22, maxHeight: 220, overflowY: 'auto' }}>
              {[...sessions].reverse().map((s) => (
                <div
                  key={s.id}
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    fontSize: 13,
                    padding: '8px 10px',
                    borderRadius: 8,
                    background: 'rgba(43,35,24,0.03)',
                  }}
                >
                  <span>{s.textTitle}</span>
                  <span style={{ color: COLORS.inkSoft }}>
                    {new Date(s.date).toLocaleDateString('uk-UA')} · {s.minutes} хв
                  </span>
                </div>
              ))}
            </div>

            {!confirmReset ? (
              <button
                onClick={() => setConfirmReset(true)}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  background: 'none',
                  border: 'none',
                  color: COLORS.rust,
                  cursor: 'pointer',
                  fontSize: 12.5,
                  fontFamily: 'Manrope, sans-serif',
                  padding: 0,
                }}
              >
                <RotateCcw size={13} /> Очистити історію
              </button>
            ) : (
              <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
                <span style={{ fontSize: 12.5, color: COLORS.inkSoft }}>Точно очистити всі записи?</span>
                <button onClick={onClear} style={{ ...primaryButtonStyle, width: 'auto', padding: '6px 14px', background: COLORS.rust, color: COLORS.paper }}>
                  Так
                </button>
                <button
                  onClick={() => setConfirmReset(false)}
                  style={{
                    ...primaryButtonStyle,
                    width: 'auto',
                    padding: '6px 14px',
                    background: 'transparent',
                    border: `1px solid ${COLORS.ink}`,
                    color: COLORS.ink,
                  }}
                >
                  Ні
                </button>
              </div>
            )}
          </>
        )}
      </PageCard>
    </div>
  );
}
