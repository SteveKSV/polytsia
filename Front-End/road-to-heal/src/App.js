// Imports

import React, { useState, useEffect, useRef, useCallback } from 'react';
import './App.css';

import { Header } from './components/Header';
import { CheckinScreen } from './screens/CheckinScreen';
import { RecommendationsScreen } from './screens/RecommendationsScreen';
import { ReadingScreen } from './screens/ReadingScreen';
import { ResultScreen } from './screens/ResultScreen';
import { HistoryScreen } from './screens/HistoryScreen';
import { LoginScreen } from './screens/LoginScreen';
import { RegisterScreen } from './screens/RegisterScreen';
import { ProfileScreen } from './screens/ProfileScreen';

import { useFonts } from './hooks/useFonts';
import { useAmbientSound } from './hooks/useAmbientSound';
import { useMusicPlayer } from './hooks/useMusicPlayer';

import * as api from './api';
import { adaptCard, adaptReader, adaptHistory, readMinutes } from './utils/adapters';

// Default app values
const DEFAULT_MOOD = { anxiety: 5, sadness: 5, fatigue: 5, energy: 5 };
const FONT_SCALES = [0.9, 1, 1.2]; // індекс = ReaderFontSize у профілі на бекенді (0/1/2)

const userFromProfile = (me) => ({
  name: me.displayName || (me.email || '').split('@')[0] || 'Гість',
  email: me.email,
});

