import Feather from '@expo/vector-icons/Feather';
import { Redirect, router, useLocalSearchParams, useNavigation } from 'expo-router';
import { useEffect, useMemo, useRef, useState } from 'react';
import { LinearGradient } from 'expo-linear-gradient';
import { ActivityIndicator, Alert, Linking, Platform, Pressable, StyleSheet, View, type ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Defs, Ellipse, RadialGradient, Stop } from 'react-native-svg';

import { HeartButton } from '@/components/HeartButton';
import { hasPieces, LookGallery } from '@/components/LookGallery';
import { ClosetWarning } from '@/components/ClosetWarning';
import { OutfitBoard } from '@/components/OutfitBoard';
import { AskFriends } from '@/components/AskFriends';
import { PublishSheet } from '@/components/PublishSheet';
import { ReportLink, ReportSheet } from '@/components/ReportSheet';
import { ShareSheet } from '@/components/ShareCard';
import { MoodLight } from '@/components/MoodLight';
import { Button, IconButton, Panel, Screen, Segmented, tap, TopBar, Txt, useTextScale } from '@/components/ui';
import { usePaysByPoint, useWardrobeOpen } from '@/lib/access';
import { ApiError, swapPiece } from '@/lib/api';
import { EMOTION_COLOR } from '@/lib/catalog';
import { canShare } from '@/lib/discover';
import { splitLeak } from '@/lib/format';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { plain } from '@/lib/invite';
import { closetGaps, hasFeeling, isOwnPiece, isSaved, plateView, wardrobeGap } from '@/lib/journal';
import { WeatherCredit } from '@/components/WeatherCredit';
import { HangerIcon } from '@/components/HangerIcon';
import { reportError, track } from '@/lib/monitoring';
import { goBack, openTab } from '@/lib/openTab';
import { useClearCuts } from '@/lib/clearCuts';
import { aiNow, mayMake, needAi } from '@/lib/askAi';
import { renderKey, renderLook, useRenders } from '@/lib/renderStore';
import { useDiscoverOpen } from '@/lib/serviceWatch';
import { useStore } from '@/lib/store';
import { shouldOfferTrial } from '@/lib/trialOffer';
import { lit, makeStyles, MAX_SCALE, rimOf, R, S, useColors } from '@/lib/theme';
import { outfitColours, wornOrder } from '@/lib/tray';
import { CALM_MOODS, moodsOf, seedOf } from '@/lib/moodLight';
import { useGenerate } from '@/lib/useGenerate';
import { buildPrefs, styleRequest } from '@/lib/prefs';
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
  const navigation = useNavigation();
  // per outfit, and kept while this screen is closed: the other tab stays as it is
  const rendering = useRenders((s) => !!s.busy[renderKey(id, idx)]);
  const renderNote = useRenders((s) => s.notes[renderKey(id, idx)]);
  const [sharing, setSharing] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [thanks, setThanks] = useState(false);
  const [swapping, setSwapping] = useState<number | null>(null);
  const [swapMsg, setSwapMsg] = useState<string | null>(null);
  const [menu, setMenu] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [reporting, setReporting] = useState<'image' | 'text' | null>(null);
  const insets = useSafeAreaInsets();
  const textScale = Math.min(useTextScale(), MAX_SCALE.smallSemi);
  const replaceItem = useStore((s) => s.replaceItem);
  const { generate, loading, error, warning, setWarning } = useGenerate();
  const discoverOpen = useDiscoverOpen();
  const tier = useStore((s) => s.tier);
  const wardrobeIsOpen = useWardrobeOpen();
  const byPoint = usePaysByPoint(); // no images in the plan: the button says what one costs
  const fit = useStore((s) => s.profile.fit);
  const installId = useStore((s) => s.installId);
  const wardrobe = useStore((s) => s.wardrobe);
  useClearCuts();
  const photos = useMemo(() => Object.fromEntries(wardrobe.map((w) => [w.id, w.photoUri])), [wardrobe]);
  const cutouts = useMemo(
    () => Object.fromEntries(wardrobe.filter((w) => w.cutoutUri).map((w) => [w.id, w.cutoutUri!])),
    [wardrobe],
  );

  useEffect(() => {
    track('result_view');
  }, []);

  const [showDraw, setShowDraw] = useState(false);
  // the night is as tall as its text: a longer summary makes it taller
  const [heroH, setHeroH] = useState(insets.top + 280);

  if (entry?.tryon) return <Redirect href={{ pathname: '/wardrobe/try', params: { id: entry.id } }} />;
  if (entry?.discover) return <Redirect href={{ pathname: '/discover/[id]', params: { id: entry.discover.id, e: entry.id } }} />;
  if (!entry) {
    return (
      <Screen>
        <View style={styles.header}>
          <IconButton icon="x" label={t.close} onPress={() => goBack()} />
        </View>
        <Txt v="body" color={C.textDim} style={{ marginTop: S.xl }}>
          {t.errGeneric}
        </Txt>
      </Screen>
    );
  }

  const { rec } = entry;
  const felt = hasFeeling(entry); // else it was made from the wardrobe without a word
  const outfit = rec.outfits[Math.min(idx, rec.outfits.length - 1)];
  const saved = isSaved(entry, idx);
  const sharable = discoverOpen && canShare(entry);
  const published = entry.published?.[idx];
  const openShare = async () => {
    if (published) router.push({ pathname: '/discover/[id]', params: { id: published } });
    else if (await needAi('share')) setPublishing(true); // its pictures are checked by AI first
  };
  const fb = entry.feedback?.[idx];
  const worn = entry.worn === idx;
  const shown = rec.emotions.filter((e) => e.score >= 0.06).slice(0, 4);
  const shownTotal = shown.reduce((n, e) => n + e.score, 0) || 1;
  const palette = idx === 1 && rec.lift_palette?.length ? rec.lift_palette : rec.palette;
  // a wardrobe outfit labels each piece "from your wardrobe" / "suggestion" and points out missing kinds
  const wardrobeLook = entry.mode === 'wardrobe' || !!rec.uses_wardrobe || outfit.items.some((i) => i.source === 'wardrobe');
  const gap = wardrobeLook && !rec.own_only && wardrobeIsOpen ? wardrobeGap(outfit.items, wardrobe) : null;
  const notes = !wardrobeIsOpen ? [] : gap ? [gap === 'empty' ? t.gapEmpty : fmt(t.gapSlot, { what: t.gapWhat[gap] })] : closetGaps(rec, outfit.items, wardrobe).map((g) => t.closetGap[g.slot][g.why]);
  const removeThis = () => {
    const go = () => {
      useStore.getState().removeEntries([entry.id]);
      track('entries_deleted');
      goBack('/journal');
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
  const renderMsg = !renderNote ? null
    : 'left' in renderNote && renderNote.points !== null && !renderNote.left && !renderNote.extra ? fmt(t.pointsLeft, { n: renderNote.points })
    : 'left' in renderNote ? (!renderNote.left && renderNote.extra ? plain(t.renderExtra, { n: renderNote.extra }) : fmt(tier === 'free' ? t.renderLeftWeek : t.renderLeft, { n: renderNote.left }))
    : 'changed' in renderNote ? t.renderChanged
    : { paused: t.errFreePaused, quota: t.errQuota, render_daily: t.errRenderDaily, network: t.errNetwork, rate: t.errRate, premium: null, no_redraw: t.redrawGone }[renderNote.error as string] ?? t.errRender;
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

  const doRender = async (redraw?: string) => {
    setShowDraw(false);
    if (auto) router.setParams({ auto: undefined }); // made once: not again when the page is reloaded
    if (!(await needAi('render'))) return;
    const code = await renderLook(entry.id, idx, locale, redraw);
    if (!navigation.isFocused()) return; // they have gone on: no paywall over another screen
    if (code === 'premium') router.push('/paywall');
    else if (code === 'quota' && tier === 'free') {
      const lastWeek = useStore.getState().profile.trialOfferWeek;
      router.push(shouldOfferTrial({ tier, code, lastWeek }) ? '/paywall?offer=trial&images=out' : '/paywall?images=out');
    }
  };

  // "Realistic" / "Wardrobe" only photographs the first outfit by itself; one without a photo shows its pieces
  const plate = plateView({ mode: entry.mode, photo: !!renderUri, rendering, showPieces: showDraw });
  const photoMode = plate === 'photo' || plate === 'waiting';

  const swap = async (itemIndex: number) => {
    tap();
    if (rec.own_only && !wardrobeIsOpen) return router.push('/paywall'); // without the plan only suggestions could come
    if (!(await mayMake(felt))) return;
    setSwapping(itemIndex);
    setSwapMsg(null);
    try {
      const { profile, entries, wardrobe: w } = useStore.getState();
      const useMine = wardrobeIsOpen && (entry.mode === 'wardrobe' || rec.uses_wardrobe || profile.useWardrobe) && w.length > 0;
      const r = await swapPiece(
        {
          outfit,
          index: itemIndex,
          dominant: rec.dominant,
          palette,
          ...(felt ? {} : { plain: true }),
          ...(rec.own_only ? { own_only: true } : {}),
          ...styleRequest(profile),
          style: entry.style,
          fit,
          occasion: entry.occasion,
          locale,
          ...(entry.season ? { season: entry.season } : entry.weather ? { weather: entry.weather } : {}),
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
      setSwapMsg(code === 'no_own' ? t.swapNoOwn : code === 'quota' ? t.swapLimit : code === 'network' ? t.errNetwork : code === 'rate' ? t.errRate : t.swapErr);
      if (code === 'server') reportError(e);
    } finally {
      setSwapping(null);
    }
  };

  const again = async (own: { only?: boolean; anyway?: boolean } = { only: rec.own_only, anyway: entry.anyway }) => {
    // the same request: that day's style, the piece it was built around and the way it is shown
    const mode = entry.mode === 'wardrobe' && !wardrobeIsOpen ? 'drawing' : entry.mode;
    if (!wardrobeIsOpen && !felt) return router.push('/paywall');
    if (!(await mayMake(felt))) return;
    const newId = await generate(entry.text, entry.occasion, entry.todayStyle, entry.anchors, mode, entry.season, !!entry.seasonPicked, own);
    if (newId) router.replace({ pathname: '/result/[id]', params: { id: newId } });
  };

  const moodsHere = felt ? moodsOf(rec.emotions) : CALM_MOODS;
  const isToday = new Date(entry.createdAt).toDateString() === new Date().toDateString();
  const dateText = new Date(entry.createdAt).toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-GB', { day: 'numeric', month: 'long' });
  const sky = entry.weather
    ? `${entry.weather.temp_c}°C, ${t.condition[entry.weather.condition].toLocaleLowerCase(locale)}`
    : entry.season && t.season[entry.season];
  const summary = felt ? rec.mood_summary : [t.style[entry.style], sky].filter(Boolean).join(' · ');
  // the reasoning: its first sentence large, the rest as plain text
  const whyText = parts ? `${parts.colors} ${parts.pieces}` : text.why;
  const firstEnd = whyText.search(/[.!?…](\s|$)/);
  const whyLead = firstEnd > 0 ? whyText.slice(0, firstEnd + 1).trim() : whyText.trim();
  const whyRest = parts
    ? [parts.colors.slice(whyLead.length).trim(), parts.pieces].filter(Boolean)
    : [whyText.slice(whyLead.length).trim()].filter(Boolean);

  const galleryLinks = (
    <>
    {!saved && (
      <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
        {t.photoWeek}
      </Txt>
    )}
    <View style={styles.photoLinks}>
      {!hasPieces(entry.pieces?.[idx]) ? (
        <Pressable accessibilityRole="button" onPress={() => void doRender()} style={styles.linkHit}>
          <Txt v="smallSemi" style={styles.link}>
            {byPoint ? `${t.renderAgain} · ${t.renderPoint}` : t.renderAgain}
          </Txt>
        </Pressable>
      ) : (
        <View />
      )}
      <ReportLink label={t.reportImage} onPress={() => setReporting('image')} />
    </View>
    </>
  );

  return (
    <Screen edges={['bottom']} nightHeight={heroH}>
      {/* the night: today's feelings as light, the feeling's name under it */}
      <View style={styles.hero} onLayout={(e) => setHeroH(Math.round(e.nativeEvent.layout.height))}>
        <MoodLight moods={moodsHere} seed={seedOf(entry.id)} horizon={0.3} height={heroH} fadeTo={C.paper} solid={1 - HERO_FADE / heroH} style={StyleSheet.absoluteFill} />
        {/* the light is dimmed right behind the icons only, so a bright ribbon can't hide them */}
        <Halo width={76} style={{ left: -14, top: insets.top - 6 }} />
        <Halo width={132} style={{ right: -4, top: insets.top - 6 }} />
        <TopBar
          tint={C.nightInk}
          style={{ marginTop: insets.top }}
          right={
            <>
              <HeartButton on={saved} label={saved ? t.saved : t.save} onPress={heart} color={C.nightInk} />
              <IconButton icon="more-horizontal" label={t.more} onPress={() => setMenu(!menu)} color={C.nightInk} />
            </>
          }
        />
        <View style={styles.heroBody}>
          <Txt v="smallSemi" color={C.nightMuted}>
            {felt ? fmt(isToday ? t.todayFeelingOn : t.feelingOn, { date: dateText }) : `${t.plainFrom}, ${dateText}`}
          </Txt>
          <Txt v="feeling" color={C.nightInk} accessibilityRole="header" numberOfLines={1}>
            {felt ? t.emotion[rec.dominant] : t.plainTitle[entry.occasion]}
          </Txt>
          {!!summary && (
            <Txt v="body" color={C.nightInk} style={styles.summary} numberOfLines={3}>
              {summary}
            </Txt>
          )}
        </View>
      </View>
      {menu && (
        <Panel padded={false} style={[styles.menu, { top: insets.top + 56 }]}>
          {(
            [
              ['thumbs-down', t.notForMe, fb === 'dislike', notForMe],
              ['flag', t.report, false, () => setReporting(renderUri ? 'image' : 'text')],
              ...(sharable ? ([['compass', published ? t.shareSee : t.shareDiscover, false, openShare]] as const) : []),
              ['share', t.share, false, () => setSharing(true)],
              ['trash-2', t.delete, false, removeThis],
            ] as const
          ).map(([icon, label, on, press], i) => (
            <Pressable
              key={label}
              accessibilityRole="button"
              accessibilityState={{ selected: on }}
              aria-pressed={on}
              onPress={() => {
                setMenu(false);
                press();
              }}
              style={({ pressed }) => [styles.menuItem, i > 0 && styles.menuRule, pressed && { opacity: 0.7 }]}>
              <Feather name={icon} size={18} color={on ? C.accent : C.ink} />
              <Txt v="body" color={on ? C.accent : C.ink}>
                {label}
              </Txt>
            </Pressable>
          ))}
        </Panel>
      )}

      {rec.wellbeing_concern && (
        <Panel style={styles.support}>
          <View accessibilityRole="alert">
            <Txt v="h3">{t.supportTitle}</Txt>
            <Txt v="small" color={C.muted} style={{ marginTop: 6 }}>
              {t.supportBody}
            </Txt>
          </View>
          <Button label={t.supportCall} icon="phone" kind="ghost" onPress={() => Linking.openURL('tel:112')} style={{ marginTop: S.md }} />
        </Panel>
      )}

      {/* the mix of feelings as levels: name, number, and a thin slot filled with the feeling's colour */}
      {felt && <View
        style={styles.levels}
        accessible
        accessibilityLabel={`${t.moodMixTitle}: ${shown.map((e) => `${t.emotion[e.key]} ${pct(e.score / shownTotal)}`).join(', ')}`}>
        {shown.map((e) => {
          const v = Math.round((e.score / shownTotal) * 100);
          return (
            <View key={e.key} style={styles.level}>
              <Txt v="smallSemi" style={{ width: LEVEL_NAME * textScale }}>
                {t.emotion[e.key]}
              </Txt>
              <View style={styles.slot}>
                <View
                  style={[
                    styles.fill,
                    { width: `${v}%`, backgroundColor: EMOTION_COLOR[e.key], shadowColor: EMOTION_COLOR[e.key] },
                  ]}
                />
              </View>
              <Txt v="smallSemi" style={styles.levelNumber}>
                {v}
              </Txt>
            </View>
          );
        })}
      </View>}

      {/* the outfit */}
      <Panel padded={false} style={styles.outfit}>
        <View style={styles.outfitTop}>
          {rec.outfits.length > 1 && (
            <Segmented
              options={rec.outfits.map((o, i) => ({ key: String(i), label: !felt ? fmt(t.outfitNo, { n: i + 1 }) : i === 0 ? t.inTune : t.lift }))}
              value={String(idx)}
              onChange={(k) => setIdx(Number(k))}
            />
          )}
          <Txt v="h2" style={{ marginTop: rec.outfits.length > 1 ? S.md : 0 }}>
            {outfit.title}
          </Txt>
          {!!outfit.vibe && (
            <Txt v="small" color={C.muted}>
              {outfit.vibe}
            </Txt>
          )}
        </View>

        {/* "Realistic" / "from my wardrobe": make the photo right away for the first outfit (nobody who said no to AI is asked again for it) */}
        {auto === '1' && entry.mode && entry.mode !== 'drawing' && !entry.renders?.[0] && <RunOnce run={() => void (aiNow() === 'on' && !byPoint && doRender())} />}
        <View style={styles.plateWrap}>
          {plate === 'photo' ? (
            <LookGallery model={renderUri!} outfit={outfit} pieces={entry.pieces?.[idx]} own={{ ...photos, ...cutouts }} tags={wardrobeLook} />
          ) : plate === 'waiting' ? (
            <View style={[styles.photo, styles.photoWait]}>
              <ActivityIndicator color={C.boardInk} />
              <Txt v="small" color={C.boardInk} style={{ textAlign: 'center', maxWidth: 240 }}>
                {t.rendering}
              </Txt>
            </View>
          ) : (
            <OutfitBoard outfit={outfit} photos={photos} cutouts={cutouts} />
          )}
          {renderMsg && photoMode && (
            <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
              {renderMsg}
            </Txt>
          )}
          {plate === 'photo' && galleryLinks}
          {entry.mode && entry.mode !== 'drawing' && plate !== 'offer' && (
            <Pressable accessibilityRole="button" onPress={() => setShowDraw(!showDraw)} style={[styles.linkHit, { alignSelf: 'flex-start' }]}>
              <Txt v="smallSemi" style={styles.link}>
                {showDraw ? t.showPhoto : t.showDrawing}
              </Txt>
            </Pressable>
          )}
        </View>
        {/* outside the plate, which clips the button's shadow */}
        {plate === 'offer' && (
          <View style={styles.offer}>
            <Button label={byPoint ? `${t.renderCta} · ${t.renderPoint}` : t.renderCta} icon="aperture" kind="ghost" disabled={rendering || swapping !== null} onPress={() => void doRender()} />
            {renderMsg && (
              <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
                {renderMsg}
              </Txt>
            )}
          </View>
        )}

        {sharable && (
          <View style={[styles.offer, { marginBottom: S.sm }]}>
            <Button label={published ? t.shareSee : t.shareDiscover} icon="compass" kind="ghost" onPress={openShare} />
          </View>
        )}

        {/* the colours of the outfit's pieces as raised round caps */}
        <View style={styles.caps} accessibilityLabel={t.outfitColors}>
          {outfitColours(outfit.items).map((p) => (
            <View key={p.hex} style={styles.capItem} accessible accessibilityLabel={p.name}>
              <View style={[styles.cap, { backgroundColor: p.hex }, rimOf(C, p.hex)]}>
                <LinearGradient colors={[C.capHi, 'transparent', C.capLo]} style={[StyleSheet.absoluteFill, { borderRadius: 999 }]} pointerEvents="none" />
              </View>
              <Txt v="tiny" color={C.muted} numberOfLines={2} style={{ textAlign: 'center' }}>
                {p.name}
              </Txt>
            </View>
          ))}
        </View>
      </Panel>

      {/* the pieces: a colour cap, name and colour, and a small "Swap" pill */}
      <View style={styles.section}>
        <Txt v="h2" accessibilityRole="header" style={{ marginBottom: S.sm }}>
          {t.piecesTitle}
        </Txt>
        {wornOrder(outfit.items).map((it) => [it, outfit.items.indexOf(it)] as const).map(([it, ii]) => (
          <View key={`${ii}-${it.slot}-${it.type}-${it.color_hex}`} style={styles.piece}>
            <View style={[styles.cap, styles.pieceCap, { backgroundColor: it.color_hex }, rimOf(C, it.color_hex)]}>
              <LinearGradient colors={[C.capHi, 'transparent', C.capLo]} style={[StyleSheet.absoluteFill, { borderRadius: 999 }]} pointerEvents="none" />
            </View>
            <View style={{ flex: 1, minWidth: 0 }}>
              <Txt v="bodySemi" numberOfLines={2}>
                {it.name}
              </Txt>
              <Txt v="small" color={C.muted} numberOfLines={1}>
                {it.color_name}
              </Txt>
              {wardrobeLook && (
                <View style={[styles.source, isOwnPiece(it) && styles.sourceOwn]}>
                  {isOwnPiece(it) && <HangerIcon size={12} color={C.ink} />}
                  <Txt v="tiny" color={isOwnPiece(it) ? C.ink : C.muted}>
                    {isOwnPiece(it) ? t.pieceOwn : t.pieceAi}
                  </Txt>
                </View>
              )}
            </View>
            {swapping === ii ? (
              <View style={styles.swapBusy}>
                <ActivityIndicator size="small" color={C.muted} />
              </View>
            ) : (
              <View accessible={false}>
                <Button
                  small
                  kind="ghost"
                  label={t.swapShort}
                  disabled={swapping !== null || rendering}
                  onPress={() => swap(ii)}
                  style={swapping !== null || rendering ? { opacity: 0.4 } : undefined}
                />
              </View>
            )}
          </View>
        ))}
        {notes.map((note) => (
          <Pressable
            key={note}
            accessibilityRole="button"
            onPress={() => router.push('/wardrobe/add')}
            style={({ pressed }) => [styles.gap, pressed && { opacity: 0.7 }]}>
            <HangerIcon size={20} color={C.ink} />
            <Txt v="small" style={{ flex: 1 }}>
              {note}
            </Txt>
            <Txt v="smallSemi" style={styles.link}>
              {t.gapAdd}
            </Txt>
          </Pressable>
        ))}
        {swapMsg && (
          <Txt v="small" color={C.danger} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
            {swapMsg}
          </Txt>
        )}
      </View>

      {/* why this outfit: the first sentence large, the rest as plain text */}
      <View style={styles.section}>
        <Txt v="h2" accessibilityRole="header">
          {t.why}
        </Txt>
        {!!whyLead && (
          <Txt v="title" style={{ marginTop: S.sm }}>
            {whyLead}
          </Txt>
        )}
        {whyRest.map((p, i) => (
          <Txt key={i} v="small" color={C.ink2} style={{ marginTop: S.sm }}>
            {p}
          </Txt>
        ))}
        {!!text.tip && (
          <View style={styles.tip}>
            <Txt v="smallSemi">{t.tip}</Txt>
            <Txt v="small" color={C.muted} style={{ marginTop: 2 }}>
              {text.tip}
            </Txt>
          </View>
        )}
        {/* the studies are about feelings */}
        {felt && <Pressable
          accessibilityRole="button"
          accessibilityState={{ expanded: sourcesOpen }}
          aria-expanded={sourcesOpen}
          onPress={() => setSourcesOpen(!sourcesOpen)}
          style={styles.sourcesHead}>
          <Txt v="smallSemi" color={C.muted}>
            {t.sourcesTitle}
          </Txt>
          <Feather name={sourcesOpen ? 'chevron-up' : 'chevron-down'} size={16} color={C.muted} />
        </Pressable>}
        {sourcesOpen && (
          <View style={{ gap: 6 }}>
            <Txt v="tiny" color={C.muted}>
              {t.sourcesNote}
            </Txt>
            {SOURCES.map((src) => (
              <Pressable key={src.url} accessibilityRole="link" onPress={() => Linking.openURL(src.url)} hitSlop={4}>
                <Txt v="tiny" color={C.muted} style={{ textDecorationLine: 'underline' }}>
                  {src.label}
                </Txt>
              </Pressable>
            ))}
          </View>
        )}
        {entry.weather && <WeatherCredit style={{ marginTop: S.md }} />}
        <View style={{ marginTop: S.sm }}>
          <ReportLink label={t.reportText} onPress={() => setReporting('text')} />
        </View>

        <AskFriends
          entry={entry}
          outfit={outfit}
          index={idx}
          photo={renderUri}
          lead={
            <Button
              label={t.worn}
              icon={worn ? 'check' : undefined}
              kind="primary"
              onPress={toggleWorn}
              style={{ paddingHorizontal: 12 }}
            />
          }
        />
        {thanks && (
          <Txt v="small" color={C.muted} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
            {t.feedbackThanks}
          </Txt>
        )}

        {photoMode || plate === 'offer' ? null : renderUri && !rendering ? (
          <View style={{ marginTop: S.xl }}>
            <LookGallery model={renderUri} outfit={outfit} pieces={entry.pieces?.[idx]} own={{ ...photos, ...cutouts }} tags={wardrobeLook} />
            {galleryLinks}
          </View>
        ) : (
          <Pressable
            accessibilityRole="button"
            disabled={rendering || swapping !== null}
            onPress={() => void doRender()}
            style={({ pressed }) => [styles.renderCta, pressed && { opacity: 0.8 }]}>
            {rendering ? <ActivityIndicator color={C.ink} /> : <Feather name="aperture" size={20} color={C.ink} />}
            <View style={{ flex: 1 }}>
              <Txt v="title">{rendering ? t.rendering : t.renderCta}</Txt>
              {wardrobeIsOpen && outfit.items.some((i) => i.wardrobe_id) && !rendering && (
                <Txt v="small" color={C.muted}>
                  {t.renderWithMine}
                </Txt>
              )}
            </View>
            {tier === 'free' ? (
              <View style={styles.badge}>
                <Txt v="tiny">{byPoint ? t.renderPoint : t.freeWeekly}</Txt>
              </View>
            ) : (
              <Feather name="chevron-right" size={22} color={C.muted} />
            )}
          </Pressable>
        )}
        {renderMsg && plate === 'pieces' && (
          <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
            {renderMsg}
          </Txt>
        )}

        {error && (
          <Txt v="small" color={C.danger} style={{ marginTop: S.lg }}>
            {error}
          </Txt>
        )}
        <Button label={t.again} icon="refresh-cw" kind="ghost" onPress={() => void again()} loading={loading} style={{ marginTop: S.xl }} />
        <Pressable accessibilityRole="button" onPress={removeThis} style={styles.deleteLink}>
          <Feather name="trash-2" size={14} color={C.muted} />
          <Txt v="small" color={C.muted} style={{ textDecorationLine: 'underline' }}>
            {t.deleteEntry}
          </Txt>
        </Pressable>
      </View>

      <ClosetWarning
        notice={warning}
        onClose={() => setWarning(null)}
        onFill={() => void again({})}
        onAnyway={() => void again({ only: true, anyway: true })}
        onChange={(pick) => openTab(`/?pick=${pick}`)}
      />
      <ReportSheet target={reporting} onClose={() => setReporting(null)} entry={entry} outfit={outfit} index={idx} onRedraw={(imageId) => void doRender(imageId)} />
      {sharable && <PublishSheet entry={entry} index={idx} open={publishing} onClose={() => setPublishing(false)} />}
      <ShareSheet visible={sharing} onClose={() => setSharing(false)} entry={entry} outfit={outfit} photos={photos} cutouts={cutouts} />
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

/** How much of the bottom of the night melts into the page; no text stands on it. */
const HERO_FADE = 56;
/** Width of a feeling's name in the mix (the longest is "Heyecanlı"), so all bars start at the same place. */
const LEVEL_NAME = 84;

/** Calls `run` once when it first appears. */
function RunOnce({ run }: { run: () => void }) {
  const first = useRef(run);
  useEffect(() => {
    first.current();
  }, []);
  return null;
}

/** A soft patch of night behind an icon that lies over the light. */
function Halo({ width, style }: { width: number; style: ViewStyle }) {
  const C = useColors();
  const id = `halo${width}`;
  return (
    <View pointerEvents="none" aria-hidden style={[{ position: 'absolute' }, style]}>
      <Svg width={width} height={76}>
        <Defs>
          <RadialGradient id={id} cx="50%" cy="50%" rx="50%" ry="50%">
            <Stop offset="0" stopColor={C.nightTop} stopOpacity={0.72} />
            <Stop offset="0.55" stopColor={C.nightTop} stopOpacity={0.6} />
            <Stop offset="1" stopColor={C.nightTop} stopOpacity={0} />
          </RadialGradient>
        </Defs>
        <Ellipse cx={width / 2} cy={38} rx={width / 2} ry={38} fill={`url(#${id})`} />
      </Svg>
    </View>
  );
}

const useStyles = makeStyles((C) =>
  StyleSheet.create({
    header: { flexDirection: 'row', justifyContent: 'space-between', marginTop: S.sm },
    hero: { marginHorizontal: -S.gutter, paddingHorizontal: S.gutter, overflow: 'hidden' },
    heroBody: { paddingTop: 44, paddingBottom: HERO_FADE + S.xs },
    summary: { marginTop: 2, maxWidth: 360 },
    menu: { position: 'absolute', right: S.gutter, zIndex: 10, minWidth: 220, paddingVertical: S.xs },
    menuItem: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 48, paddingHorizontal: S.lg },
    menuRule: { borderTopWidth: 1, borderTopColor: C.rule },
    support: { marginTop: S.lg },
    levels: { marginTop: S.xs, gap: S.xs },
    level: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 24 },
    levelNumber: { minWidth: 24, textAlign: 'right' },
    slot: { flex: 1, height: 6, borderRadius: R.pill, backgroundColor: C.paper3, borderWidth: 1, borderColor: C.rule, overflow: 'visible' },
    fill: {
      height: '100%',
      borderRadius: R.pill,
      shadowOpacity: 0.8,
      shadowRadius: 8,
      shadowOffset: { width: 0, height: 0 },
    },
    outfit: { marginTop: S.lg, overflow: 'hidden' },
    outfitTop: { padding: S.md, paddingHorizontal: S.lg },
    plateWrap: { marginHorizontal: S.lg, borderRadius: R.board, overflow: 'hidden' },
    offer: { marginHorizontal: S.lg, marginTop: S.md },
    caps: { flexDirection: 'row', gap: S.sm, padding: S.lg, paddingVertical: S.md },
    capItem: { flex: 1, minWidth: 0, alignItems: 'center', gap: 6 },
    cap: {
      width: '100%',
      aspectRatio: 1,
      maxWidth: 36,
      borderRadius: 999,
      overflow: 'hidden',
      ...lit(C, 'part'),
      borderTopWidth: 0,
    },
    pieceCap: { width: 32, height: 32 },
    section: { marginTop: 28 },
    piece: { flexDirection: 'row', alignItems: 'center', gap: S.md, paddingVertical: S.sm, borderTopWidth: 1, borderTopColor: C.rule },
    swapBusy: { width: 88, alignItems: 'center' },
    source: {
      alignSelf: 'flex-start',
      flexDirection: 'row',
      alignItems: 'center',
      gap: 4,
      marginTop: 6,
      paddingHorizontal: 10,
      paddingVertical: 3,
      borderRadius: R.pill,
      borderWidth: 1,
      borderColor: C.rule,
    },
    sourceOwn: { backgroundColor: C.accentSoft, borderColor: C.accentSoft },
    gap: {
      flexDirection: 'row',
      alignItems: 'center',
      gap: S.md,
      minHeight: 56,
      paddingVertical: S.md,
      borderTopWidth: 1,
      borderTopColor: C.rule,
      borderBottomWidth: 1,
      borderBottomColor: C.rule,
    },
    tip: { marginTop: S.lg, paddingTop: S.md, borderTopWidth: 1, borderTopColor: C.rule },
    sourcesHead: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44, marginTop: S.md },
    photoLinks: { flexDirection: 'row', flexWrap: 'wrap', columnGap: S.md, justifyContent: 'space-between', alignItems: 'center', marginTop: S.xs },
    linkHit: { minHeight: 44, justifyContent: 'center' },
    link: { textDecorationLine: 'underline', textDecorationColor: C.rule },
    photo: { width: '100%', aspectRatio: 0.75, borderRadius: R.board, backgroundColor: C.board },
    photoWait: { alignItems: 'center', justifyContent: 'center', gap: S.md },
    renderCta: {
      marginTop: S.xl,
      flexDirection: 'row',
      alignItems: 'center',
      gap: S.md,
      minHeight: 64,
      paddingVertical: S.md,
      borderTopWidth: 1,
      borderTopColor: C.rule,
      borderBottomWidth: 1,
      borderBottomColor: C.rule,
    },
    badge: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: R.pill, backgroundColor: C.paper3 },
    deleteLink: { flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'center', marginTop: S.lg, minHeight: 44 },
  }),
);
