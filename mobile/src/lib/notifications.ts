import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

import type { Locale } from './types';

// Local notifications only: scheduled on the phone, nothing goes through a server.
const isWeb = Platform.OS === 'web';

if (!isWeb) {
  Notifications.setNotificationHandler({
    handleNotification: async () => ({
      shouldShowBanner: true,
      shouldShowList: true,
      shouldPlaySound: false,
      shouldSetBadge: false,
    }),
  });
}

const TEXT = {
  tr: {
    morningTitle: 'Bugün nasıl hissediyorsun?',
    morningBody: [
      'Birkaç kelime yaz, renklerini birlikte bulalım.',
      'Güne nasıl başladın? Kombinin hazır olsun.',
      'Ruh haline uyan renkler seni bekliyor.',
    ],
    weeklyTitle: 'Haftalık duygu özetin hazır',
    weeklyBody: 'Bu hafta en çok ne hissettin, hangi renkleri giydin? Bir bak.',
    eveningTitle: 'Bugünkü kombin nasıldı?',
    eveningBody: 'Tek dokunuşla söyle; sonraki önerilerin sana daha çok benzesin.',
  },
  en: {
    morningTitle: 'How are you feeling today?',
    morningBody: [
      'Write a few words and we will find your colours.',
      'How did your day start? Let your outfit match it.',
      'Colours that fit your mood are waiting.',
    ],
    weeklyTitle: 'Your weekly mood summary is ready',
    weeklyBody: 'What did you feel most this week, and which colours did you wear? Take a look.',
    eveningTitle: 'How was today’s outfit?',
    eveningBody: 'Tell us with one tap, and your next suggestions will feel more like you.',
  },
};

export async function ensurePermission(): Promise<boolean> {
  if (isWeb) return false;
  const cur = await Notifications.getPermissionsAsync();
  if (cur.granted) return true;
  if (!cur.canAskAgain) return false;
  const req = await Notifications.requestPermissionsAsync();
  return req.granted;
}

export interface ReminderSettings {
  reminderOn: boolean;
  reminderHour: number;
  reminderMinute: number;
  weeklyOn: boolean;
  eveningOn: boolean;
  locale: Locale;
  /** evening "What do you have tomorrow?" at this time */
  planner?: { on: boolean; hour: number; minute: number; title: string; body: string };
  /** one-off morning notifications for planned days (already worded, with the forecast) */
  planMornings?: { at: Date; title: string; body: string }[];
}

let asked = 0;
let queue: Promise<void> = Promise.resolve();

/**
 * Re-create all scheduled reminders from the current settings (idempotent). One at a time, and only the newest
 * settings: two running together would clear first and then both add, so every reminder came twice.
 */
export function syncReminders(s: ReminderSettings): Promise<void> {
  if (isWeb) return Promise.resolve();
  const mine = ++asked;
  queue = queue.then(() => (mine === asked ? schedule(s) : undefined));
  return queue;
}

async function schedule(s: ReminderSettings) {
  try {
    await Notifications.cancelAllScheduledNotificationsAsync();
    const planned = s.planner?.on ? (s.planMornings ?? []) : [];
    if (!s.reminderOn && !s.weeklyOn && !s.eveningOn && !s.planner?.on) return;
    const perm = await Notifications.getPermissionsAsync();
    if (!perm.granted) return;
    if (Platform.OS === 'android') {
      await Notifications.setNotificationChannelAsync('reminders', {
        name: s.locale === 'tr' ? 'Hatırlatmalar' : 'Reminders',
        // AndroidImportance is re-exported with `export *`, which eslint-plugin-import can't follow (tsc can).
        // eslint-disable-next-line import/namespace
        importance: Notifications.AndroidImportance.DEFAULT,
      });
    }
    const L = TEXT[s.locale];
    if (s.reminderOn) {
      await Notifications.scheduleNotificationAsync({
        content: {
          title: L.morningTitle,
          body: L.morningBody[new Date().getDate() % L.morningBody.length],
          data: { url: '/?focus=1' }, // opens Bugün with the keyboard up
        },
        trigger: {
          type: Notifications.SchedulableTriggerInputTypes.DAILY,
          hour: s.reminderHour,
          minute: s.reminderMinute,
          channelId: 'reminders',
        },
      });
    }
    if (s.eveningOn) {
      await Notifications.scheduleNotificationAsync({
        content: { title: L.eveningTitle, body: L.eveningBody, data: { url: '/?ask=1' } },
        trigger: {
          type: Notifications.SchedulableTriggerInputTypes.DAILY,
          hour: 20,
          minute: 30,
          channelId: 'reminders',
        },
      });
    }
    if (s.planner?.on) {
      await Notifications.scheduleNotificationAsync({
        content: { title: s.planner.title, body: s.planner.body, data: { url: '/?plan=1' } },
        trigger: {
          type: Notifications.SchedulableTriggerInputTypes.DAILY,
          hour: s.planner.hour,
          minute: s.planner.minute,
          channelId: 'reminders',
        },
      });
    }
    // Planned days: a reminder that morning. It only opens the app; the outfit is made when they press the button.
    for (const m of planned) {
      await Notifications.scheduleNotificationAsync({
        content: { title: m.title, body: m.body, data: { url: '/?today=plan' } },
        trigger: { type: Notifications.SchedulableTriggerInputTypes.DATE, date: m.at, channelId: 'reminders' },
      });
    }
    if (s.weeklyOn) {
      await Notifications.scheduleNotificationAsync({
        content: { title: L.weeklyTitle, body: L.weeklyBody, data: { url: '/journal' } },
        trigger: {
          type: Notifications.SchedulableTriggerInputTypes.WEEKLY,
          weekday: 1, // Sunday
          hour: 19,
          minute: 0,
          channelId: 'reminders',
        },
      });
    }
  } catch {
    // Expo Go on some platforms or missing permission: reminders are best-effort
  }
}

/** Open the screen a tapped notification points to. Returns an unsubscribe function. */
export function listenForTaps(open: (url: string) => void) {
  if (isWeb) return () => {};
  const handle = (r: Notifications.NotificationResponse | null) => {
    const url = r?.notification.request.content.data?.url;
    if (typeof url !== 'string') return;
    Notifications.clearLastNotificationResponse(); // or signing in again would open it once more
    open(url);
  };
  Notifications.getLastNotificationResponseAsync().then(handle).catch(() => {});
  const sub = Notifications.addNotificationResponseReceivedListener(handle);
  return () => sub.remove();
}
