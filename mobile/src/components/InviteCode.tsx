import { useEffect, useState } from 'react';
import { Platform, StyleSheet, TextInput, View } from 'react-native';

import { Button, Txt } from './ui';
import { checkInvite, type CodeAnswer } from '@/lib/api';
import { readText } from '@/lib/clipboard';
import { useT } from '@/lib/i18n';
import { cleanCode, codeFrom, plain, wholeCode } from '@/lib/invite';
import { F, R, S, makeStyles, useColors } from '@/lib/theme';

/** Whether a friend's code works. While it is being asked, or if it can't be, nothing is said: the code is sent all the same. */
export function useCodeAnswer(code: string): CodeAnswer | null {
  const [asked, setAsked] = useState<{ code: string; answer: CodeAnswer } | null>(null);
  useEffect(() => {
    if (!wholeCode(code)) return;
    let live = true;
    const wait = setTimeout(() => {
      checkInvite(code)
        .then((answer) => live && setAsked({ code, answer }))
        .catch(() => {});
    }, 300);
    return () => {
      live = false;
      clearTimeout(wait);
    };
  }, [code]);
  return asked?.code === code ? asked.answer : null;
}

/** The field for a friend's code, with "Paste" beside it and what the code brings below. */
export function InviteCode({ value, onChange, gone, error }: { value: string; onChange: (code: string) => void; gone: string; error?: string | null }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const [failed, setFailed] = useState(false);
  const answer = useCodeAnswer(value);

  const paste = async () => {
    const code = codeFrom(await readText());
    setFailed(!code);
    if (code) onChange(code);
  };
  const bad = !!error || failed || answer?.valid === false;
  const said = error ?? (failed ? t.pasteFailed : !answer ? null : !answer.valid ? gone : answer.images ? plain(t.invitePromise, { n: answer.images, m: answer.invites }) : t.inviteAdded);

  return (
    <View style={{ gap: 6 }}>
      <Txt v="smallSemi" color={C.textDim}>
        {t.inviteField}
      </Txt>
      <View style={styles.row}>
        <TextInput
          keyboardAppearance={C.scheme}
          value={value}
          onChangeText={(v) => {
            setFailed(false);
            onChange(codeFrom(v) ?? cleanCode(v));
          }}
          placeholder="ABC234"
          placeholderTextColor={C.textFaint}
          autoCapitalize="characters"
          autoCorrect={false}
          autoComplete="off"
          style={styles.input}
          accessibilityLabel={t.inviteField}
        />
        <Button label={t.paste} kind="ghost" onPress={paste} />
      </View>
      {said && (
        <Txt v="small" color={bad ? C.text : C.textDim} accessibilityLiveRegion="polite">
          {said}
        </Txt>
      )}
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    row: { flexDirection: 'row', gap: S.sm, alignItems: 'center' },
    input: {
      flex: 1,
      minWidth: 0,
      height: 52,
      paddingHorizontal: 16,
      borderRadius: R.input,
      backgroundColor: C.surface,
      color: C.text,
      fontFamily: F.body,
      fontSize: 16,
      letterSpacing: 2,
      ...(Platform.OS === 'web' ? ({ outlineStyle: 'none' } as object) : null),
    },
  }),
);
