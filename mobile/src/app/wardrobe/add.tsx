import Feather from '@expo/vector-icons/Feather';
import { Image } from 'expo-image';
import * as ImagePicker from 'expo-image-picker';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Alert, Platform, Pressable, ScrollView, StyleSheet, TextInput, View } from 'react-native';

import { BatchAdd } from '@/components/BatchAdd';
import { Garment } from '@/components/garments';
import { PaletteIcon } from '@/components/PaletteIcon';
import { PieceCut } from '@/components/PieceCut';
import { TypeSheet } from '@/components/TypeSheet';
import { Button, Chip, IconButton, Panel, Screen, Segmented, Txt, TILE_SCALE, useLargeText } from '@/components/ui';
import { ApiError, cutoutGarment, getMe, productGarment, syncProductCredits, tagGarment } from '@/lib/api';
import { aiNow, needAi, openPermission, useAi } from '@/lib/askAi';
import { BATCH_MAX } from '@/lib/batch';
import { CUT_TYPES, GARMENT_SLOTS } from '@/lib/catalog';
import { fmt, useLocale, useT } from '@/lib/i18n';
import { deleteLocal, saveJpeg, savePng, wardrobePhoto } from '@/lib/media';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { buyPack, getPacks, type Pack } from '@/lib/purchases';
import { isShade, nearShades } from '@/lib/shades';
import { newId, useStore } from '@/lib/store';
import { wardrobeTypes } from '@/lib/styleQuiz';
import { F, R, S, makeStyles, rimOf, useColors } from '@/lib/theme';
import type { Cut, Slot, Warmth, WardrobeItem } from '@/lib/types';

const PLACES: Slot[] = ['top', 'outer', 'bottom', 'one_piece', 'shoes', 'accessory'];
const PRESETS: [string, string][] = [
  ['black', '#1C1C1E'], ['white', '#F5F5F2'], ['grey', '#9A9AA0'], ['navy', '#1F2A44'], ['beige', '#D8C7A8'],
  ['brown', '#6B4A34'], ['olive', '#5E6243'], ['denim', '#4A6A96'], ['blue', '#3A6FD8'], ['green', '#3E8E5E'],
  ['red', '#C8323C'], ['yellow', '#F2C230'], ['pink', '#E89AB5'],
];

