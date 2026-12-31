import { Directory, File, Paths } from 'expo-file-system';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import { Platform } from 'react-native';

import { relocateAll, strayPictures } from './localFiles';
import { oneByOne } from './oneByOne';

const isWeb = Platform.OS === 'web';

/** Resize a picked photo and return it as base64 JPEG (for upload) plus a display uri. */
export async function resizeToBase64(uri: string, width: number, compress = 0.8) {
  const ref = await ImageManipulator.manipulate(uri).resize({ width }).renderAsync();
  const out = await ref.saveAsync({ base64: true, compress, format: SaveFormat.JPEG });
  return { base64: out.base64 ?? '', uri: out.uri };
}

const LONG_SIDE = 1024;

/**
 * A wardrobe photo for upload and keeping: 1024 px on the long side, so photos taken sideways stay as sharp as upright ones.
 * The bounds go to the loader and photos are read one at a time: a 48 MP iPhone photo opened whole takes ~200 MB (twice that
 * while it is turned upright), and three at once made iOS close the app.
 */
export const wardrobePhoto = oneByOne(async (uri: string) => {
  const ref = await ImageManipulator.manipulate(uri, { maxWidth: LONG_SIDE, maxHeight: LONG_SIDE }).renderAsync();
  const out = await ref.saveAsync({ base64: true, compress: 0.82, format: SaveFormat.JPEG });
  return { base64: out.base64 ?? '', uri: out.uri };
});

/** The same as a PNG, so a cleaned piece keeps its transparent background. */
export async function resizeToPng(uri: string, width: number) {
  const ref = await ImageManipulator.manipulate(uri).resize({ width }).renderAsync();
  return (await ref.saveAsync({ base64: true, format: SaveFormat.PNG })).base64 ?? '';
}

/** A wardrobe picture as shown in the app, for the realistic photo: PNG, because a cleaned piece is see-through. */
export const pictureForServer = oneByOne(async (uri: string) => {
  const ref = await ImageManipulator.manipulate(uri, { maxWidth: 640, maxHeight: 640 }).renderAsync();
  return (await ref.saveAsync({ base64: true, format: SaveFormat.PNG })).base64 ?? '';
});

/** Keeps a picture from the server on this device (inline on the website) and returns its uri. */
export async function savePicture(id: string, url: string, headers?: Record<string, string>): Promise<string> {
  if (isWeb) {
    const res = await fetch(url, { headers });
    if (!res.ok) throw new Error(`picture ${res.status}`);
    const blob = await res.blob();
    return new Promise((done, fail) => {
      const r = new FileReader();
      r.onload = () => done(String(r.result));
      r.onerror = () => fail(r.error);
      r.readAsDataURL(blob);
    });
  }
  return (await File.downloadFileAsync(url, new File(dir('renders'), `${id}.webp`), { idempotent: true, headers })).uri;
}

/** Points saved pictures at today's documents folder (see localFiles.ts). On the website they are inline. */
export const atHome = <D extends Parameters<typeof relocateAll>[0]>(data: D): D => (isWeb ? data : relocateAll(data, Paths.document.uri));

function dir(name: string) {
  const d = new Directory(Paths.document, name);
  d.create({ intermediates: true, idempotent: true });
  return d;
}

/** Persist a base64 JPEG in the app's private documents folder and return its uri. */
export function saveJpeg(folder: 'wardrobe' | 'renders', id: string, base64: string): string {
  const clean = base64.startsWith('data:') ? base64.split(',', 2)[1] : base64;
  if (isWeb) return `data:image/jpeg;base64,${clean}`; // web preview: keep inline
  const f = new File(dir(folder), `${id}.jpg`);
  f.create({ overwrite: true });
  f.write(clean, { encoding: 'base64' });
  return f.uri;
}

/**
 * Same for a PNG with transparency (background-removed wardrobe pieces).
 * `data` is base64 / a data URI from the server, or a file:// URI.
 */
export function savePng(folder: 'wardrobe', id: string, data: string): string {
  if (!isWeb && data.startsWith('file:')) {
    const dest = new File(dir(folder), `${id}-cut.png`);
    if (dest.exists) dest.delete();
    const src = new File(data);
    src.copy(dest);
    try {
      src.delete(); // temporary file from the cutout module
    } catch {}
    return dest.uri;
  }
  const clean = data.startsWith('data:') ? data.split(',', 2)[1] : data;
  if (isWeb) return `data:image/png;base64,${clean}`;
  const f = new File(dir(folder), `${id}-cut.png`);
  f.create({ overwrite: true });
  f.write(clean, { encoding: 'base64' });
  return f.uri;
}

export function deleteLocal(uri: string) {
  if (isWeb || uri.startsWith('data:')) return;
  try {
    new File(uri).delete();
  } catch {}
}

const FOLDERS = ['wardrobe', 'renders'] as const;

/** Signed out or another account: no picture of this one stays on the phone. */
export function clearPictures() {
  if (isWeb) return; // inline in the saved data
  for (const name of FOLDERS) {
    try {
      dir(name).delete();
    } catch {}
  }
}

/** Once at start-up: pictures of deleted outfits and pieces, and drawings that were replaced, free their space. */
export function sweepPictures(data: { entries: unknown[]; wardrobe: unknown[] }) {
  if (isWeb || !(data.entries.length || data.wardrobe.length)) return; // nothing read: maybe the data couldn't be, so keep them
  try {
    const files = FOLDERS.flatMap((name) => dir(name).list().map((f) => `${name}/${f.name}`));
    for (const f of strayPictures(files, data)) deleteLocal(`${Paths.document.uri.replace(/\/+$/, '')}/${f}`);
  } catch {}
}
