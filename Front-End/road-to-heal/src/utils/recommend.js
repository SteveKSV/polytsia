import { TEXTS } from '../constants/texts';

export function scoreText(text, mood) {
  return (
    mood.anxiety * text.calming +
    mood.sadness * text.comforting +
    mood.fatigue * text.grounding +
    (10 - mood.energy) * text.energizing
  );
}

export function recommend(mood, count = 3) {
  return [...TEXTS]
    .map((t) => ({ ...t, score: scoreText(t, mood) }))
    .sort((a, b) => b.score - a.score)
    .slice(0, count);
}