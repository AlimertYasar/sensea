import Feather from '@expo/vector-icons/Feather';
import { LinearGradient } from 'expo-linear-gradient';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, Alert, Platform, Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';

import { AiTag, SharedBoard } from '@/components/DiscoverCard';
import { LookGallery } from '@/components/LookGallery';
import { MoodLight } from '@/components/MoodLight';
import { ShareReportSheet } from '@/components/ReportSheet';
import { Button, Chip, GlowDot, IconButton, Panel, Screen, tap, TopBar, Txt } from '@/components/ui';
import { ApiError, discoverShare } from '@/lib/api';
import { EMOTION_COLOR, EMOTIONS } from '@/lib/catalog';
import { outfitOf, savedCopy, shareFromCopy, withOwnFeeling, wornToday, type Share } from '@/lib/discover';
import { block, letGo, like, putShare, remix, removeShare, save, showLess, useDiscover, wear } from '@/lib/discoverStore';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { hasFeeling } from '@/lib/journal';
import { moodsOf, seedOf } from '@/lib/moodLight';
import { goBack } from '@/lib/openTab';
import { useStore } from '@/lib/store';
import { HEART, R, S, lit, makeStyles, rimOf, useColors } from '@/lib/theme';
import { wornOrder } from '@/lib/tray';

type State = 'loading' | 'ready' | 'gone' | 'error';

/** Asks before something that can't be taken back with the same press. */
function confirm(title: string, body: string, yes: string, no: string, go: () => void) {
  if (Platform.OS === 'web') {
    if (globalThis.confirm?.(body)) go();
    return;
  }
  Alert.alert(title, body, [
    { text: no, style: 'cancel' },
    { text: yes, style: 'destructive', onPress: go },
  ]);
}

/** One shared outfit. `e` is the user's own copy: it stands in when the share has been taken down. */
export default function SharedOutfit() {
  const t = useT();
  const { id, e } = useLocalSearchParams<{ id: string; e?: string }>();
  const cached = useDiscover((d) => d.shares[id]);
  const entries = useStore((s) => s.entries);
  const copy = useMemo(() => entries.find((x) => x.id === e && x.discover) ?? entries.find((x) => x.discover?.id === id && x.discover.kind !== 'remix'), [entries, e, id]);
  const [state, setState] = useState<State>(cached ? 'ready' : 'loading');
  const [round, setRound] = useState(0);

  useEffect(() => {
    let live = true;
    discoverShare(id)
      .then((s) => {
        putShare(s);
        if (live) setState('ready');
      })
      .catch((err) => {
        const gone = err instanceof ApiError && err.code === 'gone';
        if (gone) useStore.getState().forgetPublished(id); // the user's own outfit can be shared again
        if (live) setState((was) => (gone ? 'gone' : was === 'ready' ? was : 'error'));
      });
    return () => {
      live = false;
    };
  }, [id, round]);

  const share = state === 'gone' || (state === 'error' && !cached) ? (copy ? shareFromCopy(copy) : null) : cached;
  if (share) return <Detail key={share.id} share={share} gone={state === 'gone'} offline={state !== 'ready'} />;
  return (
    <Screen>
      <TopBar onBack={() => goBack('/discover')} />
      <View style={{ alignItems: 'center', gap: S.lg, paddingVertical: S.xxxl }}>
        {state === 'loading' ? (
          <ActivityIndicator />
        ) : (
          <>
            <Txt v="body" style={{ textAlign: 'center' }}>
              {state === 'gone' ? t.discoverGone : t.discoverError}
            </Txt>
            {state === 'error' && (
              <Button
                label={t.discoverRetry}
                kind="ghost"
                onPress={() => {
                  setState('loading');
                  setRound(round + 1);
                }}
              />
            )}
          </>
        )}
      </View>
    </Screen>
  );
}