export default function AddPiece() {
  const C = useColors();
  const styles = useStyles();
  const t = useT();
  const large = useLargeText();
  const locale = useLocale();
  const { id } = useLocalSearchParams<{ id?: string }>();
  const existing = useStore((s) => s.wardrobe.find((w) => w.id === id));
  const installId = useStore((s) => s.installId);
  const add = useStore((s) => s.addWardrobeItem);
  const update = useStore((s) => s.updateWardrobeItem);
  const remove = useStore((s) => s.removeWardrobeItem);

  const leave = () => goBack('/wardrobe');
  const [photo, setPhoto] = useState<{ uri: string; base64: string } | null>(null);
  // the image kept as cutoutUri for a new photo: the chosen product shot, or a background-removed photo
  const [cutout, setCutout] = useState<string | null>(null);
  const [cutKind, setCutKind] = useState<'product' | 'bg' | null>(null);
  // the cleaned picture put aside when the original is chosen for a new photo
  const [kept, setKept] = useState<{ data: string; kind: 'product' | 'bg' } | null>(null);
  const [cutFailed, setCutFailed] = useState(false);
  const [cutting, setCutting] = useState(false);
  const [batch, setBatch] = useState<string[] | null>(null);
  const [fetching, setFetching] = useState(false); // the gallery is open, or still handing over the chosen photos
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const ai = useAi();
  const [read, setRead] = useState(false); // the new photo was read by AI; without permission type and colour are picked by hand
  const [unread, setUnread] = useState(false); // the photo couldn't be read (busy, offline): nothing is known about the piece yet
  const [review, setReview] = useState(false);
  const [type, setType] = useState(existing?.type ?? 'tshirt');
  const [name, setName] = useState(existing?.name ?? '');
  const [color, setColor] = useState<{ hex: string; name: string }>(
    existing ? { hex: existing.color_hex, name: existing.color_name } : { hex: '#9A9AA0', name: '' },
  );
  const [detected, setDetected] = useState<{ hex: string; name: string } | null>(null);
  const [warmth, setWarmth] = useState<Warmth>(existing?.warmth ?? 'medium');
  const [cut, setCut] = useState<Cut | null>(existing?.cut ?? null);
  const [cutGuessed, setCutGuessed] = useState(false);
  const [pickedPlace, setPlace] = useState<Slot | null>(null);
  const place = pickedPlace ?? GARMENT_SLOTS[type];
  const [lead, setLead] = useState(existing?.type ?? null); // the kind read from the photo (or saved) opens the list, in sight
  const fit = useStore((s) => s.profile.fit);
  const types = useMemo(() => wardrobeTypes(place, fit, lead), [place, fit, lead]);
  const [allTypes, setAllTypes] = useState(false); // the full list with a search field is open
  const everyType = useMemo(() => PLACES.flatMap((s) => wardrobeTypes(s, fit, lead)), [fit, lead]);
  const [shadesOf, setShadesOf] = useState<string | null>(null); // the colour whose close shades are shown; stays while trying them
  const shades = useMemo(() => (shadesOf ? nearShades(shadesOf) : []), [shadesOf]);
  const dots: [string, string][] = [...(detected ? [[detected.name, detected.hex] as [string, string]] : []), ...PRESETS.map(([k, hx]) => [t.colorNames[k], hx] as [string, string])];
  if (color.name && !dots.some(([, hx]) => hx === color.hex)) dots.unshift([color.name, color.hex]); // a close shade, or a saved piece's own colour
  const pickType = (g: string) => {
    // "baggy" was said about trousers: it doesn't carry over to a top
    if (GARMENT_SLOTS[g] !== GARMENT_SLOTS[type]) setCut(null);
    setType(g);
  };
  const places = PLACES.filter((s) => s === place || wardrobeTypes(s, fit, lead).length > 0);
  // product shot: the candidate waiting for "use this / try again / original", progress, notes and the monthly count
  const [details, setDetails] = useState<string | null>(null);
  const [candidate, setCandidate] = useState<string | null>(null);
  const [making, setMaking] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const [limitHit, setLimitHit] = useState(false);
  const [dailyHit, setDailyHit] = useState(false);
  const [productsLeft, setProductsLeft] = useState<number | null>(null);
  // bought pack shots (used after the monthly ones), the store's packs, and the pack being bought
  const [credits, setCredits] = useState(0);
  const [today, setToday] = useState<number | null>(null); // tries left today
  const [packs, setPacks] = useState<Pack[]>([]);
  const [buying, setBuying] = useState<string | null>(null);
  const job = useRef<AbortController | null>(null);

  useEffect(() => {
    let live = true;
    getMe(installId)
      .then((me) => {
        if (!live || me.tier !== 'plus') return;
        setProductsLeft(me.products_left ?? null);
        setCredits(me.product_credits ?? 0);
        // a pack bought earlier but not credited yet (app closed right after paying) is picked up here
        syncProductCredits(installId).then((r) => live && setCredits(r.credits)).catch(() => {});
        getPacks().then((p) => live && setPacks(p)).catch(() => {});
      })
      .catch(() => {});
    return () => {
      live = false;
      job.current?.abort();
    };
  }, [installId]);

  const takePhoto = async () => {
    setError(null);
    const perm = await ImagePicker.requestCameraPermissionsAsync();
    if (!perm.granted) return setError(t.cameraDenied);
    const res = await ImagePicker.launchCameraAsync({ mediaTypes: ['images'], quality: 0.9, allowsEditing: true, aspect: [4, 5] });
    if (!res.canceled && res.assets?.[0]) await addOne(res.assets[0].uri);
  };

  // One photo opens the form below; several go one after another on the batch screen. No cropping in either.
  const pickPhotos = async () => {
    setError(null);
    // The gallery closes at once, but iOS answers only when every photo is there: ones kept in iCloud are downloaded first.
    // The waiting text is already behind the gallery, so it is what shows when the gallery closes.
    setFetching(true);
    const res = await ImagePicker.launchImageLibraryAsync({
      // the files are copied as they are: re-encoding opens every photo at full size (see wardrobePhoto)
      quality: 1, preferredAssetRepresentationMode: ImagePicker.UIImagePickerPreferredAssetRepresentationMode.Current,
      mediaTypes: ['images'], allowsMultipleSelection: ai !== 'off', selectionLimit: BATCH_MAX, orderedSelection: true,
    }).catch(() => null);
    setFetching(false);
    if (!res) return setError(t.photosNotFetched);
    if (res.canceled || !res.assets?.length) return;
    // several at once are read by AI one after another; without it they are added one by one
    if (res.assets.length > 1 && (await allowed())) setBatch(res.assets.map((a) => a.uri));
    else await addOne(res.assets[0].uri);
  };

  /** Asked once, with the first photo; a later no is explained on the form. */
  const allowed = async () => aiNow() === 'on' || (aiNow() === 'ask' && (await needAi('piece')));

  const addOne = async (uri: string) => {
    job.current?.abort();
    setPhoto(null);
    setBusy(true);
    setCutout(null);
    setCutKind(null);
    setKept(null);
    setCutFailed(false);
    setCandidate(null);
    setNote(null);
    setLimitHit(false);
    try {
      await identify(await wardrobePhoto(uri));
    } catch {
      setBusy(false); // a file that can't be read as a picture
      setError(t.tagFailed);
    }
  };

  // Reads type, colour and the rest from the photo, then makes the product shot. Also "try again" after a failed reading.
  const identify = async (small: { uri: string; base64: string }) => {
    let tagged: { b64: string; type: string; hex: string; name: string; details: string | null } | null = null;
    setBusy(true);
    setError(null);
    setUnread(false);
    setRead(false);
    setPhoto(small);
    if (!(await allowed())) return setBusy(false);
    try {
      // Tag first (the product shot prompt needs it); the product shot follows as its own, cancellable step.
      const tag = await tagGarment(small.base64, locale, installId, false, false);
      setRead(true);
      setType(tag.type);
      setLead(tag.type);
      setShadesOf(null);
      setPlace(null);
      setName(tag.name);
      setColor({ hex: tag.color_hex, name: tag.color_name });
      setDetected({ hex: tag.color_hex, name: tag.color_name });
      setWarmth(tag.warmth);
      setCut(tag.cut ?? null);
      setCutGuessed(!!tag.cut);
      setReview(tag.needs_review);
      setDetails(tag.details ?? null);
      tagged = { b64: small.base64, type: tag.type, hex: tag.color_hex, name: tag.color_name, details: tag.details ?? null };
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'server';
      setError(code === 'not_garment' ? t.errNotGarment : code === 'network' ? t.errNetwork : code === 'quota' ? t.batchTagLimit : code === 'rate' ? t.errRate : t.tagFailed);
      setUnread(code !== 'not_garment' && code !== 'quota');
    } finally {
      setBusy(false);
    }
    if (tagged) void makeProduct(tagged);
  };

  // A new cleaned picture for a saved piece, under a new file name so cached images of the old one aren't shown.
  const replaceCut = (piece: WardrobeItem, data: string, shown = true) => {
    const uri = savePng('wardrobe', `${piece.id}-${Date.now().toString(36)}`, data);
    for (const old of [piece.cutoutUri, piece.cleanUri]) if (old) deleteLocal(old);
    update(piece.id, { ...(shown ? { cutoutUri: uri, cleanUri: undefined } : { cutoutUri: undefined, cleanUri: uri }), clear: undefined, clearTries: undefined });
  };

  // Background removal alone: the fallback when no product shot could be made. Returns whether it worked.
  const removeBackground = async (fresh?: string): Promise<boolean> => {
    const source = fresh ?? photo?.base64 ?? null;
    if (!source && !existing) return false;
    setError(null);
    setCutting(true);
    try {
      const b64 = source ?? (await wardrobePhoto(existing!.photoUri)).base64;
      const res = await cutoutGarment(b64, installId);
      if (res.cutout) {
        setCutFailed(false);
        if (source) {
          setCutout(res.cutout);
          setCutKind('bg');
          setKept(null);
        } else if (existing) replaceCut(existing, res.cutout);
        return true;
      }
      setCutFailed(true);
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'server';
      setCutFailed(true);
      if (code !== 'quota') setError(code === 'network' ? t.errNetwork : code === 'plus' ? t.upgradePlus : code === 'rate' ? t.errRate : t.cutoutFailed);
    } finally {
      setCutting(false);
    }
    return false;
  };

  // Wardrobe photo -> product shot on white. A new photo falls back to background removal when it fails.
  const makeProduct = async (src?: { b64: string; type: string; hex: string; name: string; details: string | null }, again = false) => {
    if (!src && !photo && !existing) return;
    if (!(await needAi('piece'))) return;
    job.current?.abort();
    const ctrl = new AbortController();
    job.current = ctrl;
    // the shot on screen stays until a better one is there: a failed "try again" must not lose it
    const previous = src ? null : candidate;
    setError(null);
    setNote(null);
    setMaking(true);
    const isNew = !!src || !!photo;
    let fallback = false;
    let limit: 'month' | 'day' | null = null;
    try {
      const b64 = src?.b64 ?? photo?.base64 ?? (await wardrobePhoto(existing!.photoUri)).base64;
      const res = await productGarment(
        { image_b64: b64, type: src?.type ?? type, color_hex: src?.hex ?? color.hex, color_name: src?.name ?? color.name, details: src ? src.details : details, again, colour_chosen: !src && isShade(color.hex) },
        installId,
        ctrl.signal,
      );
      if (job.current !== ctrl) return;
      setProductsLeft(res.remaining);
      setToday(res.today ?? null);
      if (res.credits !== undefined) setCredits(res.credits);
      if (res.product_image) setCandidate(res.product_image);
      else fallback = true;
    } catch (e) {
      if (job.current !== ctrl) return;
      const code = e instanceof ApiError ? e.code : 'server';
      if (code === 'cancelled') return;
      if (code === 'quota') {
        limit = 'month';
        fallback = true;
        setProductsLeft(0);
        setCredits(0);
        setLimitHit(true);
      } else if (code === 'product_daily') {
        limit = 'day';
        fallback = true;
        setLimitHit(true);
      } else if (code === 'plus') setError(t.upgradePlus);
      else if (code === 'network') setError(t.errNetwork);
      else if (code === 'rate') setError(t.errRate);
      else fallback = true;
    } finally {
      if (job.current === ctrl) {
        job.current = null;
        setMaking(false);
      }
    }
    if (!fallback) return;
    if (limit === 'day') setDailyHit(true);
    if (previous) return setNote(limit === 'day' ? t.productDailyPlain : limit ? t.productLimitPlain : t.productFailedPlain);
    // a new photo, or an older piece that still has its background: clean the background instead
    const plain = isNew ? !!src || (!cutout && !kept) : !existing?.cutoutUri && !existing?.cleanUri;
    const cleaned = plain ? await removeBackground(src?.b64) : false;
    setNote(
      limit === 'day'
        ? cleaned ? t.productDaily : t.productDailyPlain
        : limit ? (cleaned ? t.productLimit : t.productLimitPlain) : cleaned ? t.productFailed : t.productFailedPlain,
    );
  };

  // Extra product shots: buy a pack in the store, then the server credits it from RevenueCat.
  const purchase = async (pack: Pack) => {
    setError(null);
    setBuying(pack.id);
    try {
      if ((await buyPack(pack)) !== 'done') return;
      let res = await syncProductCredits(installId);
      if (!res.added) {
        await new Promise((ok) => setTimeout(ok, 2500)); // the store can take a moment to reach RevenueCat
        res = await syncProductCredits(installId);
      }
      setCredits(res.credits);
      if (res.credits > 0) {
        setLimitHit(false);
        setNote(t.productPackAdded.replace('{n}', String(res.added || pack.shots)));
      } else setNote(t.productPackPending);
    } catch (e) {
      const code = e instanceof ApiError ? e.code : 'server';
      setError(code === 'network' ? t.errNetwork : t.productPackFailed);
    } finally {
      setBuying(null);
    }
  };

  const cancelProduct = () => {
    job.current?.abort();
    job.current = null;
    setMaking(false);
  };

  const chooseCandidate = () => {
    if (!candidate) return;
    if (photo) {
      setCutout(candidate);
      setCutKind('product');
      setKept(null);
    } else if (existing) {
      replaceCut(existing, candidate);
      setCutKind('product');
    }
    setCandidate(null);
    setNote(null);
  };

  const chooseOriginal = () => {
    setCandidate(null);
    setNote(null);
    setCutKind(null);
    // the cleaned picture is only put aside: going back to it must not need another conversion
    if (photo) {
      if (cutout) setKept({ data: cutout, kind: cutKind ?? 'bg' });
      else if (candidate) setKept({ data: candidate, kind: 'product' });
      setCutout(null);
    } else if (existing?.cutoutUri) update(existing.id, { cutoutUri: undefined, cleanUri: existing.cutoutUri });
    else if (existing && candidate) replaceCut(existing, candidate, false);
  };

  const chooseClean = () => {
    setNote(null);
    if (photo && kept) {
      setCutout(kept.data);
      setCutKind(kept.kind);
      setKept(null);
    } else if (existing?.cleanUri) update(existing.id, { cutoutUri: existing.cleanUri, cleanUri: undefined });
  };

  const save = () => {
    const slot = GARMENT_SLOTS[type] ?? 'top';
    const finalName = name.trim() || t.garment[type] || type;
    const fits = CUT_TYPES.has(type) ? cut : null;
    // saved without a tap on "use this": the shot on screen is meant, it must not be dropped for the raw photo
    const picture = candidate ?? cutout;
    if (existing) {
      if (candidate) replaceCut(existing, candidate);
      update(existing.id, { type, slot, name: finalName, color_hex: color.hex, color_name: color.name || finalName, warmth, cut: fits });
    } else if (photo) {
      const nid = newId();
      add({
        id: nid,
        slot,
        type,
        name: finalName,
        color_hex: color.hex,
        color_name: color.name || finalName,
        warmth,
        ...(fits ? { cut: fits } : {}),
        photoUri: saveJpeg('wardrobe', nid, photo.base64),
        ...(picture ? { cutoutUri: savePng('wardrobe', nid, picture) } : {}),
        ...(!picture && kept ? { cleanUri: savePng('wardrobe', nid, kept.data) } : {}),
        createdAt: Date.now(),
      });
      track('wardrobe_add');
    }
    leave();
  };

  const confirmDelete = () => {
    const go = () => {
      if (!existing) return;
      deleteLocal(existing.photoUri);
      if (existing.cutoutUri) deleteLocal(existing.cutoutUri);
      if (existing.cleanUri) deleteLocal(existing.cleanUri);
      remove(existing.id);
      leave();
    };
    if (Platform.OS === 'web') {
      if (globalThis.confirm?.(t.deletePieceConfirm)) go();
    } else {
      Alert.alert(t.deletePiece, t.deletePieceConfirm, [
        { text: t.cancel, style: 'cancel' },
        { text: t.delete, style: 'destructive', onPress: go },
      ]);
    }
  };

  if (batch) return <BatchAdd uris={batch} />;

  const original = photo?.uri ?? existing?.photoUri;
  const shownPhoto = cutout ?? photo?.uri ?? existing?.cutoutUri ?? existing?.photoUri;
  const isCut = !!(cutout || (!photo && existing?.cutoutUri));
  const ready = !!shownPhoto && !busy;
  const badge = photo ? (cutKind === 'product' ? t.productBadge : cutKind === 'bg' ? t.cutoutReady : null) : null;
  // offer a product shot: an older piece, or a new photo that didn't end with one (cancelled, failed, original kept)
  const byHand = !!photo && !busy && !read && !unread && ai !== 'on';
  const offerProduct = ready && !byHand && !making && !candidate && !cutting && !limitHit && cutKind !== 'product' && !unread && (!!photo || !!existing);
  // product shots used up and the background still there: background removal stays available
  const offerCut = ready && !byHand && limitHit && !cutting && (photo ? !cutout && !kept && cutFailed : !!existing && !existing.cutoutUri && !existing.cleanUri);
  const left =
    productsLeft !== null
      ? [t.productLeft.replace('{n}', String(productsLeft)), today !== null && today <= 10 ? fmt(t.productToday, { n: today }) : null, credits > 0 ? t.productCredits.replace('{n}', String(credits)) : null]
          .filter(Boolean)
          .join(' · ')
      : null;
  // one tap between the original and the cleaned picture, both stay on the device
  const settled = ready && !making && !candidate && !cutting;
  const hasClean = photo ? !!kept : !!existing?.cleanUri;
  // monthly shots and credits used up (not today's attempt cap): offer the store's extra packs
  const offerPacks = ready && limitHit && !dailyHit && !making && packs.length > 0;

  return (
    <Screen edges={['top', 'bottom']} sheet>
      <View style={styles.header}>
        <Txt v="h2" accessibilityRole="header" style={{ flex: 1 }}>
          {existing ? existing.name : t.addPiece}
        </Txt>
        <IconButton icon="x" label={t.close} onPress={leave} />
      </View>

      {!shownPhoto && (fetching || busy) ? (
        <View style={styles.fetching} accessibilityLiveRegion="polite" testID="photos-fetching">
          <ActivityIndicator color={C.text} />
          <Txt v="h3" style={{ textAlign: 'center' }}>
            {t.photosFetching}
          </Txt>
          <Txt v="small" color={C.muted} style={{ textAlign: 'center' }}>
            {t.photosFetchingHint}
          </Txt>
        </View>
      ) : !shownPhoto ? (
        <View style={{ gap: S.md, marginTop: S.xl }}>
          <Txt v="body" color={C.textDim}>
            {t.wardrobeHint}
          </Txt>
          {Platform.OS !== 'web' && <Button label={t.takePhoto} icon="camera" onPress={() => void takePhoto()} />}
          <Button label={t.fromLibrary} icon="image" kind="ghost" onPress={() => void pickPhotos()} testID="pick-photos" />
          <Txt v="small" color={C.muted}>
            {fmt(t.batchPickHint, { n: BATCH_MAX })}
          </Txt>
        </View>
      ) : candidate && !making ? (
        <Panel style={{ marginTop: S.lg, gap: S.md }}>
          <View style={styles.compare} testID="product-compare">
            {([[t.productBefore, original, false], [t.productAfter, candidate, true]] as const).map(([label, uri, after]) => (
              <View key={label} style={{ flex: 1, gap: 6 }}>
                <Txt v="label" color={C.muted}>
                  {label}
                </Txt>
                <View style={[styles.compareTile, after && styles.compareAfter]}>
                  <Image source={{ uri }} style={StyleSheet.absoluteFill} contentFit="contain" />
                </View>
              </View>
            ))}
          </View>
          {left && (
            <Txt v="tiny" color={C.muted} testID="product-left">
              {left}
            </Txt>
          )}
          <Button label={t.productUse} icon="check" onPress={chooseCandidate} testID="product-use" />
          {!limitHit && <Button label={t.productRetry} icon="refresh-cw" kind="ghost" onPress={() => makeProduct(undefined, true)} testID="product-retry" />}
          <Button label={t.productOriginal} icon="image" kind="ghost" onPress={chooseOriginal} testID="product-original" />
        </Panel>
      ) : (
        <View style={styles.photoWrap}>
          <Image source={{ uri: shownPhoto }} style={styles.photo} contentFit={isCut ? 'contain' : 'cover'} />
          {badge && !busy && !making && (
            <View style={styles.cutBadge}>
              <Feather name={cutKind === 'product' ? 'check' : 'scissors'} size={12} color={C.nightInk} />
              <Txt v="tiny" color={C.nightInk}>
                {badge}
              </Txt>
            </View>
          )}
          {(busy || cutting || making) && (
            <View style={styles.busy} accessibilityLiveRegion="polite">
              <ActivityIndicator color={C.nightInk} />
              <Txt v="smallSemi" color={C.nightInk}>
                {busy ? t.analyzing : making ? t.productWorking : t.cutoutWorking}
              </Txt>
              {making && (
                <>
                  <Txt v="tiny" color={C.nightMuted}>
                    {t.productWorkingHint}
                  </Txt>
                  <Button small kind="ghost" label={t.productCancel} icon="x" onPress={cancelProduct} style={{ marginTop: S.sm }} testID="product-cancel" />
                </>
              )}
            </View>
          )}
        </View>
      )}

      {note && !making && (limitHit || cutKind === 'bg') && (
        <Panel style={styles.notice}>
          <Feather name="info" size={20} color={C.text} />
          <Txt v="small" color={C.text} style={{ flex: 1 }} accessibilityLiveRegion="polite" testID="product-note">
            {note}
          </Txt>
        </Panel>
      )}
      {note && !making && !limitHit && cutKind !== 'bg' && (
        <Txt v="small" color={C.muted} style={{ marginTop: S.md }} accessibilityLiveRegion="polite" testID="product-note">
          {note}
        </Txt>
      )}

      {byHand && (
        <Panel style={{ marginTop: S.md, gap: S.md }}>
          <Txt v="small">{t.aiWhy.piece}</Txt>
          <Button small kind="ghost" label={t.aiOpen} onPress={() => void openPermission().then((ok) => {
            if (ok && photo) void identify(photo);
          })} />
        </Panel>
      )}

      {unread && ready && (
        <View style={[styles.cutRow, large && styles.stacked]}>
          <Txt v="small" color={C.text} style={!large && { flex: 1 }} accessibilityLiveRegion="polite">
            {[error, t.tagRetryHint].filter(Boolean).join(' ')}
          </Txt>
          <Button small kind="ghost" icon="refresh-cw" label={t.productRetry} onPress={() => photo && void identify(photo)} testID="tag-retry" />
        </View>
      )}

      {offerProduct && (
        <View style={[styles.cutRow, large && styles.stacked]}>
          <View style={[!large && { flex: 1 }, { gap: 2 }]}>
            <Txt v="small" color={C.text}>
              {t.productMakeHint}
            </Txt>
            {left && (
              <Txt v="tiny" color={C.muted}>
                {left}
              </Txt>
            )}
          </View>
          <Button
            small
            kind="ghost"
            icon={photo || note ? 'refresh-cw' : 'star'}
            label={photo || note ? t.productRetry : t.productMake}
            onPress={() => makeProduct()}
            testID="product-btn"
          />
        </View>
      )}

      {settled && isCut && (
        <Button small kind="ghost" icon="image" label={t.productOriginal} onPress={chooseOriginal} style={styles.toOriginal} testID="use-original" />
      )}
      {settled && !isCut && hasClean && (
        <Button small kind="ghost" icon="corner-up-left" label={t.productBack} onPress={chooseClean} style={styles.toOriginal} testID="use-clean" />
      )}

      {offerPacks && (
        <Panel style={{ marginTop: S.md, gap: S.sm }}>
          <Txt v="h3">{t.productPackTitle}</Txt>
          <Txt v="small" color={C.muted}>
            {t.productPackHint}
          </Txt>
          {packs.map((p) => (
            <View key={p.id} style={styles.packRow}>
              <Txt v="body" style={{ flex: 1 }}>
                {t.productPackShots.replace('{n}', String(p.shots))}
              </Txt>
              <Button
                small
                label={p.price}
                onPress={() => void purchase(p)}
                loading={buying === p.id}
                disabled={!!buying}
                testID={`pack-${p.shots}`}
              />
            </View>
          ))}
        </Panel>
      )}

      {offerCut && (
        <View style={[styles.cutRow, large && styles.stacked]}>
          <Txt v="small" color={C.muted} style={!large && { flex: 1 }} accessibilityLiveRegion="polite">
            {photo ? t.cutoutFailed : t.cutoutMissing}
          </Txt>
          <Button
            small
            kind="ghost"
            icon={photo ? 'refresh-cw' : 'scissors'}
            label={photo ? t.cutoutRetry : t.cutoutRemove}
            onPress={() => void removeBackground()}
            loading={cutting}
            testID="cutout-btn"
          />
        </View>
      )}

      {error && !unread && (
        <Txt v="small" color={C.danger} style={{ marginTop: S.lg }} accessibilityLiveRegion="polite">
          {error}
        </Txt>
      )}

      {ready && (
        <>
          {review && (
            <Txt v="small" color={C.textDim} style={{ marginTop: S.lg }}>
              {t.needsReview}
            </Txt>
          )}
          <View style={styles.typeHead}>
            <Txt v="smallSemi" color={C.textDim}>
              {t.pieceType}
            </Txt>
            <Pressable accessibilityRole="button" onPress={() => setAllTypes(true)} hitSlop={{ left: 12, right: 12 }} style={styles.seeAll} testID="type-all">
              <Feather name="search" size={16} color={C.ink} />
              <Txt v="smallSemi">{t.seeAll}</Txt>
            </Pressable>
          </View>
          <TypeSheet
            visible={allTypes}
            onClose={() => setAllTypes(false)}
            types={everyType}
            value={type}
            color={color.hex}
            onPick={(g) => {
              pickType(g);
              setLead(g); // first in the row below, in sight
              setPlace(null);
              setAllTypes(false);
            }}
          />
          {/* too many types for one row: the place in the outfit first */}
          <View style={styles.places}>
            {places.map((s) => (
              <Chip key={s} label={t.slot[s]} selected={s === place} onPress={() => setPlace(s)} />
            ))}
          </View>
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
            {types.map((g) => (
              <Pressable
                key={g}
                accessibilityRole="radio"
                accessibilityState={{ checked: g === type }}
                aria-checked={g === type}
                onPress={() => pickType(g)}
                style={[styles.typeChip, g === type && styles.typeOn]}>
                <Garment type={g} color={color.hex} size={40} />
                <Txt v="tiny" color={g === type ? C.text : C.textDim} numberOfLines={3} maxFontSizeMultiplier={1.1} style={styles.typeName}>
                  {t.garment[g]}
                </Txt>
              </Pressable>
            ))}
          </ScrollView>

          {CUT_TYPES.has(type) && (
            <View style={{ marginTop: S.xl }}>
              <PieceCut
                type={type}
                value={cut}
                hint={cutGuessed ? t.pieceCutGuess : cut ? undefined : t.pieceCutAsk}
                onChange={(c) => {
                  setCut(c);
                  setCutGuessed(false);
                }}
              />
            </View>
          )}

          <Txt v="smallSemi" color={C.textDim} style={styles.label}>
            {t.pieceName}
          </Txt>
          <TextInput keyboardAppearance={C.scheme} accessibilityLabel={t.pieceName} value={name} onChangeText={setName} maxLength={48} autoComplete="off" style={styles.input} placeholderTextColor={C.textFaint} />

          <View style={styles.typeHead}>
            <Txt v="smallSemi" color={C.textDim} style={{ flexShrink: 1 }}>
              {t.pieceColor}: {color.name}
            </Txt>
            {/* poor light turns navy into black: only the shades it can be mixed up with */}
            <Pressable
              accessibilityRole="button"
              accessibilityState={{ expanded: !!shadesOf }}
              aria-expanded={!!shadesOf}
              onPress={() => setShadesOf(shadesOf ? null : color.hex)}
              hitSlop={{ left: 12, right: 12 }}
              style={styles.seeAll}
              testID="shades-btn">
              <PaletteIcon size={18} color={C.ink} />
              <Txt v="smallSemi">{t.pieceShades}</Txt>
            </Pressable>
          </View>
          {shadesOf && (
            <View style={styles.shades} testID="shades">
              {shades.map(([k, hx]) => {
                const on = color.hex === hx;
                return (
                  <Pressable
                    key={k}
                    accessibilityRole="radio"
                    accessibilityLabel={t.shadeNames[k]}
                    accessibilityState={{ checked: on }}
                    aria-checked={on}
                    onPress={() => setColor({ hex: hx, name: t.shadeNames[k] })}
                    style={styles.shade}>
                    <View style={[styles.colorDot, { backgroundColor: hx }, rimOf(C, hx), on && styles.colorOn]} />
                    <Txt v="tiny" color={on ? C.text : C.textDim} numberOfLines={2} maxFontSizeMultiplier={TILE_SCALE} style={styles.typeName}>
                      {t.shadeNames[k]}
                    </Txt>
                  </Pressable>
                );
              })}
            </View>
          )}
          <View style={styles.colors}>
            {dots.map(([label, hx]) => (
              <Pressable
                key={label + hx}
                accessibilityRole="radio"
                accessibilityLabel={label}
                accessibilityState={{ checked: color.hex === hx }}
                aria-checked={color.hex === hx}
                onPress={() => {
                  setColor({ hex: hx, name: label });
                  if (shadesOf) setShadesOf(hx);
                }}
                style={[styles.colorDot, { backgroundColor: hx }, rimOf(C, hx), color.hex === hx && styles.colorOn]}>
                {detected && hx === detected.hex && <Feather name="zap" size={12} color="#fff" />}
              </Pressable>
            ))}
          </View>

          <Txt v="smallSemi" color={C.textDim} style={styles.label}>
            {t.warmthLabel}
          </Txt>
          <Segmented<Warmth>
            options={(['light', 'medium', 'warm'] as const).map((k) => ({ key: k, label: t.warmth[k] }))}
            value={warmth}
            onChange={setWarmth}
          />

          <Button label={existing ? t.save : t.saveToWardrobe} onPress={save} disabled={making || cutting} style={{ marginTop: S.xl }} testID="piece-save" />
          {existing && (
            <View style={styles.anchorBox}>
              <Button
                label={t.outfitWithThis}
                icon="layers"
                kind="ghost"
                onPress={() => {
                  leave();
                  router.navigate({ pathname: '/', params: { anchor: existing.id } });
                }}
              />
              <Txt v="tiny" color={C.textFaint} style={{ textAlign: 'center' }}>
                {t.outfitWithThisHint}
              </Txt>
            </View>
          )}
          {existing && <Button label={t.deletePiece} icon="trash-2" kind="ghost" onPress={confirmDelete} style={{ marginTop: S.md }} />}
        </>
      )}
    </Screen>
  );
}

