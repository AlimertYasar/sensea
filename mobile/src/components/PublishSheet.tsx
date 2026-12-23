import Feather from '@expo/vector-icons/Feather';
import { router } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, useWindowDimensions, View } from 'react-native';

import { ApiError } from '@/lib/api';
import { previewOf } from '@/lib/discover';
import { draftFor, publish, shownName } from '@/lib/discoverStore';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { reportError, track } from '@/lib/monitoring';
import { R, S, makeStyles, useColors } from '@/lib/theme';
import type { Entry } from '@/lib/types';
import { DiscoverCard } from './DiscoverCard';
import { Button, Sheet, tap, Txt } from './ui';

/** "Share in Discover": how the outfit will look in the feed, with or without a name, then one press. */
export function PublishSheet({ entry, index, open, onClose }: { entry: Entry; index: number; open: boolean; onClose: () => void }) {
  const t = useT();
  return (
    <Sheet visible={open} onClose={onClose} title={t.shareDiscover}>
      <Body key={`${entry.id}:${index}`} entry={entry} index={index} onClose={onClose} />
    </Sheet>
  );
}

function Body({ entry, index, onClose }: { entry: Entry; index: number; onClose: () => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const { width } = useWindowDimensions();
  const [name] = useState(shownName);
  const [named, setNamed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<'live' | 'pending' | null>(null);
  const id = entry.published?.[index];
  const draft = useMemo(() => draftFor(entry, index, named, locale), [entry, index, named, locale]);
  useEffect(() => {
    track('share_open');
  }, []);
  if (!draft) return null;
  const ownPieces = draft.items.some((i) => i.own);

  const go = async () => {
    setBusy(true);
    setError(null);
    try {
      const r = await publish(entry, index, draft);
      setDone(r.status === 'pending' ? 'pending' : 'live');
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'server';
      if (code === 'server') reportError(e);
      setError(t.shareErr[code] ?? (code === 'network' ? t.errNetwork : code === 'rate' ? t.errRate : t.errGeneric));
    } finally {
      setBusy(false);
    }
  };
  const see = () => {
    onClose();
    if (id) router.push({ pathname: '/discover/[id]', params: { id } });
  };

  const options = [
    { on: !named, label: t.shareAnon, hint: t.shareAnonHint, off: false, pick: () => setNamed(false) },
    { on: named, label: t.shareNamed, hint: name ? fmt(t.shareNamedAs, { name }) : t.shareNamedNone, off: !name, pick: () => setNamed(true) },
  ];
  const shared = !!(done || id);
  // the button stays in view under the scrolling part, however small the phone
  return (
    <>
      <ScrollView showsVerticalScrollIndicator={false} style={{ flexShrink: 1 }}>
        <View style={styles.preview} pointerEvents="none" accessible accessibilityLabel={t.sharePreview}>
          <DiscoverCard share={previewOf(draft, name || null)} width={Math.min(190, Math.round(width * 0.435))} />
        </View>
        <Txt v="tiny" color={C.muted} style={{ textAlign: 'center', marginTop: S.sm }}>
          {t.sharePreview}
        </Txt>

        {shared ? (
          <View style={{ marginTop: S.xl }}>
            <Txt v="body" style={{ textAlign: 'center' }} accessibilityLiveRegion="polite">
              {done === 'pending' ? t.sharePending : done ? t.shareDone : t.shareAlready}
            </Txt>
          </View>
        ) : (
          <>
            <View accessibilityRole="radiogroup" style={styles.options}>
              {options.map((o) => (
                <Pressable
                  key={o.label}
                  accessibilityRole="radio"
                  accessibilityState={{ checked: o.on, disabled: o.off }}
                  aria-checked={o.on}
                  disabled={o.off || busy}
                  onPress={() => {
                    tap();
                    o.pick();
                  }}
                  style={({ pressed }) => [styles.option, o.on && styles.optionOn, o.off && { opacity: 0.55 }, pressed && { opacity: 0.7 }]}>
                  <View style={{ flex: 1 }}>
                    <Txt v="title">{o.label}</Txt>
                    <Txt v="tiny" color={C.muted}>
                      {o.hint}
                    </Txt>
                  </View>
                  {o.on && <Feather name="check" size={18} color={C.accent} />}
                </Pressable>
              ))}
            </View>
            <Txt v="small" color={C.muted} style={{ marginTop: S.lg }}>
              {t.shareWhat}
            </Txt>
            {ownPieces && (
              <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
                {t.shareWardrobe}
              </Txt>
            )}
          </>
        )}
      </ScrollView>
      {!shared && (busy || error) && (
        <Txt v="small" color={error ? C.danger : C.muted} style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
          {error ?? t.shareChecking}
        </Txt>
      )}
      <Button label={shared ? t.shareSee : t.shareGo} onPress={shared ? see : go} loading={busy} style={{ marginTop: S.lg }} />
    </>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    preview: { alignItems: 'center', paddingVertical: S.sm },
    options: { marginTop: S.lg, gap: S.sm },
    option: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: S.md,
      minHeight: 60,
      paddingHorizontal: S.lg,
      paddingVertical: S.sm,
      borderRadius: R.panel,
      borderWidth: 1,
      borderColor: C.rule,
    },
    optionOn: { borderColor: C.accent, backgroundColor: C.accentSoft },
  }),
);
