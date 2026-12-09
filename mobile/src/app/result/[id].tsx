import Feather from '@expo/vector-icons/Feather';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Linking, Platform, Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';

import { hasPieces, LookGallery } from '@/components/LookGallery';
import { OutfitBoard } from '@/components/OutfitBoard';
import { AskFriends } from '@/components/AskFriends';
import { ReportLink, ReportSheet } from '@/components/ReportSheet';
import { ShareSheet } from '@/components/ShareCard';
import { Button, IconButton, Screen, Segmented, tap, TopBar, Txt } from '@/components/ui';
import { ApiError, renderOutfit, swapPiece } from '@/lib/api';
import { EMOTION_COLOR } from '@/lib/catalog';
import { splitLeak } from '@/lib/format';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { resizeToBase64, saveJpeg } from '@/lib/media';
import { reportError, track } from '@/lib/monitoring';
import { useStore } from '@/lib/store';
import { shouldOfferTrial } from '@/lib/trialOffer';
import { F, makeStyles, R, readableOn, S, T, useColors, withAlpha } from '@/lib/theme';
import { useGenerate } from '@/lib/useGenerate';
import { buildPrefs } from '@/lib/prefs';
import { wardrobePayload } from '@/lib/wear';

/** A fresh seed per swap so repeated taps give different alternatives. */
const newSeed = () => Math.floor(Math.random() * 1e6);

