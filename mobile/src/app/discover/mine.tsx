import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Platform, Pressable, StyleSheet, View } from 'react-native';

import { DiscoverClosed } from '@/components/DiscoverClosed';
import { SharedBoard } from '@/components/DiscoverCard';
import { shortDate } from '@/components/OutfitCard';
import { Row, Section } from '@/components/settings';
import { Button, Screen, TopBar, Txt } from '@/components/ui';
import { discoverMine, discoverUnblock, type MyShare, type MyShares as Mine } from '@/lib/api';
import { removeShare } from '@/lib/discoverStore';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { goBack, openTab } from '@/lib/openTab';
import { useDiscoverOpen } from '@/lib/serviceWatch';
import { R, S, makeStyles, useColors } from '@/lib/theme';

const THUMB = { width: 76, height: 101 };

/** "My shares": what each outfit got back, taking one down, and the people blocked. */
export default function MySharesScreen() {
  return useDiscoverOpen() ? <MyShares /> : <DiscoverClosed />;
}

function MyShares() {
  const C = useColors();
  const locale = useLocale();
  const styles = useStyles();
  const t = useT();
  const [data, setData] = useState<Mine | null>(null);
  const [error, setError] = useState(false);
  const load = useCallback(
    () =>
      discoverMine().then(
        (d) => {
          setData(d);
          setError(false);
        },
        () => setError(true),
      ),
    [],
  );
  useEffect(() => {
    void load();
  }, [load]);

  const remove = (id: string) => {
    const go = () => void removeShare(id).then(load, () => setError(true));
    if (Platform.OS === 'web') {
      if (globalThis.confirm?.(t.discoverRemoveConfirm)) go();
      return;
    }
    Alert.alert(t.discoverRemove, t.discoverRemoveConfirm, [
      { text: t.cancel, style: 'cancel' },
      { text: t.discoverRemove, style: 'destructive', onPress: go },
    ]);
  };

  return (
    <Screen>
      <TopBar onBack={() => goBack('/discover')} />
      <Txt v="h1" accessibilityRole="header">
        {t.myShares}
      </Txt>
      {error && (
        <View style={styles.state}>
          <Txt v="body" color={C.muted}>
            {t.discoverError}
          </Txt>
          <Button label={t.discoverRetry} kind="ghost" onPress={load} />
        </View>
      )}
      {!data && !error && (
        <View style={styles.state}>
          <ActivityIndicator color={C.muted} />
        </View>
      )}
      {data && (
        <>
          <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
            {data.banned ? t.mySharesBanned : fmt(t.mySharesLeft, { n: data.left })}
          </Txt>
          {data.shares.length === 0 ? (
            <View style={styles.state}>
              <Txt v="body" color={C.muted} style={{ textAlign: 'center' }}>
                {t.mySharesEmpty}
              </Txt>
              <Button label={t.discoverEmptyGo} kind="ghost" onPress={() => openTab('/saved')} />
            </View>
          ) : (
            <View style={styles.list}>
              {data.shares.map((s) => (
                <ShareRow key={s.id} share={s} onRemove={() => remove(s.id)} />
              ))}
            </View>
          )}
          {data.blocked.length > 0 && (
            <Section title={t.sharesBlocked}>
              {data.blocked.map((b) => (
                <Row
                  key={b.n}
                  label={[b.name || t.discoverNoName, !b.name && b.created ? shortDate(b.created * 1000, locale) : ''].filter(Boolean).join(' · ')}
                  right={
                    <Button
                      small
                      kind="ghost"
                      label={t.sharesUnblock}
                      onPress={() => void discoverUnblock(b.n).then(load, () => setError(true))}
                    />
                  }
                />
              ))}
            </Section>
          )}
        </>
      )}
    </Screen>
  );
}

function ShareRow({ share: s, onRemove }: { share: MyShare; onRemove: () => void }) {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const gone = s.status === 'removed';
  const nums = [
    [t.sharesLikes, s.likes],
    [t.sharesSaves, s.saves],
    [t.sharesWears, s.wears],
  ] as const;
  return (
    <View style={styles.row}>
      <Pressable
        disabled={s.status !== 'live'}
        accessibilityRole="button"
        accessibilityLabel={s.title}
        onPress={() => router.push({ pathname: '/discover/[id]', params: { id: s.id } })}
        style={({ pressed }) => [styles.thumb, pressed && { opacity: 0.8 }, gone && { opacity: 0.45 }]}>
        {s.thumb ? (
          <Image source={{ uri: s.thumb }} style={StyleSheet.absoluteFill} contentFit="cover" contentPosition="top" />
        ) : (
          <SharedBoard items={s.items} max={4} {...THUMB} />
        )}
      </Pressable>
      <View style={{ flex: 1, minWidth: 0 }}>
        <Txt v="title" numberOfLines={1}>
          {s.title}
        </Txt>
        <Txt v="tiny" color={C.muted}>
          {[shortDate(s.created * 1000, locale), t.shareStatus[s.status], s.author].filter(Boolean).join(' · ')}
        </Txt>
        {!gone && (
          <View style={styles.nums}>
            {nums.map(([label, n]) => (
              <View key={label} accessible accessibilityLabel={`${label}: ${n}`}>
                <Txt v="h3">{n}</Txt>
                <Txt v="tiny" color={C.muted}>
                  {label}
                </Txt>
              </View>
            ))}
          </View>
        )}
        {!gone && (
          <Pressable accessibilityRole="button" accessibilityLabel={`${t.discoverRemove}: ${s.title}`} onPress={onRemove} style={styles.remove}>
            <Txt v="small" color={C.muted} style={{ textDecorationLine: 'underline' }}>
              {t.discoverRemove}
            </Txt>
          </Pressable>
        )}
      </View>
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    state: { alignItems: 'center', gap: S.lg, paddingVertical: S.xxl },
    list: { marginTop: S.lg, borderTopWidth: 1, borderTopColor: C.rule },
    row: { flexDirection: 'row', gap: S.lg, paddingVertical: S.lg, borderBottomWidth: 1, borderBottomColor: C.rule },
    thumb: { ...THUMB, borderRadius: R.board, overflow: 'hidden', backgroundColor: C.board },
    nums: { flexDirection: 'row', gap: S.xl, marginTop: S.md },
    remove: { minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start' },
  }),
);
