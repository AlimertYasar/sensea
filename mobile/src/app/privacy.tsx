import { router } from 'expo-router';

import { PrivacyContent } from '@/components/PrivacyContent';

export default function Privacy() {
  return <PrivacyContent onClose={() => (router.canGoBack() ? router.back() : router.replace('/'))} />;
}