export default function Result() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const locale = useLocale();
  const pct = (v: number) => (locale === 'tr' ? `%${Math.round(v * 100)}` : `${Math.round(v * 100)}%`);
  const { id, auto, o } = useLocalSearchParams<{ id: string; auto?: string; o?: string }>();
  const entry = useStore((s) => s.entries.find((e) => e.id === id));
  const toggleFavorite = useStore((s) => s.toggleFavorite);
  const setFeedback = useStore((s) => s.setFeedback);
  const setWorn = useStore((s) => s.setWorn);
  const [idx, setIdx] = useState(() => (o === '1' ? 1 : 0)); // opened from Saved on the second outfit
  const [rendering, setRendering] = useState(false);
  const [renderMsg, setRenderMsg] = useState<string | null>(null);
  const [sharing, setSharing] = useState(false);
  const [thanks, setThanks] = useState(false);
  const [swapping, setSwapping] = useState<number | null>(null);
  const [swapMsg, setSwapMsg] = useState<string | null>(null);
  const [mixOpen, setMixOpen] = useState(false);
  const [menu, setMenu] = useState(false);
  const [reporting, setReporting] = useState<'image' | 'text' | null>(null);
  const { width } = useWindowDimensions();
  const narrow = Math.min(width, 640) < 370; // iPhone SE and smaller: stack the columns
  const replaceItem = useStore((s) => s.replaceItem);
  const { generate, loading, error } = useGenerate();
  const tier = useStore((s) => s.tier);
  const fit = useStore((s) => s.profile.fit);
  const installId = useStore((s) => s.installId);
  const setRender = useStore((s) => s.setRender);
  const wardrobe = useStore((s) => s.wardrobe);
  const photos = useMemo(() => Object.fromEntries(wardrobe.map((w) => [w.id, w.photoUri])), [wardrobe]);
  const cutouts = useMemo(
    () => Object.fromEntries(wardrobe.filter((w) => w.cutoutUri).map((w) => [w.id, w.cutoutUri!])),
    [wardrobe],
  );

  useEffect(() => {
    track('result_view');
  }, []);

  const [showDraw, setShowDraw] = useState(false);

  if (!entry) {
    return (
      <Screen>
        <View style={styles.header}>
          <IconButton icon="x" label="Close" onPress={() => router.back()} />
        </View>
        <Txt v="body" color={C.textDim} style={{ marginTop: S.xl }}>
          {t.errGeneric}
        </Txt>
      </Screen>
    );
  }

  const { rec } = entry;
  const outfit = rec.outfits[Math.min(idx, rec.outfits.length - 1)];
  const saved = entry.favorite === idx;
  const fb = entry.feedback?.[idx];
  const worn = entry.worn === idx;
  const domColor = EMOTION_COLOR[rec.dominant];
  const shown = rec.emotions.filter((e) => e.score >= 0.06).slice(0, 4);
  const palette = idx === 1 && rec.lift_palette?.length ? rec.lift_palette : rec.palette;
  const removeThis = () => {
    const go = () => {
      useStore.getState().removeEntries([entry.id]);
      track('entries_deleted');
      if (router.canGoBack()) router.back();
      else router.replace('/journal');
    };
    if (Platform.OS === 'web') {
      if (globalThis.confirm?.(t.deleteOneConfirm)) go();
      return;
    }
    Alert.alert(t.deleteTitle, t.deleteOneConfirm, [
      { text: t.cancel, style: 'cancel' },
      { text: t.delete, style: 'destructive', onPress: go },
    ]);
  };
  const renderUri = entry.renders?.[idx];
  const text = splitLeak(outfit.why ?? '', outfit.tip);

  const giveFeedback = (v: 'like' | 'dislike') => {
    tap();
    const next = fb === v ? null : v;
    setFeedback(entry.id, idx, next);
    if (next) {
      track(next === 'like' ? 'outfit_like' : 'outfit_dislike');
      setThanks(true);
    }
  };

  const toggleWorn = () => {
    tap();
    setWorn(entry.id, idx);
    if (!worn) {
      track('outfit_worn');
      setThanks(true);
    }
  };

  const doRender = async () => {
    setRendering(true);
    setRenderMsg(null);
    try {
      let refs: { wardrobe_id: string; image_b64: string }[] | undefined;
      if (tier === 'plus' && (entry.mode === 'wardrobe' || rec.uses_wardrobe)) {
        const owned = outfit.items.filter((i) => i.wardrobe_id && photos[i.wardrobe_id]).slice(0, 4);
        refs = await Promise.all(
          owned.map(async (i) => ({
            wardrobe_id: i.wardrobe_id!,
            image_b64: (await resizeToBase64(photos[i.wardrobe_id!], 512, 0.7)).base64,
          })),
        );
        if (!refs.length) refs = undefined;
      }
      // after a swap the other pieces' shots are still right: only the model and the changed piece are redrawn
      const kept = entry.pieces?.[idx];
      const missing = kept && kept.length === outfit.items.length && kept.some(Boolean)
        ? outfit.items.map((_, i) => i).filter((i) => !kept[i])
        : undefined;
      const r = await renderOutfit(
        { outfit, fit, dominant: rec.dominant, locale, refs, pieces: true, piece_indexes: missing },
        installId,
      );
      const stamp = Date.now().toString(36);
      const shots = outfit.items.map((_, i) => {
        const p = r.pieces?.[i];
        return p ? saveJpeg('renders', `${entry.id}-${idx}-p${i}-${stamp}`, p) : (missing ? (kept?.[i] ?? null) : null);
      });
      setRender(entry.id, idx, saveJpeg('renders', `${entry.id}-${idx}-${stamp}`, r.image), shots);
      setRenderMsg(fmt(tier === 'free' ? t.renderLeftWeek : t.renderLeft, { n: r.remaining }));
      track('render');
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'server';
      if (code === 'premium') router.push('/paywall');
      else if (code === 'quota' && tier === 'free') {
        const lastWeek = useStore.getState().profile.trialOfferWeek;
        router.push(shouldOfferTrial({ tier, code, lastWeek }) ? '/paywall?offer=trial' : '/paywall');
      }
      else
        setRenderMsg(
          code === 'paused' ? t.errFreePaused : code === 'quota' ? t.errQuota : code === 'network' ? t.errNetwork : t.errGeneric,
        );
      if (code === 'server') reportError(e);
    } finally {
      setRendering(false);
    }
  };

  const photoMode = !!entry.mode && entry.mode !== 'drawing' && !showDraw;

  const swap = async (itemIndex: number) => {
    tap();
    setSwapping(itemIndex);
    setSwapMsg(null);
    try {
      const { profile, entries, wardrobe: w } = useStore.getState();
      const useMine = tier === 'plus' && (rec.uses_wardrobe || profile.useWardrobe) && w.length > 0;
      const r = await swapPiece(
        {
          outfit,
          index: itemIndex,
          dominant: rec.dominant,
          palette,
          style: entry.style,
          styles: profile.styles,
          fit,
          occasion: entry.occasion,
          locale,
          ...(entry.weather ? { weather: entry.weather } : {}),
          prefs: buildPrefs(entries, profile),
          ...(useMine
            ? { wardrobe: wardrobePayload(w, entries, outfit.items.flatMap((i) => (i.wardrobe_id ? [i.wardrobe_id] : []))) }
            : {}),
          seed: newSeed(),
        },
        installId,
      );
      replaceItem(entry.id, idx, itemIndex, r.item, { why: r.why, tip: r.tip });
      track('swap');
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'server';
      setSwapMsg(code === 'quota' ? t.swapLimit : code === 'network' ? t.errNetwork : t.swapErr);
      if (code === 'server') reportError(e);
    } finally {
      setSwapping(null);
    }
  };

  const again = async () => {
    const newId = await generate(entry.text, entry.occasion);
    if (newId) router.replace({ pathname: '/result/[id]', params: { id: newId } });
  };

  const ink = readableOn(domColor);
  const dom = rec.emotions.find((e) => e.key === rec.dominant);

  return (
    <Screen edges={['top', 'bottom']}>
      <TopBar
        right={
          <>
            <IconButton
              icon="heart"
              label={saved ? t.saved : t.save}
              color={saved ? '#E5487A' : C.text}
              onPress={() => {
                if (!saved) track('outfit_saved');
                toggleFavorite(entry.id, idx);
              }}
            />
            <IconButton icon="share" label={t.share} onPress={() => setSharing(true)} />
            <IconButton icon="more-horizontal" label={t.more} onPress={() => setMenu(!menu)} />
          </>
        }
      />
      {menu && (
        <View style={styles.menu}>
          {(
            [
              ['thumbs-up', t.like, fb === 'like', () => giveFeedback('like')],
              ['thumbs-down', t.dislike, fb === 'dislike', () => giveFeedback('dislike')],
              ['refresh-cw', t.again, false, again],
              ['flag', t.report, false, () => setReporting(renderUri ? 'image' : 'text')],
            ] as const
          ).map(([icon, label, on, press]) => (
            <Pressable
              key={label}
              accessibilityRole="button"
              accessibilityState={{ selected: on }}
              onPress={() => {
                setMenu(false);
                press();
              }}
              style={({ pressed }) => [styles.menuItem, on && styles.menuOn, pressed && { opacity: 0.7 }]}>
              <Feather name={icon} size={16} color={on ? C.onBrand : C.text} />
              <Txt v="smallSemi" color={on ? C.onBrand : C.text}>
                {label}
              </Txt>
            </Pressable>
          ))}
        </View>
      )}

      {rec.wellbeing_concern && (
        <View style={styles.support} accessibilityRole="alert">
          <Txt v="h3">{t.supportTitle}</Txt>
          <Txt v="small" color={C.textDim} style={{ marginTop: 6 }}>
            {t.supportBody}
          </Txt>
          <Button label={t.supportCall} icon="phone" kind="ghost" onPress={() => Linking.openURL('tel:112')} style={{ marginTop: S.md, minHeight: 46 }} />
        </View>
      )}

      {/* The feeling as a colour field, the palette as stripes beside it */}
      <View style={styles.hero}>
        <View style={[styles.heroMain, { backgroundColor: domColor }]}>
          <Txt v="label" color={withAlpha(ink, 0.75)}>
            {t.todayFeeling.toLocaleUpperCase(locale)}
          </Txt>
          <Txt style={[styles.heroTitle, { color: ink }]} numberOfLines={2} adjustsFontSizeToFit minimumFontScale={0.6}>
            {t.emotion[rec.dominant]}
          </Txt>
          {dom && <Txt style={[styles.heroPct, { color: ink }]}>{pct(dom.score)}</Txt>}
          <Txt v="small" color={withAlpha(ink, 0.88)} style={{ marginTop: S.md }} numberOfLines={4}>
            {rec.mood_summary}
          </Txt>
        </View>
        {palette.slice(0, 5).map((p) => (
          <View key={p.hex} style={{ flex: 0.12, backgroundColor: p.hex }} accessible accessibilityLabel={p.name} />
        ))}
      </View>

      <Pressable
        accessibilityRole="button"
        accessibilityState={{ expanded: mixOpen }}
        onPress={() => setMixOpen(!mixOpen)}
        style={({ pressed }) => [styles.mixHead, pressed && { opacity: 0.7 }]}>
        <View style={{ flex: 1 }}>
          <Txt v="bodySemi">{t.moodMixTitle}</Txt>
          <View style={styles.mixLine}>
            {shown.map((e) => (
              <Txt key={e.key} v="small" color={C.textDim}>
                {t.emotion[e.key]} <Txt v="smallSemi">{pct(e.score)}</Txt>
              </Txt>
            ))}
          </View>
        </View>
        <Feather name={mixOpen ? 'chevron-up' : 'chevron-right'} size={20} color={C.text} />
      </Pressable>
      {mixOpen && (
        <View style={{ gap: 10, paddingBottom: S.lg }}>
          {shown.map((e) => (
            <View key={e.key} style={styles.mixRow} accessibilityLabel={`${t.emotion[e.key]} ${pct(e.score)}`}>
              <Txt v="smallSemi" style={{ width: 96 }}>
                {t.emotion[e.key]}
              </Txt>
              <View style={styles.track}>
                <View style={[styles.fill, { width: `${Math.max(4, e.score * 100)}%`, backgroundColor: EMOTION_COLOR[e.key] }]} />
              </View>
              <Txt v="smallSemi" color={C.textDim} style={{ width: 42, textAlign: 'right' }}>
                {pct(e.score)}
              </Txt>
            </View>
          ))}
        </View>
      )}

      {rec.outfits.length > 1 && (
        <View style={{ marginTop: S.lg }}>
          <Segmented
            options={rec.outfits.map((o, i) => ({ key: String(i), label: i === 0 ? t.inTune : t.lift }))}
            value={String(idx)}
            onChange={(k) => setIdx(Number(k))}
          />
        </View>
      )}

      <View style={styles.outfitHead}>
        <Txt v="h3">{outfit.title}</Txt>
        {!!outfit.vibe && (
          <Txt v="small" color={C.textDim}>
            {outfit.vibe}
          </Txt>
        )}
      </View>

      {/* "Realistic" / "from my wardrobe": make the photo right away for the first outfit */}
      {auto === '1' && entry.mode && entry.mode !== 'drawing' && !entry.renders?.[0] && <RunOnce run={doRender} />}
      {photoMode && (
        <View style={{ marginBottom: S.lg }}>
          {renderUri && !rendering ? (
            <LookGallery model={renderUri} outfit={outfit} pieces={entry.pieces?.[idx]} own={{ ...photos, ...cutouts }} />
          ) : rendering ? (
            <View style={[styles.photo, styles.photoWait]}>
              <ActivityIndicator color={C.text} />
              <Txt v="small" color={C.textDim} style={{ textAlign: 'center', maxWidth: 240 }}>
                {t.rendering}
              </Txt>
            </View>
          ) : (
            <Pressable accessibilityRole="button" onPress={doRender} style={[styles.photo, styles.photoWait]}>
              <Feather name="aperture" size={24} color={C.text} />
              <Txt v="bodySemi">{t.renderCta}</Txt>
            </Pressable>
          )}
          {renderMsg && (
            <Txt v="small" color={C.textDim} style={{ marginTop: S.sm }}>
              {renderMsg}
            </Txt>
          )}
          {renderUri && !rendering && (
            <View style={styles.photoLinks}>
              {!hasPieces(entry.pieces?.[idx]) ? (
                <Pressable accessibilityRole="button" onPress={doRender} hitSlop={8}>
                  <Txt v="smallSemi" style={{ textDecorationLine: 'underline' }}>
                    {t.renderAgain}
                  </Txt>
                </Pressable>
              ) : (
                <View />
              )}
              <ReportLink label={t.reportImage} onPress={() => setReporting('image')} />
            </View>
          )}
        </View>
      )}
      {entry.mode && entry.mode !== 'drawing' && (
        <Pressable accessibilityRole="button" onPress={() => setShowDraw(!showDraw)} style={{ alignSelf: 'flex-start', marginBottom: S.md }} hitSlop={8}>
          <Txt v="smallSemi" style={{ textDecorationLine: 'underline' }}>
            {showDraw ? t.showPhoto : t.showDrawing}
          </Txt>
        </Pressable>
      )}

      <View style={[styles.cols, (narrow || photoMode) && { flexDirection: 'column' }]}>
        {!photoMode && (
          <View style={narrow ? undefined : { flex: 1.1 }}>
            <OutfitBoard outfit={outfit} photos={photos} cutouts={cutouts} fill={!narrow} />
          </View>
        )}
        <View style={narrow && !photoMode ? { marginTop: S.lg } : { flex: 1 }}>
          <Txt v="smallSemi" style={{ marginBottom: 4 }}>
            {t.piecesTitle}
          </Txt>
          {outfit.items.map((it, ii) => (
            <View key={`${ii}-${it.slot}-${it.type}-${it.color_hex}`} style={styles.itemRow}>
              <View style={[styles.itemDot, { backgroundColor: it.color_hex }]} />
              <View style={{ flex: 1, minWidth: 0 }}>
                <Txt v="tiny" style={{ fontFamily: F.bodySemi }} numberOfLines={2}>
                  {it.name}
                </Txt>
                <Txt v="tiny" color={C.textDim} numberOfLines={1}>
                  {it.color_name}
                  {rec.uses_wardrobe ? ` · ${it.wardrobe_id ? t.owned : t.suggestion}` : ''}
                </Txt>
              </View>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={`${t.swapPiece}: ${it.name}`}
                disabled={swapping !== null}
                onPress={() => swap(ii)}
                hitSlop={8}
                style={({ pressed }) => [pressed && { opacity: 0.6 }, swapping !== null && swapping !== ii && { opacity: 0.4 }]}>
                {swapping === ii ? (
                  <ActivityIndicator size="small" color={C.textDim} />
                ) : (
                  <Txt v="tiny" style={styles.swapLink}>
                    {t.swapShort}
                  </Txt>
                )}
              </Pressable>
            </View>
          ))}
        </View>
      </View>
      {swapMsg && (
        <Txt v="small" color={C.danger} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
          {swapMsg}
        </Txt>
      )}

      <View style={[styles.notes, narrow && { flexDirection: 'column' }]}>
        <View style={{ flex: 1 }}>
          <Txt v="bodySemi">{t.why}</Txt>
          <Txt v="small" color={C.textDim} style={{ marginTop: 4 }}>
            {text.why}
          </Txt>
        </View>
        {!!text.tip && (
          <>
            <View style={narrow ? styles.noteRuleH : styles.noteRule} />
            <View style={{ flex: 1 }}>
              <Txt v="bodySemi">{t.tip}</Txt>
              <Txt v="small" color={C.textDim} style={{ marginTop: 4 }}>
                {text.tip}
              </Txt>
            </View>
          </>
        )}
      </View>

      <View style={{ marginTop: S.md }}>
        <ReportLink label={t.reportText} onPress={() => setReporting('text')} />
      </View>

      <View style={styles.actions}>
        <Button
          label={t.worn}
          icon={worn ? 'check' : undefined}
          kind={worn ? 'primary' : 'ghost'}
          onPress={toggleWorn}
          style={{ flex: 1, minHeight: 50 }}
        />
      </View>
      {thanks && (
        <Txt v="small" color={C.textDim} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
          {t.feedbackThanks}
        </Txt>
      )}
      <AskFriends entry={entry} outfit={outfit} index={idx} photo={renderUri} />

      {photoMode ? null : renderUri && !rendering ? (
        <View style={{ marginTop: S.lg }}>
          <LookGallery model={renderUri} outfit={outfit} pieces={entry.pieces?.[idx]} own={{ ...photos, ...cutouts }} />
          <View style={styles.photoLinks}>
            {!hasPieces(entry.pieces?.[idx]) ? (
              <Pressable accessibilityRole="button" onPress={doRender} hitSlop={8}>
                <Txt v="smallSemi" style={{ textDecorationLine: 'underline' }}>
                  {t.renderAgain}
                </Txt>
              </Pressable>
            ) : (
              <View />
            )}
            <ReportLink label={t.reportImage} onPress={() => setReporting('image')} />
          </View>
        </View>
      ) : (
        <Pressable
          accessibilityRole="button"
          disabled={rendering}
          onPress={doRender}
          style={({ pressed }) => [styles.renderCta, pressed && { opacity: 0.85 }]}>
          {rendering ? <ActivityIndicator color={C.text} /> : <Feather name="aperture" size={20} color={C.text} />}
          <View style={{ flex: 1 }}>
            <Txt v="bodySemi">{rendering ? t.rendering : t.renderCta}</Txt>
            {tier === 'plus' && outfit.items.some((i) => i.wardrobe_id) && !rendering && (
              <Txt v="tiny" color={C.textDim}>
                {t.renderWithMine}
              </Txt>
            )}
          </View>
          {tier === 'free' && (
            <View style={styles.badge}>
              <Txt v="tiny">{t.freeWeekly}</Txt>
            </View>
          )}
        </Pressable>
      )}
      {renderMsg && !photoMode && (
        <Txt v="small" color={C.textDim} style={{ marginTop: S.sm }}>
          {renderMsg}
        </Txt>
      )}

      {error && (
        <Txt v="small" color={C.danger} style={{ marginTop: S.lg }}>
          {error}
        </Txt>
      )}
      <Button label={t.again} icon="refresh-cw" kind="ghost" onPress={again} loading={loading} style={{ marginTop: S.xl }} />
      <Pressable accessibilityRole="button" onPress={removeThis} hitSlop={8} style={styles.deleteLink}>
        <Feather name="trash-2" size={14} color={C.textDim} />
        <Txt v="small" color={C.textDim} style={{ textDecorationLine: 'underline' }}>
          {t.deleteEntry}
        </Txt>
      </Pressable>

      <ReportSheet target={reporting} onClose={() => setReporting(null)} entry={entry} outfit={outfit} index={idx} />
      <ShareSheet visible={sharing} onClose={() => setSharing(false)} entry={entry} outfit={outfit} photos={photos} />
    </Screen>
  );
}

