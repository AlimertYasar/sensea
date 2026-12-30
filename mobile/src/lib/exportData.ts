import { File, Paths } from 'expo-file-system';
import * as Sharing from 'expo-sharing';
import { Platform } from 'react-native';

import { exportUrl, photoHeaders } from './api';

const NAME = 'sensea-verilerim.zip';

/** Fetches everything in the account as one ZIP: a download in the browser, the share sheet on phones. */
export async function downloadMyData() {
  if (Platform.OS === 'web') {
    const res = await fetch(exportUrl, { headers: photoHeaders() });
    if (!res.ok) throw new Error(`export ${res.status}`);
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement('a');
    a.href = url;
    a.download = NAME;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60_000); // Safari still reads it after the click
    return;
  }
  const file = await File.downloadFileAsync(exportUrl, new File(Paths.cache, NAME), { idempotent: true, headers: photoHeaders() });
  await Sharing.shareAsync(file.uri, { mimeType: 'application/zip', UTI: 'public.zip-archive', dialogTitle: 'Sensea' });
}

/** Signing out: the journal is in that file. (Not right after sharing: on Android the other app may still be reading it.) */
export function forgetDownload() {
  if (Platform.OS === 'web') return;
  try {
    const file = new File(Paths.cache, NAME);
    if (file.exists) file.delete();
  } catch {}
}
