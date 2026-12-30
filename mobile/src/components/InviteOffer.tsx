import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { Row } from './settings';
import { getInvite } from '@/lib/api';
import { useT } from '@/lib/i18n';
import { plain } from '@/lib/invite';
import { S } from '@/lib/theme';

/** One quiet line where the week's free image has run out; only while an invite really brings images. */
export function InviteOffer() {
  const t = useT();
  const [images, setImages] = useState(0);
  useEffect(() => {
    let live = true;
    getInvite()
      .then((i) => live && setImages(i.offer ? i.images : 0))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, []);
  if (!images) return null;
  return (
    <View style={{ marginTop: S.md }}>
      <Row icon="gift" label={plain(t.inviteQuota, { n: images })} onPress={() => router.replace('/settings/invite')} />
    </View>
  );
}
