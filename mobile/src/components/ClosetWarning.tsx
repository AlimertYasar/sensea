import { router } from 'expo-router';
import { Platform, View } from 'react-native';

import { closetKind, closetText, type ClosetNotice } from '@/lib/closet';
import { useT } from '@/lib/i18n';
import { S, useColors } from '@/lib/theme';
import { Button, Sheet, Txt } from './ui';

/** iOS opens no sheet while another is still closing. */
const NEXT_SHEET = Platform.OS === 'ios' ? 400 : 0;

/** Why no outfit can be made of the user's own pieces, and the ways out. Nothing was counted. */
export function ClosetWarning({
  notice,
  onClose,
  onFill,
  onAnyway,
  onChange,
}: {
  notice: ClosetNotice | null;
  onClose: () => void;
  /** this one outfit with suggestions; the switch stays as it is */
  onFill: () => void;
  onAnyway: () => void;
  onChange: (what: 'season' | 'occasion') => void;
}) {
  const C = useColors();
  const t = useT();
  if (!notice) return null;
  const kind = closetKind(notice.why);
  const { title, body } = closetText(notice, t);
  const go = (then: () => void) => () => {
    onClose();
    then();
  };
  return (
    <Sheet visible onClose={onClose} title={title}>
      <Txt v="body" color={C.ink2} testID="closet-warning">
        {body}
      </Txt>
      <View style={{ gap: S.sm, marginTop: S.xl }}>
        {kind === 'missing' ? (
          <Button label={t.closetAdd} onPress={go(() => router.push('/wardrobe/add'))} />
        ) : (
          <>
            <Button label={t.closetAnyway} onPress={go(onAnyway)} />
            <Button
              kind="ghost"
              label={kind === 'weather' ? t.closetOtherSeason : t.closetOtherOccasion}
              onPress={go(() => setTimeout(() => onChange(kind === 'weather' ? 'season' : 'occasion'), NEXT_SHEET))}
            />
          </>
        )}
        <Button kind="ghost" label={t.closetFill} onPress={go(onFill)} />
      </View>
    </Sheet>
  );
}
