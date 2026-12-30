import { router } from 'expo-router';
import { useState } from 'react';

import { Intro } from '@/components/Intro';
import { setQuizWish, type QuizWish } from '@/lib/quizStore';
import { useSession } from '@/lib/session';
import { useStore } from '@/lib/store';

/** The first opening: the intro pages, then the questions (app/welcome, up to its `day` step). */
export default function Onboarding() {
  const setProfile = useStore((s) => s.setProfile);
  const signedIn = useSession((s) => !!s.token);
  const [page, setPage] = useState(0);
  const questions = (wish: QuizWish) => {
    setQuizWish(wish);
    router.push('/welcome?intro=1');
  };
  return (
    <Intro
      page={page}
      onPage={setPage}
      onSkip={() => questions(null)}
      onQuiz={() => questions('now')}
      onLater={() => questions('later')}
      onLogin={
        signedIn
          ? undefined
          : () => {
              // returning user on a new device: their saved profile comes back after signing in
              setQuizWish(null);
              useSession.setState({ authMode: 'login', skippedWelcome: true });
              setProfile({ onboarded: true });
            }
      }
    />
  );
}
