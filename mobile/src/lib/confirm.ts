import { Alert, Platform } from 'react-native';

/** A yes / no question; resolves to whether they said yes. */
export function ask(title: string, message: string, yes: string, no: string, danger = false): Promise<boolean> {
  if (Platform.OS === 'web') return Promise.resolve(!!globalThis.confirm?.(`${title}\n\n${message}`));
  return new Promise((done) =>
    Alert.alert(
      title,
      message,
      [
        { text: no, style: 'cancel', onPress: () => done(false) },
        { text: yes, style: danger ? 'destructive' : 'default', onPress: () => done(true) },
      ],
      { cancelable: true, onDismiss: () => done(false) },
    ),
  );
}
