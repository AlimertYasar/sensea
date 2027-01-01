import { useState } from 'react';
import { ActivityIndicator } from 'react-native';

import { ExportSheet } from '@/components/ExportSheet';
import { PrivacyContent } from '@/components/PrivacyContent';
import { Row, Section } from '@/components/settings';
import { Txt } from '@/components/ui';
import { ApiError } from '@/lib/api';
import { answerAi, openPermission, useAi } from '@/lib/askAi';
import { ask } from '@/lib/confirm';
import { ExportLimit, downloadMyData } from '@/lib/exportData';
import { useLocale, useT } from '@/lib/i18n';
import { track } from '@/lib/monitoring';
import { goBack } from '@/lib/openTab';
import { useSession } from '@/lib/session';
import { useStore } from '@/lib/store';
import { S, useColors } from '@/lib/theme';

/** Profile > Privacy: the AI permission, the data download, and under them the text itself. */
export default function Privacy() {
  const C = useColors();
  const t = useT();
  const locale = useLocale();
  const on = useAi() === 'on';
  const at = useSession((s) => s.account?.ai_at);
  const paid = useStore((s) => s.tier !== 'free');
  const body = useStore((s) => s.pointsOn) ? t.aiWithdrawBodyPoints : t.aiWithdrawBody;
  const [busy, setBusy] = useState(false);
  const [proving, setProving] = useState(false);
  const [note, setNote] = useState<{ text: string; bad?: boolean } | null>(null);

  const day = on && at ? ` (${new Date(at * 1000).toLocaleDateString(locale === 'tr' ? 'tr-TR' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric' })})` : '';

  const permission = async () => {
    setNote(null);
    if (!on) return void openPermission();
    if (!(await ask(t.aiWithdrawTitle, paid ? `${body}\n\n${t.aiWithdrawPaid}` : body, t.aiWithdraw, t.cancel, true))) return;
    try {
      await answerAi(false, true);
      setNote({ text: t.aiWithdrawn });
    } catch (e) {
      setNote({ text: t.authErr[e instanceof ApiError ? e.code : 'other'] ?? t.authErr.other, bad: true });
    }
  };

  const download = async (pass: string) => {
    setProving(false);
    setBusy(true);
    setNote({ text: t.dataPreparing });
    track('data_export');
    try {
      await downloadMyData(pass);
      setNote(null);
    } catch (e) {
      setNote({ text: e instanceof ExportLimit ? t.dataLimit : t.dataFailed, bad: true });
    } finally {
      setBusy(false);
    }
  };

  return (
    <PrivacyContent onClose={() => goBack()}>
      <Section>
        <Row icon="cpu" label={`${t.aiRow}: ${on ? t.aiOn : t.aiOff}${day}`} onPress={() => void permission()} />
        <Row
          icon="download"
          label={t.dataDownload}
          chevron={false}
          disabled={busy}
          right={busy ? <ActivityIndicator size="small" color={C.muted} /> : undefined}
          onPress={() => {
            setNote(null);
            setProving(true);
          }}
        />
      </Section>
      {!on && paid && (
        <Txt v="small" style={{ marginTop: S.sm }}>
          {t.aiWithdrawPaid}
        </Txt>
      )}
      <Txt v="small" color={C.muted} style={{ marginTop: S.sm }}>
        {t.dataDownloadHint}
      </Txt>
      {note && (
        <Txt v="small" color={note.bad ? C.danger : C.ink} style={{ marginTop: S.sm }} accessibilityLiveRegion="polite">
          {note.text}
        </Txt>
      )}
      <ExportSheet open={proving} onClose={() => setProving(false)} onPass={(pass) => void download(pass)} />
    </PrivacyContent>
  );
}
