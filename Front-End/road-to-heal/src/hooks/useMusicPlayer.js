import { useEffect, useRef } from 'react';

/**
 * Відтворює music.audioUrl (прямий mp3) у циклі, поки playing=true. Гучність змінюється без перезапуску.
 * onError викликається, якщо браузер не зміг відтворити (мережа, формат, автовідтворення заблоковано).
 */
export function useMusicPlayer(music, playing, volume, onError) {
  const audioRef = useRef(null);
  const volumeRef = useRef(volume);
  const errorRef = useRef(onError);
  volumeRef.current = volume;
  errorRef.current = onError;

  const url = music?.audioUrl;

  useEffect(() => {
    if (!playing || !url) return undefined;

    let cancelled = false;
    const audio = new Audio();
    audio.loop = true;
    audio.preload = 'auto';
    audio.volume = volumeRef.current;
    audio.src = url;
    audioRef.current = audio;

    const fail = () => {
      if (!cancelled && errorRef.current) errorRef.current();
    };
    audio.addEventListener('error', fail);

    const started = audio.play();
    if (started && typeof started.catch === 'function') {
      started.catch((e) => {
        if (e && e.name === 'AbortError') return; // зупинено нами (перемикання / StrictMode)
        fail();
      });
    }

    return () => {
      cancelled = true;
      audio.removeEventListener('error', fail);
      audio.pause();
      audio.removeAttribute('src');
      audio.load();
      audioRef.current = null;
    };
  }, [url, playing]);

  useEffect(() => {
    if (audioRef.current) audioRef.current.volume = volume;
  }, [volume]);
}
