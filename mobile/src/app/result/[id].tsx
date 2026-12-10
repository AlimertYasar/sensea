import Feather from '@expo/vector-icons/Feather';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Linking, Platform, Pressable, StyleSheet, useWindowDimensions, View } from 'react-native';

import { HeartButton } from '@/components/HeartButton';
import { hasPieces, LookGallery } from '@/components/LookGallery';
import { OutfitBoard } from '@/components/OutfitBoard';
import { AskFriends } from '@/components/AskFriends';
import { ReportLink, ReportSheet } from '@/components/ReportSheet';
import { ShareSheet } from '@/components/ShareCard';
import { Button, IconButton, Screen, Segmented, tap, TopBar, Txt, useTextScale } from '@/components/ui';
import { ApiError, renderOutfit, swapPiece } from '@/lib/api';
import { EMOTION_COLOR } from '@/lib/catalog';
import { splitLeak } from '@/lib/format';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { isOwnPiece, isSaved, wardrobeGap } from '@/lib/journal';
import { HangerIcon } from '@/components/HangerIcon';
import { resizeToBase64, saveJpeg } from '@/lib/media';
import { reportError, track } from '@/lib/monitoring';
import { useStore } from '@/lib/store';
import { shouldOfferTrial } from '@/lib/trialOffer';
import { F, makeStyles, R, readableOn, S, useColors, withAlpha } from '@/lib/theme';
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
  const toggleHeartAt = useStore((s) => s.toggleHeart);
  const setFeedback = useStore((s) => s.setFeedback);
  const setWorn = useStore((s) => s.setWorn);
  const [idx, setIdx] = useState(() => (o === '1' ? 1 : 0)); // opened from Saved on the second outfit
  const [rendering, setRendering] = useState(false);
  const [renderMsg, setRenderMsg] = useState<string | null>(null);
  const [sharing, setSharing] = useState(false);
  const [thanks, setThanks] = useState(false);
  const [swapping, setSwapping] = useState<number | null>(null);
  const [swapMsg, setSwapMsg] = useState<string | null>(null);
  const [menu, setMenu] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [reporting, setReporting] = useState<'image' | 'text' | null>(null);
  const { width } = useWindowDimensions();
  const textScale = useTextScale();
  // iPhone SE and smaller, or a large phone text size: stack the columns
  const narrow = Math.min(width, 640) < 370 || textScale > 1.2;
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
  const saved = isSaved(entry, idx);
  const fb = entry.feedback?.[idx];
  const worn = entry.worn === idx;
  const domColor = EMOTION_COLOR[rec.dominant];
  const shown = rec.emotions.filter((e) => e.score >= 0.06).slice(0, 4);
  const shownTotal = shown.reduce((n, e) => n + e.score, 0) || 1;
  const palette = idx === 1 && rec.lift_palette?.length ? rec.lift_palette : rec.palette;
  // a wardrobe outfit labels each piece "from your wardrobe" / "suggestion" and points out missing kinds
  const wardrobeLook = entry.mode === 'wardrobe' || !!rec.uses_wardrobe || outfit.items.some((i) => i.source === 'wardrobe');
  const gap = wardrobeLook && tier === 'plus' ? wardrobeGap(outfit.items, wardrobe) : null;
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
  const parts =
    outfit.why_colors && outfit.why_pieces
      ? { colors: splitLeak(outfit.why_colors).why, pieces: splitLeak(outfit.why_pieces).why }
      : null;

  // "Don't suggest this": the dislike signal (takes the heart away); pressed again it is taken back
  const notForMe = () => {
    tap();
    const next = fb === 'dislike' ? null : 'dislike';
    setFeedback(entry.id, idx, next);
    if (next) {
      track('outfit_dislike');
      setThanks(true);
    }
  };
  // the heart: saved + liked together
  const heart = () => {
    if (!saved) {
      track('outfit_saved');
      track('outfit_like');
      setThanks(true);
    }
    toggleHeartAt(entry.id, idx);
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
      const useMine = tier === 'plus' && (entry.mode === 'wardrobe' || rec.uses_wardrobe || profile.useWardrobe) && w.length > 0;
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
      replaceItem(entry.id, idx, itemIndex, r.item, { why: r.why, why_colors: r.why_colors, why_pieces: r.why_pieces, tip: r.tip });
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
            <HeartButton on={saved} label={saved ? t.saved : t.save} onPress={heart} />
            <IconButton icon="more-horizontal" label={t.more} onPress={() => setMenu(!menu)} />
          </>
        }
      />
      {menu && (
        <View style={styles.menu}>
          {(
            [
              ['thumbs-down', t.notForMe, fb === 'dislike', notForMe],
              ['flag', t.report, false, () => setReporting(renderUri ? 'image' : 'text')],
              ['share', t.share, false, () => setSharing(true)],
              ['trash-2', t.delete, false, removeThis],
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

      {/* The feeling as a compact colour band */}
      <View style={[styles.hero, { backgroundColor: domColor }]}>
        <Txt v="label" color={withAlpha(ink, 0.75)}>
          {t.todayFeeling.toLocaleUpperCase(locale)}
        </Txt>
        <View style={styles.heroLine}>
          <Txt v="display" style={{ color: ink, flexShrink: 1 }} accessibilityRole="header">
            {t.emotion[rec.dominant]}
          </Txt>
          {dom && (
            <Txt v="h2" style={{ color: withAlpha(ink, 0.85) }}>
              {pct(dom.score / shownTotal)}
            </Txt>
          )}
        </View>
        {!!rec.mood_summary && (
          <Txt v="small" color={withAlpha(ink, 0.88)} style={{ marginTop: S.xs }} numberOfLines={3}>
            {rec.mood_summary}
          </Txt>
        )}
      </View>

      {/* The mix of feelings: one strip, widths in proportion */}
      <View style={styles.mix} accessible accessibilityLabel={`${t.moodMixTitle}: ${shown.map((e) => `${t.emotion[e.key]} ${pct(e.score)}`).join(', ')}`}>
        <Txt v="smallSemi" color={C.textDim}>
          {t.moodMixTitle}
        </Txt>
        <View style={styles.strip}>
          {shown.map((e) => (
            <View key={e.key} style={{ flex: e.score / shownTotal, backgroundColor: EMOTION_COLOR[e.key] }} />
          ))}
        </View>
        <View style={styles.mixLabels}>
          {shown.map((e) => (
            <View key={e.key} style={styles.mixLabel}>
              <View style={[styles.mixDot, { backgroundColor: EMOTION_COLOR[e.key] }]} />
              <Txt v="small">
                {t.emotion[e.key]} <Txt v="smallSemi">{pct(e.score / shownTotal)}</Txt>
              </Txt>
            </View>
          ))}
        </View>
      </View>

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
      <View style={styles.paletteBox}>
        <Txt v="smallSemi" color={C.textDim}>
          {t.outfitColors}
        </Txt>
        <View style={styles.swatches}>
          {palette.slice(0, 6).map((p) => (
            <View key={p.hex} style={styles.swatchItem} accessible accessibilityLabel={p.name}>
              <View style={[styles.swatch, { backgroundColor: p.hex }]} />
              <Txt v="tiny" color={C.textDim} numberOfLines={2} style={{ textAlign: 'center' }}>
                {p.name}
              </Txt>
            </View>
          ))}
        </View>
      </View>

      {/* "Realistic" / "from my wardrobe": make the photo right away for the first outfit */}
      {auto === '1' && entry.mode && entry.mode !== 'drawing' && !entry.renders?.[0] && <RunOnce run={doRender} />}
      {photoMode && (
        <View style={{ marginBottom: S.lg }}>
          {renderUri && !rendering ? (
            <LookGallery model={renderUri} outfit={outfit} pieces={entry.pieces?.[idx]} own={{ ...photos, ...cutouts }} tags={wardrobeLook} />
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
                <Txt v="tiny" style={{ fontFamily: F.bodySemi }} numberOfLines={3}>
                  {it.name}
                </Txt>
                <Txt v="tiny" color={C.textDim} numberOfLines={2}>
                  {it.color_name}
                </Txt>
                {wardrobeLook && (
                  <View style={[styles.source, isOwnPiece(it) && styles.sourceOwn]}>
                    {isOwnPiece(it) && <HangerIcon size={11} color={C.text} />}
                    <Txt v="tiny" color={isOwnPiece(it) ? C.text : C.textDim}>
                      {isOwnPiece(it) ? t.pieceOwn : t.pieceAi}
                    </Txt>
                  </View>
                )}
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
      {gap && (
        <Pressable
          accessibilityRole="button"
          onPress={() => router.push('/wardrobe/add')}
          style={({ pressed }) => [styles.gap, pressed && { opacity: 0.7 }]}>
          <HangerIcon size={18} color={C.text} />
          <Txt v="small" style={{ flex: 1 }}>
            {gap === 'empty' ? t.gapEmpty : fmt(t.gapSlot, { what: t.gapWhat[gap] })}
          </Txt>
          <Txt v="smallSemi" style={{ textDecorationLine: 'underline' }}>
            {t.gapAdd}
          </Txt>
        </Pressable>
      )}
      {swapMsg && (
        <Txt v="small" color={C.danger} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
          {swapMsg}
        </Txt>
      )}

      <View style={styles.notes}>
        <Txt v="h3" accessibilityRole="header">
          {t.why}
        </Txt>
        {parts ? (
          <>
            <View style={styles.whyPart}>
              <View style={styles.whyHead}>
                <Feather name="droplet" size={15} color={C.text} />
                <Txt v="bodySemi">{t.whyColors}</Txt>
              </View>
              <Txt v="body" color={C.textDim}>
                {parts.colors}
              </Txt>
            </View>
            <View style={styles.whyPart}>
              <View style={styles.whyHead}>
                <Feather name="layers" size={15} color={C.text} />
                <Txt v="bodySemi">{t.whyPieces}</Txt>
              </View>
              <Txt v="body" color={C.textDim}>
                {parts.pieces}
              </Txt>
            </View>
          </>
        ) : (
          <Txt v="body" color={C.textDim} style={{ marginTop: S.sm }}>
            {text.why}
          </Txt>
        )}
        {!!text.tip && (
          <View style={styles.tipBox}>
            <Txt v="smallSemi">{t.tip}</Txt>
            <Txt v="small" color={C.textDim} style={{ marginTop: 2 }}>
              {text.tip}
            </Txt>
          </View>
        )}
        <Pressable
          accessibilityRole="button"
          accessibilityState={{ expanded: sourcesOpen }}
          onPress={() => setSourcesOpen(!sourcesOpen)}
          hitSlop={6}
          style={styles.sourcesHead}>
          <Txt v="smallSemi" color={C.textDim}>
            {t.sourcesTitle}
          </Txt>
          <Feather name={sourcesOpen ? 'chevron-up' : 'chevron-down'} size={16} color={C.textDim} />
        </Pressable>
        {sourcesOpen && (
          <View style={{ gap: 6 }}>
            <Txt v="tiny" color={C.textDim}>
              {t.sourcesNote}
            </Txt>
            {SOURCES.map((s) => (
              <Pressable key={s.url} accessibilityRole="link" onPress={() => Linking.openURL(s.url)} hitSlop={4}>
                <Txt v="tiny" color={C.textDim} style={{ textDecorationLine: 'underline' }}>
                  {s.label}
                </Txt>
              </Pressable>
            ))}
          </View>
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
          <LookGallery model={renderUri} outfit={outfit} pieces={entry.pieces?.[idx]} own={{ ...photos, ...cutouts }} tags={wardrobeLook} />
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

/** The studies the colour palettes rest on (see backend/app/color_science.py). */
const SOURCES = [
  {
    label: 'Jonauskaite, D. et al. (2020). Universal patterns in color-emotion associations. Psychological Science, 31(10).',
    url: 'https://doi.org/10.1177/0956797620948810',
  },
  {
    label: 'Wilms, L. & Oberfeld, D. (2018). Color and emotion: effects of hue, saturation, and brightness. Psychological Research, 82.',
    url: 'https://doi.org/10.1007/s00426-017-0880-8',
  },
  {
    label: 'Valdez, P. & Mehrabian, A. (1994). Effects of color on emotions. J. of Experimental Psychology: General, 123(4).',
    url: 'https://pubmed.ncbi.nlm.nih.gov/7996122/',
  },
];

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
    hero: { marginHorizontal: -S.gutter, paddingHorizontal: S.gutter, paddingTop: S.lg, paddingBottom: S.lg },
    heroLine: { flexDirection: 'row', alignItems: 'baseline', flexWrap: 'wrap', columnGap: 10, marginTop: S.xs },
    mix: { paddingVertical: S.lg, borderBottomWidth: 1, borderBottomColor: C.line },
    strip: { flexDirection: 'row', height: 14, borderRadius: 7, overflow: 'hidden', gap: 2, marginTop: S.sm },
    mixLabels: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 16, rowGap: 4, marginTop: S.sm },
    mixLabel: { flexDirection: 'row', alignItems: 'center', gap: 6 },
    mixDot: { width: 8, height: 8, borderRadius: 4 },
    paletteBox: { marginBottom: S.lg },
    swatches: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginTop: S.sm },
    swatchItem: { minWidth: 54, maxWidth: 96, alignItems: 'center', gap: 4 },
    swatch: { width: 30, height: 30, borderRadius: 15, borderWidth: 1, borderColor: withAlpha('#808080', 0.3) },
    outfitHead: { marginTop: S.lg, marginBottom: S.md },
    cols: { flexDirection: 'row', gap: S.md },
    deleteLink: { flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'center', marginTop: S.lg, paddingVertical: 6 },
    itemRow: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 8 },
    itemDot: { width: 24, height: 24, borderRadius: 4, borderWidth: 1, borderColor: withAlpha('#808080', 0.3) },
    swapLink: { fontFamily: F.bodySemi, textDecorationLine: 'underline' },
    source: {
      alignSelf: 'flex-start',
      flexDirection: 'row',
      alignItems: 'center',
      gap: 4,
      marginTop: 4,
      paddingHorizontal: 8,
      paddingVertical: 2,
      borderRadius: R.chip,
      borderWidth: 1,
      borderColor: C.line,
    },
    sourceOwn: { backgroundColor: C.surfaceHigh, borderColor: C.surfaceHigh },
    gap: {
      marginTop: S.md,
      flexDirection: 'row',
      alignItems: 'center',
      gap: S.md,
      padding: S.md,
      borderRadius: R.card,
      borderWidth: 1,
      borderColor: C.line,
      backgroundColor: C.surface,
    },
    notes: { marginTop: S.xl, paddingTop: S.lg, borderTopWidth: 1, borderTopColor: C.line },
    whyPart: { marginTop: S.md, gap: 4 },
    whyHead: { flexDirection: 'row', alignItems: 'center', gap: 6 },
    tipBox: { marginTop: S.lg, padding: S.md, borderRadius: R.input, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line },
    sourcesHead: { flexDirection: 'row', alignItems: 'center', gap: 4, alignSelf: 'flex-start', marginTop: S.lg, paddingVertical: 4 },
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
