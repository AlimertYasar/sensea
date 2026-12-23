
import { goBack } from '@/lib/openTab';
import { PrivacyContent } from '@/components/PrivacyContent';

export default function Privacy() {
  return <PrivacyContent onClose={() => goBack()} />;
}
