// The style quiz while it is being taken (kept in memory only): shared by the quiz and its result.
import { router } from 'expo-router';
import { create } from 'zustand';

import { FITS, STYLES, STYLE_PREVIEW } from './catalog';
import { useStore } from './store';
import { cardsFor, nextCard, type Answer, type Answered, type QuizCard, type Weights } from './styleQuiz';
import type { Fit, Style } from './types';

interface QuizState {
  /** the clothing section the answers belong to; another section means other cards, so it starts over */
  fit: Fit | null;
  answers: Answered[];
  /** the result after "Edit"; null = straight from the answers */
  edited: { weights: Weights; styles: Style[] } | null;
  /** goes up whenever a card is answered or taken back: the same card coming back is a new card on the screen */
  turn: number;
}

const EMPTY: QuizState = { fit: null, answers: [], edited: null, turn: 0 };
export const useQuiz = create<QuizState>()(() => EMPTY);

export const resetQuiz = () => useQuiz.setState(EMPTY);

const NONE: Answered[] = [];
/** The answers given for this section so far. */
export const useAnswers = (fit: Fit) => useQuiz((s) => (s.fit === fit ? s.answers : NONE));

export const upcomingCard = (fit: Fit, answers: Answered[]) => nextCard(answers, cardsFor(fit, STYLES, STYLE_PREVIEW), STYLES);

/** Saves an answer on top of `before`; returns the next card, or null when the quiz is finished. */
export function saveAnswer(fit: Fit, before: Answered[], card: QuizCard, answer: Answer): QuizCard | null {
  const answers = [...before, { card, answer }];
  undoTo(fit, answers);
  return upcomingCard(fit, answers);
}

export const undoTo = (fit: Fit, answers: Answered[]) => useQuiz.setState((s) => ({ fit, answers, edited: null, turn: s.turn + 1 }));

/** Takes the quiz (from the end of the intro or the settings) and comes back to `from`. */
export function openQuiz(from: '/onboarding' | '/settings/style') {
  resetQuiz();
  router.push({ pathname: FITS.includes(useStore.getState().profile.fit) ? '/welcome/quiz' : '/welcome', params: { from } });
}