const useStyles = makeStyles((C) => StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.sm },
  photoWrap: { marginTop: S.lg, borderRadius: R.board, overflow: 'hidden', backgroundColor: C.board },
  photo: { width: '100%', aspectRatio: 0.8 },
  busy: {
    position: 'absolute', top: 0, left: 0, right: 0, bottom: 0,
    backgroundColor: C.nightTop + 'C7',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
  },
  cutBadge: {
    position: 'absolute',
    left: 12,
    bottom: 12,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 99,
    backgroundColor: C.nightTop + 'B3',
  },
  compare: { flexDirection: 'row', gap: S.md },
  compareTile: { aspectRatio: 0.8, borderRadius: R.board - 6, overflow: 'hidden', backgroundColor: C.board },
  compareAfter: { backgroundColor: '#FFFFFF' },
  packRow: { flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 48 },
  fetching: { marginTop: S.xl * 2, alignItems: 'center', gap: S.md, paddingHorizontal: S.lg },
  notice: { marginTop: S.md, flexDirection: 'row', alignItems: 'flex-start', gap: S.md },
  cutRow: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.md },
  stacked: { flexDirection: 'column', alignItems: 'stretch' },
  toOriginal: { alignSelf: 'flex-start', minHeight: 44, marginTop: S.md },
  anchorBox: { marginTop: S.md, gap: 6 },
  label: { marginTop: S.xl, marginBottom: S.sm },
  typeHead: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.lg },
  seeAll: { flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 44 },
  places: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, paddingBottom: S.md },
  typeChip: { width: 76, alignItems: 'center', gap: 4, paddingVertical: 8, borderRadius: 14, backgroundColor: C.surface, borderWidth: 2, borderColor: C.surface },
  typeName: { textAlign: 'center', paddingHorizontal: 2 },
  typeOn: { borderColor: C.brandSoft },
  input: { height: 52, paddingHorizontal: 16, borderRadius: R.input, backgroundColor: C.surface, color: C.text, fontFamily: F.body, fontSize: 16 },
  colors: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  shades: { flexDirection: 'row', flexWrap: 'wrap', rowGap: S.md, paddingVertical: S.md, marginBottom: S.lg, borderRadius: R.input, backgroundColor: C.surface },
  shade: { width: '25%', alignItems: 'center', gap: 6 },
  colorDot: { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center' },
  colorOn: { borderWidth: 3, borderColor: C.text },
}));
