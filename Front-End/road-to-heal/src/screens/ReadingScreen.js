import React from 'react';
import { Clock3, Type, Volume2, VolumeX } from 'lucide-react';
import { COLORS } from '../constants/colors';
import { THEME_META } from '../constants/texts';
import { BackLink } from '../components/BackLink';
import { IconToggle } from '../components/IconToggle';
import { PageCard } from '../components/PageCard';
import { ThemeArt } from '../components/ThemeArt';
import { primaryButtonStyle } from './CheckinScreen';

export function ReadingScreen({ text, mm, ss, soundOn, setSoundOn, volume, setVolume, fontScale, setFontScale, audioError = false, onFinish, onBack }) {
  const accent = (THEME_META[text.theme] || THEME_META.book).accent;
  const verse = text.format === 'verse';
  const music = text.music;

  const textStyle = {
    fontFamily: 'Lora, serif',
    fontSize: 17 * fontScale,
    lineHeight: 1.85,
    color: COLORS.ink,
    maxWidth: '62ch',
    margin: 0,
    whiteSpace: verse ? 'pre-line' : 'normal', // вірші: рядки з \n зберігаються
  };

  return (
    <div>
      <BackLink onClick={onBack} label="Інший текст" />
      <PageCard style={{ marginTop: 12 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 18 }}>
          <div style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
            <ThemeArt theme={text.theme} size={48} />
            <div>
              <div style={{ fontFamily: 'Lora, serif', fontSize: 19, fontWeight: 600 }}>{text.title}</div>
              <div style={{ fontSize: 12, color: COLORS.inkSoft }}>{text.place}</div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 5, fontFamily: 'Manrope, sans-serif', fontSize: 13, color: COLORS.inkSoft }}>
            <Clock3 size={14} /> {mm}:{ss}
          </div>
        </div>

        <div
          style={{
            display: 'flex',
            gap: 10,
            marginBottom: 20,
            paddingBottom: 18,
            borderBottom: `1px solid ${COLORS.paperLine}`,
            flexWrap: 'wrap',
          }}
        >
          <IconToggle
            active={soundOn}
            onClick={() => setSoundOn(!soundOn)}
            icon={soundOn ? <Volume2 size={15} /> : <VolumeX size={15} />}
            label={soundOn ? 'Звук: увімкнено' : 'Увімкнути звук'}
            accent={accent}
          />

          {soundOn && (
            <input
              type="range"
              aria-label="Гучність"
              min={0}
              max={1}
              step={0.05}
              value={volume}
              onChange={(e) => setVolume(Number(e.target.value))}
              style={{ width: 90, accentColor: accent }}
            />
          )}

          <div style={{ display: 'flex', gap: 4, marginLeft: 'auto' }}>
            {[0.9, 1, 1.2].map((s) => (
              <button
                key={s}
                onClick={() => setFontScale(s)}
                aria-label={`Розмір шрифту ${s}`}
                style={{
                  width: 30,
                  height: 30,
                  borderRadius: 8,
                  cursor: 'pointer',
                  border: `1px solid ${fontScale === s ? accent : COLORS.paperLine}`,
                  background: fontScale === s ? 'rgba(217,162,76,0.14)' : 'transparent',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: COLORS.ink,
                }}
              >
                <Type size={12 + s * 4} />
              </button>
            ))}
          </div>
        </div>

        {audioError && (
          <div className="form-error" role="alert">
            Не вдалося відтворити звук. Перевірте зʼєднання або спробуйте ще раз — читати можна й без нього.
          </div>
        )}

        {(text.blocks || []).map((block, i) => (
          <p key={i} style={{ ...textStyle, marginBottom: verse ? 0 : '0.9em' }}>
            {block}
          </p>
        ))}

        <div className="reading-credits">
          {text.author && (
            <div>
              {text.author}
              {text.sourceUrl && (
                <>
                  {' · '}
                  <a href={text.sourceUrl} target="_blank" rel="noreferrer">джерело тексту</a>
                </>
              )}
            </div>
          )}
          {music && (
            <div>
              ♪ {music.title} — {music.artist}
              {music.license ? ` · ${music.license}` : ''}
              {music.sourceUrl && (
                <>
                  {' · '}
                  <a href={music.sourceUrl} target="_blank" rel="noreferrer">джерело музики</a>
                </>
              )}
            </div>
          )}
        </div>

        <button onClick={onFinish} style={{ ...primaryButtonStyle, marginTop: 28 }}>
          Завершити читання
        </button>
      </PageCard>
    </div>
  );
}
