import { useEffect, useRef } from 'react';

export function useAmbientSound(type, playing, volume) {
  const ctxRef = useRef(null);
  const nodesRef = useRef(null);

  useEffect(() => {
    if (!playing) {
      teardown();
      return;
    }
    setup(type);
    return teardown;
  }, [type, playing]);

  useEffect(() => {
    if (nodesRef.current?.gain) {
      nodesRef.current.gain.gain.value = volume;
    }
  }, [volume]);

  function setup(kind) {
    teardown();
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      const ctx = new Ctx();
      ctxRef.current = ctx;

      const bufferSize = 2 * ctx.sampleRate;
      const buffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
      const data = buffer.getChannelData(0);
      let lastOut = 0;
      for (let i = 0; i < bufferSize; i++) {
        const white = Math.random() * 2 - 1;
        lastOut = (lastOut + 0.02 * white) / 1.02;
        data[i] = lastOut * 3.5;
      }
      const noise = ctx.createBufferSource();
      noise.buffer = buffer;
      noise.loop = true;

      const filter = ctx.createBiquadFilter();
      const gain = ctx.createGain();
      gain.gain.value = volume;

      if (kind === "rain") {
        filter.type = "highpass";
        filter.frequency.value = 700;
      } else if (kind === "wind") {
        filter.type = "lowpass";
        filter.frequency.value = 500;
        const lfo = ctx.createOscillator();
        const lfoGain = ctx.createGain();
        lfo.frequency.value = 0.08;
        lfoGain.gain.value = 220;
        lfo.connect(lfoGain);
        lfoGain.connect(filter.frequency);
        lfo.start();
        nodesRef.current = { ctx, noise, filter, gain, lfo };
      } else if (kind === "water") {
        filter.type = "bandpass";
        filter.frequency.value = 900;
        filter.Q.value = 0.6;
      } else {
        filter.type = "lowpass";
        filter.frequency.value = 220;
      }

      noise.connect(filter);
      filter.connect(gain);
      gain.connect(ctx.destination);
      noise.start();

      nodesRef.current = { ...(nodesRef.current || {}), ctx, noise, filter, gain };
    } catch (e) {}
  }

  function teardown() {
    const n = nodesRef.current;
    if (n) {
      try { n.noise && n.noise.stop(); } catch (e) {}
      try { n.lfo && n.lfo.stop(); } catch (e) {}
      try { n.ctx && n.ctx.close(); } catch (e) {}
    }
    nodesRef.current = null;
  }

  useEffect(() => teardown, []);
}