function Detail({ share: s, gone, offline }: { share: Share; gone: boolean; offline: boolean }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const { width } = useWindowDimensions();
  const tier = useStore((st) => st.tier);
  const wardrobeN = useStore((st) => st.wardrobe.length);
  const entries = useStore((st) => st.entries);
  const applyCopy = useStore((st) => st.applyCopy);
  const [menu, setMenu] = useState(false);
  const [reporting, setReporting] = useState(false);
  const [busy, setBusy] = useState<'remix' | 'wear' | null>(null);
  const [note, setNote] = useState<{ at: 'top' | 'wear' | 'remix'; text: string; bad?: boolean } | null>(null);

  const lead = s.emotions[0]?.key ?? 'calm';
  const today = wornToday(entries, s.id);
  const saved = s.saved || !!savedCopy(entries, s.id);
  const outfit = useMemo(() => outfitOf(s, t.garment), [s, t]);
  const pieces = wornOrder(s.items);
  const boardW = Math.min(width, 640) - S.gutter * 2;
  const lightH = 120;
  const fail = (at: 'top' | 'wear' | 'remix') => setNote({ at, text: t.errGeneric, bad: true });
  const away = () => goBack('/discover');

  const doSave = async () => {
    setNote(null);
    if (offline) {
      // only the copy is left: taking it out of "Saved" is all there is to do
      const mine = savedCopy(entries, s.id);
      if (mine) {
        letGo([mine]);
        useStore.getState().removeEntries([mine.id]);
        away();
      }
      return;
    }
    try {
      const on = !saved;
      await save(s, on, t.garment);
      if (on) setNote({ at: 'top', text: t.discoverSaveNote });
    } catch {
      fail('top');
    }
  };
  const doWear = async () => {
    setNote(null);
    setBusy('wear');
    try {
      const on = !today;
      await wear(s, on, t.garment);
      if (on) setNote({ at: 'wear', text: t.discoverWearNote });
    } catch {
      fail('wear');
    } finally {
      setBusy(null);
    }
  };
  const doRemix = async () => {
    setNote(null);
    if (tier !== 'plus') return router.push('/paywall');
    if (!wardrobeN) return setNote({ at: 'remix', text: t.discoverRemixEmpty });
    setBusy('remix');
    try {
      const id = await remix(s, locale);
      router.push({ pathname: '/result/[id]', params: { id } });
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'server';
      if (code === 'plus') router.push('/paywall');
      else setNote({ at: 'remix', bad: true, text: code === 'REMIX_FAILED' ? t.discoverRemixFail : code === 'daily' ? t.errDaily : code === 'network' ? t.errNetwork : t.errGeneric });
    } finally {
      setBusy(null);
    }
  };

  const items: { icon: keyof typeof Feather.glyphMap; label: string; press: () => void }[] = s.mine
    ? [
        {
          icon: 'trash-2',
          label: t.discoverRemove,
          press: () =>
            confirm(t.discoverRemove, t.discoverRemoveConfirm, t.discoverRemove, t.cancel, () => {
              removeShare(s.id).then(away, () => fail('top'));
            }),
        },
      ]
    : [
        { icon: 'eye-off', label: t.discoverLess, press: () => void showLess(s).then(() => setNote({ at: 'top', text: t.discoverLessDone }), () => fail('top')) },
        { icon: 'flag', label: t.report, press: () => setReporting(true) },
        ...(s.author
          ? [
              {
                icon: 'slash' as const,
                label: t.discoverBlock,
                press: () => confirm(t.discoverBlock, fmt(t.discoverBlockConfirm, { name: s.author! }), t.discoverBlock, t.cancel, () => void block(s).then(away, () => fail('top'))),
              },
            ]
          : []),
      ];

  const tags = [
    ...s.styles.map((k) => t.style[k]),
    t.occasion[s.occasion],
    s.weather ? `${s.weather.temp_c}°C, ${t.condition[s.weather.condition].toLocaleLowerCase(locale)}` : null,
    s.fit === 'unisex' ? null : t.fit[s.fit],
  ].filter(Boolean) as string[];

  return (
    <Screen edges={['top', 'bottom']}>
      <TopBar
        onBack={away}
        right={
          <>
            {!s.mine && (
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={saved ? t.discoverSaved : t.discoverSave}
                accessibilityState={{ selected: saved }}
                aria-pressed={saved}
                onPress={() => {
                  tap();
                  void doSave();
                }}
                style={({ pressed }) => [styles.icon, pressed && { opacity: 0.6 }]}>
                <Feather name="bookmark" size={22} color={saved ? C.accent : C.ink} />
              </Pressable>
            )}
            {!offline && <IconButton icon="more-horizontal" label={t.more} onPress={() => setMenu(!menu)} />}
          </>
        }
      />
      {menu && (
        <Panel padded={false} style={styles.menu}>
          {items.map(({ icon, label, press }, i) => (
            <Pressable
              key={label}
              accessibilityRole="button"
              onPress={() => {
                setMenu(false);
                press();
              }}
              style={({ pressed }) => [styles.menuItem, i > 0 && styles.menuRule, pressed && { opacity: 0.7 }]}>
              <Feather name={icon} size={18} color={C.ink} />
              <Txt v="body">{label}</Txt>
            </Pressable>
          ))}
        </Panel>
      )}
      {(gone || note?.at === 'top') && (
        <Txt v="small" color={note?.bad ? C.danger : C.muted} style={{ marginBottom: S.md }} accessibilityLiveRegion="polite">
          {note?.at === 'top' ? note.text : t.discoverGoneCopy}
        </Txt>
      )}

      {s.image ? (
        <View>
          <LookGallery model={s.image} outfit={outfit} pieces={s.items.map((i) => i.image ?? null)} own={{}} />
          <AiTag style={styles.ai} />
        </View>
      ) : (
        <View style={styles.board}>
          <MoodLight moods={moodsOf(s.emotions)} seed={seedOf(s.id)} horizon={0.6} height={lightH} />
          <SharedBoard items={s.items} width={boardW} height={Math.round(boardW * 0.9)} />
        </View>
      )}

      <View style={styles.feeling}>
        <GlowDot color={EMOTION_COLOR[lead]} />
        <Txt v="smallSemi" color={C.muted}>
          {t.emotion[lead]}
        </Txt>
      </View>
      <Txt v="h1" accessibilityRole="header" style={{ marginTop: S.xs }}>
        {s.title}
      </Txt>
      {!offline && (
        <Txt v="small" color={C.muted} style={{ marginTop: S.xs }}>
          {s.mine ? t.discoverMineTag : s.author ? fmt(t.discoverBy, { name: s.author }) : t.discoverByNone}
        </Txt>
      )}
      <View style={styles.tags}>
        {tags.map((x) => (
          <View key={x} style={styles.tag}>
            <Txt v="small">{x}</Txt>
          </View>
        ))}
      </View>

      {!offline && (
        <View style={styles.counts}>
          <Pressable
            disabled={s.mine}
            accessibilityRole="button"
            accessibilityLabel={`${t.discoverLike}, ${fmt(t.discoverLikes, { n: s.likes })}`}
            accessibilityState={{ selected: s.liked }}
            aria-pressed={s.liked}
            onPress={() => {
              tap();
              like(s).catch(() => fail('top'));
            }}
            style={({ pressed }) => [styles.like, pressed && { opacity: 0.6 }]}>
            <Feather name="heart" size={20} color={s.liked ? HEART : C.ink} />
            <Txt v="bodySemi">{fmt(t.discoverLikes, { n: s.likes })}</Txt>
          </Pressable>
          {s.wears > 0 && (
            <Txt v="small" color={C.muted} style={{ flexShrink: 1 }}>
              {fmt(t.discoverWears, { n: s.wears })}
            </Txt>
          )}
        </View>
      )}

      {!s.mine && !offline && (
        <>
          <Button
            label={today ? t.discoverWearing : t.discoverWear}
            icon={today ? 'check' : undefined}
            kind={today ? 'ghost' : 'primary'}
            loading={busy === 'wear'}
            onPress={doWear}
            style={{ marginTop: S.md }}
          />
          {note?.at === 'wear' && (
            <Txt v="small" color={note.bad ? C.danger : C.muted} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
              {note.text}
            </Txt>
          )}
        </>
      )}
      {today && (
        <View style={{ marginTop: S.lg }}>
          <Txt v="smallSemi" color={C.muted}>
            {t.discoverFelt}
          </Txt>
          <View style={styles.felt}>
            {EMOTIONS.map((k) => (
              <Chip
                key={k}
                label={t.emotion[k]}
                dot={EMOTION_COLOR[k]}
                selected={hasFeeling(today) && today.rec.dominant === k}
                onPress={() => applyCopy({ patch: withOwnFeeling(today, k) })}
              />
            ))}
          </View>
        </View>
      )}
      {!s.mine && !offline && (
        <>
          <Button label={t.discoverRemix} kind="ghost" icon={tier === 'plus' ? undefined : 'lock'} loading={busy === 'remix'} onPress={doRemix} style={{ marginTop: S.md }} />
          <Txt v="small" color={note?.at === 'remix' && note.bad ? C.danger : C.muted} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
            {note?.at === 'remix' ? note.text : t.discoverRemixHint}
          </Txt>
        </>
      )}

      <Txt v="h2" accessibilityRole="header" style={{ marginTop: S.xxl, marginBottom: S.md }}>
        {t.piecesTitle}
      </Txt>
      {pieces.map((it, i) => (
        <View key={`${i}-${it.type}`} style={styles.piece}>
          <View style={[styles.cap, { backgroundColor: it.color_hex }, rimOf(C, it.color_hex)]}>
            <LinearGradient colors={[C.capHi, 'transparent', C.capLo]} style={[StyleSheet.absoluteFill, { borderRadius: 999 }]} pointerEvents="none" />
          </View>
          <View style={{ flex: 1, minWidth: 0 }}>
            <Txt v="title" numberOfLines={2}>
              {it.name || t.garment[it.type] || it.type}
            </Txt>
            <Txt v="small" color={C.muted} numberOfLines={1}>
              {it.color_name}
            </Txt>
          </View>
        </View>
      ))}
      <ShareReportSheet id={s.id} open={reporting} onClose={() => setReporting(false)} />
    </Screen>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    icon: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center' },
    menu: { position: 'absolute', right: S.gutter, top: 60, zIndex: 10, minWidth: 240, paddingVertical: S.xs },
    menuItem: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 48, paddingHorizontal: S.lg },
    menuRule: { borderTopWidth: 1, borderTopColor: C.rule },
    ai: { position: 'absolute', left: S.md, top: S.md },
    board: { borderRadius: R.panel, overflow: 'hidden' },
    feeling: { flexDirection: 'row', alignItems: 'center', gap: S.sm, marginTop: S.xl },
    tags: { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md },
    tag: { paddingHorizontal: 12, paddingVertical: 5, borderRadius: R.pill, borderWidth: 1, borderColor: C.rule },
    counts: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: S.md, marginTop: S.md },
    like: { flexDirection: 'row', alignItems: 'center', gap: S.sm, minHeight: 44 },
    felt: { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm },
    piece: { flexDirection: 'row', alignItems: 'center', gap: S.md, paddingVertical: S.md, borderTopWidth: 1, borderTopColor: C.rule },
    cap: { width: 36, height: 36, borderRadius: 999, overflow: 'hidden', ...lit(C, 'part'), borderTopWidth: 0 },
  }),
);