function App() {
  // Load font utilities for the app.
  useFonts();

  // Current screen and user session state. 'boot' — перевіряємо збережений вхід.
  const [screen, setScreen] = useState('boot');
  const [user, setUser] = useState(null);
  const [moodBefore, setMoodBefore] = useState(DEFAULT_MOOD);
  const [moodAfter, setMoodAfter] = useState(DEFAULT_MOOD);
  const [session, setSession] = useState(null); // { id, support } — поточна сесія на бекенді
  const [candidates, setCandidates] = useState([]);
  const [selectedText, setSelectedText] = useState(null);
  const [result, setResult] = useState(null);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [soundOn, setSoundOn] = useState(false);
  const [audioError, setAudioError] = useState(false);
  const [volume, setVolume] = useState(0.5);
  const [fontScale, setFontScale] = useState(1);
  const [sessions, setSessions] = useState([]);
  const [historyTotal, setHistoryTotal] = useState(null);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [historyError, setHistoryError] = useState('');
  const [confirmReset, setConfirmReset] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [loginNotice, setLoginNotice] = useState('');
  const timerRef = useRef(null);

  // Звук: якщо у тексту є музика з бекенду — граємо її, інакше — синтезований фон за темою.
  const music = selectedText?.music;
  useAmbientSound(selectedText?.ambience || 'quiet', soundOn && !music?.audioUrl, volume);
  useMusicPlayer(music, soundOn && screen === 'reading', volume, () => {
    setSoundOn(false);
    setAudioError(true);
  });

  const goToLogin = useCallback((notice = '') => {
    api.logout();
    setUser(null);
    setSessions([]);
    setHistoryTotal(null);
    setSession(null);
    setCandidates([]);
    setSelectedText(null);
    setResult(null);
    setSoundOn(false);
    setAudioError(false);
    setBusy(false);
    setError('');
    setLoginNotice(notice);
    setScreen('login');
  }, []);

  // Старт: якщо є збережені токени — відновлюємо профіль, інакше показуємо вхід.
  useEffect(() => {
    api.setUnauthorizedHandler(() => goToLogin('Сесія завершилась. Увійдіть знову.'));

    let cancelled = false;
    (async () => {
      if (!api.tokenStore.get()) {
        setScreen('login');
        return;
      }
      try {
        const me = await api.getMe();
        if (cancelled) return;
        setUser(userFromProfile(me));
        setFontScale(FONT_SCALES[me.readerFontSize] ?? 1);
        setScreen('checkin');
      } catch (e) {
        if (!cancelled) goToLogin();
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [goToLogin]);

  // Update the reading timer only while a text is open.
  useEffect(() => {
    if (screen !== 'reading') return undefined;

    timerRef.current = setInterval(() => setElapsedSec((s) => s + 1), 1000);
    return () => clearInterval(timerRef.current);
  }, [screen]);

  // Історія з бекенду (для екранів «Історія» та «Профіль»).
  const loadHistory = useCallback(async () => {
    setLoadingHistory(true);
    setHistoryError('');
    try {
      const dto = await api.getHistory(100);
      setSessions(adaptHistory(dto));
      setHistoryTotal(dto.totalSessions);
    } catch (e) {
      setHistoryError(e.message);
    } finally {
      setLoadingHistory(false);
    }
  }, []);

  // Actions for moving between the main screens.
  const startCheckin = useCallback((prefill) => {
    setMoodBefore(prefill || DEFAULT_MOOD);
    setSelectedText(null);
    setElapsedSec(0);
    setSoundOn(false);
    setAudioError(false);
    setError('');
    setScreen('checkin');
  }, []);

  function openHistory() {
    setConfirmReset(false);
    setScreen('history');
    loadHistory();
  }

  function openProfile() {
    setScreen('profile');
    loadHistory();
  }

  async function handleLogin({ email, password, remember }) {
    await api.login({ email, password, remember }); // кидає ApiError — його покаже LoginScreen
    const me = await api.getMe();
    setUser(userFromProfile(me));
    setFontScale(FONT_SCALES[me.readerFontSize] ?? 1);
    setLoginNotice('');
    startCheckin();
  }

  async function handleRegister({ name, email, password }) {
    await api.register({ email, password });
    await api.login({ email, password, remember: true });
    if (name) {
      try {
        await api.updateMe({ displayName: name });
      } catch (e) {
        /* акаунт створено; ім'я можна задати пізніше */
      }
    }
    const me = await api.getMe();
    setUser(userFromProfile(me));
    setFontScale(FONT_SCALES[me.readerFontSize] ?? 1);
    startCheckin();
  }

  // «Підібрати текст»: бекенд повертає сесію і три картки.
  async function submitBefore() {
    setBusy(true);
    setError('');
    try {
      const res = await api.startSession(moodBefore);
      setSession({ id: res.sessionId, support: res.support });
      setCandidates(res.items.map(adaptCard));
      setScreen('recommendations');
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  // Вибір картки: завантажуємо сам текст.
  async function openText(card) {
    setBusy(true);
    setError('');
    try {
      const reader = await api.getReader(session.id, card.id);
      setSelectedText(adaptReader(card, reader));
      setElapsedSec(0);
      setAudioError(false);
      setScreen('reading');
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  function closeReading(nextScreen) {
    setSoundOn(false);
    setScreen(nextScreen);
  }

  function finishReading() {
    setMoodAfter(moodBefore);
    setError('');
    closeReading('checkin_after');
  }

  // «Зберегти результат»: сервер рахує зміни та зберігає сесію в історії.
  async function submitAfter() {
    setBusy(true);
    setError('');
    try {
      const res = await api.completeSession(session.id, {
        itemId: selectedText.id,
        readSeconds: elapsedSec,
        after: moodAfter,
      });
      setResult(res);
      setScreen('result');
    } catch (e) {
      setError(e.status === 409 ? 'Цю сесію вже збережено.' : e.message);
    } finally {
      setBusy(false);
    }
  }

  function changeFontScale(scale) {
    setFontScale(scale);
    const idx = FONT_SCALES.indexOf(scale);
    if (idx >= 0) api.updateMe({ readerFontSize: idx }).catch(() => {}); // збереження уподобання — не критичне
  }

  async function clearAllHistory() {
    setHistoryError('');
    try {
      await api.clearHistory();
      setSessions([]);
      setHistoryTotal(0);
    } catch (e) {
      setHistoryError(e.message);
    } finally {
      setConfirmReset(false);
    }
  }

  // Display time in mm:ss format.
  const mm = String(Math.floor(elapsedSec / 60)).padStart(2, '0');
  const ss = String(elapsedSec % 60).padStart(2, '0');

  // Main app layout and screen routing.
  return (
    <div className="App">
      <div className="app-container">
        {screen !== 'login' && screen !== 'register' && screen !== 'boot' && (
          <Header
            screen={screen}
            onHome={() => startCheckin()}
            onHistory={openHistory}
            onProfile={openProfile}
            onLogout={() => goToLogin()}
          />
        )}

        {screen === 'boot' && <p className="boot-card">Завантаження…</p>}

        {screen === 'login' && (
          <LoginScreen
            onLogin={handleLogin}
            onSwitchToRegister={() => {
              setLoginNotice('');
              setScreen('register');
            }}
            notice={loginNotice}
          />
        )}

        {screen === 'register' && (
          <RegisterScreen onRegister={handleRegister} onSwitchToLogin={() => setScreen('login')} />
        )}

        {screen === 'profile' && (
          <ProfileScreen
            user={user}
            sessions={sessions}
            onBack={() => startCheckin()}
            onHistory={openHistory}
            onLogout={() => goToLogin()}
          />
        )}

        {screen === 'checkin' && (
          <CheckinScreen
            mood={moodBefore}
            setMood={setMoodBefore}
            onSubmit={submitBefore}
            busy={busy}
            error={error}
            title="Як ти почуваєшся зараз?"
            subtitle="Онови повзунки — це твоя власна оцінка, ніхто не вирішує за тебе."
            buttonLabel="Підібрати текст"
          />
        )}

        {screen === 'recommendations' && (
          <RecommendationsScreen
            candidates={candidates}
            support={session?.support}
            busy={busy}
            error={error}
            onPick={openText}
            onBack={() => {
              setError('');
              setScreen('checkin');
            }}
          />
        )}

        {screen === 'reading' && selectedText && (
          <ReadingScreen
            text={selectedText}
            mm={mm}
            ss={ss}
            soundOn={soundOn}
            setSoundOn={(on) => {
              setAudioError(false);
              setSoundOn(on);
            }}
            volume={volume}
            setVolume={setVolume}
            fontScale={fontScale}
            setFontScale={changeFontScale}
            audioError={audioError}
            onFinish={finishReading}
            onBack={() => closeReading('recommendations')}
          />
        )}

        {screen === 'checkin_after' && (
          <CheckinScreen
            mood={moodAfter}
            setMood={setMoodAfter}
            onSubmit={submitAfter}
            busy={busy}
            error={error}
            title="А як ти почуваєшся тепер?"
            subtitle={`Ти читав(ла) «${selectedText?.title}» ${readMinutes(elapsedSec)} хв. Онови оцінку — так, як відчуваєш зараз.`}
            buttonLabel="Зберегти результат"
          />
        )}

        {screen === 'result' && (
          <ResultScreen
            before={result?.before ?? moodBefore}
            after={result?.after ?? moodAfter}
            textTitle={result?.title ?? selectedText?.title}
            outcome={result?.outcome}
            support={result?.support}
            onAgain={() => startCheckin(result?.after ?? moodAfter)}
            onHistory={openHistory}
          />
        )}

        {screen === 'history' && (
          <HistoryScreen
            sessions={sessions}
            total={historyTotal}
            loading={loadingHistory}
            error={historyError}
            confirmReset={confirmReset}
            setConfirmReset={setConfirmReset}
            onClear={clearAllHistory}
            onBack={() => startCheckin()}
          />
        )}
      </div>
    </div>
  );
}

export default App;