/** Calls `run` once when it first appears. */
function RunOnce({ run }: { run: () => void }) {
  const first = useRef(run);
  useEffect(() => {
    first.current();
  }, []);
  return null;
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    header: { flexDirection: 'row', justifyContent: 'space-between', marginTop: S.sm },
    menu: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md },
    photoLinks: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: S.sm },
    menuItem: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: 6,
      paddingHorizontal: 12,
      minHeight: 38,
      borderRadius: R.chip,
      borderWidth: 1,
      borderColor: C.line,
    },
    menuOn: { backgroundColor: C.brand, borderColor: C.brand },
    support: {
      marginBottom: S.lg,
      padding: S.lg,
      borderRadius: R.card,
      backgroundColor: C.surface,
      borderWidth: 1,
      borderColor: C.line,
    },
    hero: { flexDirection: 'row', marginHorizontal: -S.gutter, minHeight: 250 },
    heroMain: { flex: 1, padding: S.gutter, paddingTop: S.xl, justifyContent: 'flex-start' },
    heroTitle: { ...T.hero, fontSize: 40, lineHeight: 44, marginTop: S.md },
    heroPct: { fontFamily: F.display, fontSize: 30, lineHeight: 34, letterSpacing: -0.8, marginTop: 2 },
    mixHead: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: S.md,
      paddingVertical: S.lg,
      borderBottomWidth: 1,
      borderBottomColor: C.line,
    },
    mixLine: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 16, rowGap: 2, marginTop: 4 },
    mixRow: { flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: S.sm },
    track: { flex: 1, height: 8, borderRadius: 4, backgroundColor: C.surfaceHigh, overflow: 'hidden' },
    fill: { height: '100%', borderRadius: 4 },
    outfitHead: { marginTop: S.lg, marginBottom: S.md },
    cols: { flexDirection: 'row', gap: S.md },
    deleteLink: { flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'center', marginTop: S.lg, paddingVertical: 6 },
    itemRow: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 8 },
    itemDot: { width: 24, height: 24, borderRadius: 4, borderWidth: 1, borderColor: withAlpha('#808080', 0.3) },
    swapLink: { fontFamily: F.bodySemi, textDecorationLine: 'underline' },
    notes: { flexDirection: 'row', gap: S.lg, marginTop: S.xl, paddingTop: S.lg, borderTopWidth: 1, borderTopColor: C.line },
    noteRule: { width: 1, backgroundColor: C.line },
    noteRuleH: { height: 1, backgroundColor: C.line },
    actions: { flexDirection: 'row', gap: S.sm, marginTop: S.xl },
    photo: { width: '100%', aspectRatio: 0.75, borderRadius: R.board, backgroundColor: C.board },
    photoWait: { alignItems: 'center', justifyContent: 'center', gap: S.md, borderWidth: 1, borderColor: C.line, borderStyle: 'dashed' },
    render: { width: '100%', aspectRatio: 0.75, borderRadius: R.board, marginTop: S.md, backgroundColor: C.surface },
    renderCta: {
      marginTop: S.md,
      flexDirection: 'row',
      alignItems: 'center',
      gap: 12,
      padding: S.lg,
      borderRadius: R.card,
      borderWidth: 1,
      borderColor: C.line,
      borderStyle: 'dashed',
    },
    badge: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: R.chip, backgroundColor: C.surfaceHigh },
  }),
);
