// The style quiz while it is being taken (kept in memory only): shared by the quiz and its result.
import { router } from 'expo-router';
import { create } from 'zustand';

import { STYLE_PREVIEW, stylesFor } from './catalog';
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

export const upcomingCard = (fit: Fit, answers: Answered[]) => nextCard(answers, cardsFor(fit, stylesFor(fit), STYLE_PREVIEW), stylesFor(fit));

/** Saves an answer on top of `before`; returns the next card, or null when the quiz is finished. */
export function saveAnswer(fit: Fit, before: Answered[], card: QuizCard, answer: Answer): QuizCard | null {
  const answers = [...before, { card, answer }];
  undoTo(fit, answers);
  return upcomingCard(fit, answers);
}

export const undoTo = (fit: Fit, answers: Answered[]) => useQuiz.setState((s) => ({ fit, answers, edited: null, turn: s.turn + 1 }));

/** The welcome step that offers the quiz; the quiz goes on to the step after it. */
export const QUIZ_STEP = '/welcome/style';

/** Takes the quiz. From the settings and Profile the clothing section is asked first and it comes back there; in the welcome steps it was just chosen. */
export function openQuiz(from: typeof QUIZ_STEP | '/settings/style' | '/profile') {
  resetQuiz();
  router.push({ pathname: from === QUIZ_STEP ? '/welcome/quiz' : '/welcome', params: { from } });
}

/** What the last intro page was answered with: the quiz now ("Stilini bul"), not now ("Daha sonra"), or nothing (the intro was skipped). */
export type QuizWish = 'now' | 'later' | null;
let wish: QuizWish = null;
export const setQuizWish = (w: QuizWish) => {
  wish = w;
};

/** The step after the first questions: the quiz is offered, unless the intro already got an answer to that. */
export function goToQuizStep() {
  if (wish === 'later') router.push('/welcome/cut');
  else if (wish === 'now' && !useStore.getState().profile.styleWeights) openQuiz(QUIZ_STEP);
  else router.push(QUIZ_STEP);
}
