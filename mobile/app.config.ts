import type { ConfigContext, ExpoConfig } from 'expo/config';

// Adds the sign-in pieces to app.json. Google sign-in on iOS needs the iOS OAuth client's
// "reversed client ID" as a URL scheme; it's derived here from EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID
// (set in EAS), so nothing secret or account-specific lives in the repo.
export default ({ config }: ConfigContext): ExpoConfig => {
  const iosClient = process.env.EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID ?? '';
  const reversed = iosClient ? iosClient.split('.').reverse().join('.') : '';
  const plugins = [...(config.plugins ?? []), 'expo-apple-authentication', ['expo-secure-store', { faceIDPermission: false }] as [string, object]]; // Face ID isn't used
  if (reversed) plugins.push(['@react-native-google-signin/google-signin', { iosUrlScheme: reversed }]);
  return {
    ...(config as ExpoConfig),
    ios: {
      ...config.ios,
      usesAppleSignIn: true,
      // each TestFlight upload needs a new number (.github/workflows/ios-testflight.yml)
      buildNumber: process.env.IOS_BUILD_NUMBER || config.ios?.buildNumber,
    },
    plugins,
  };
};
