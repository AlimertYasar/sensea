import { useEffect, useState } from 'react';
import { Modal, Pressable } from 'react-native';

import { PrivacyContent } from './PrivacyContent';
import { Txt } from './ui';
import { sendsDevice } from '@/lib/api';
import { useT } from '@/lib/i18n';
import { S, useColors } from '@/lib/theme';

/** One line where the phone's code is about to be sent: sign-in, sign-up and the guest trial. Hidden where none is sent. */
export function DeviceNote() {
  const C = useColors();
  const t = useT();
  const [shown, setShown] = useState(false);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    let live = true;
    void sendsDevice().then((yes) => live && setShown(yes));
    return () => {
      live = false;
    };
  }, []);
  if (!shown) return null;
  return (
    <>
      <Pressable accessibilityRole="button" onPress={() => setOpen(true)} style={{ marginTop: S.lg, minHeight: 44, justifyContent: 'center' }}>
        <Txt v="tiny" color={C.textDim} style={{ textAlign: 'center' }}>
          {t.deviceNote}{' '}
          <Txt v="tiny" color={C.textDim} style={{ textDecorationLine: 'underline' }}>
            {t.deviceNoteMore}
          </Txt>
        </Txt>
      </Pressable>
      <Modal visible={open} animationType="slide" presentationStyle="pageSheet" onRequestClose={() => setOpen(false)} aria-label={t.privacy}>
        <PrivacyContent onClose={() => setOpen(false)} />
      </Modal>
    </>
  );
}
