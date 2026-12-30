# Test settings, applied before the app is imported by any test module.
import os
import tempfile

os.environ.pop("ANTHROPIC_API_KEY", None)
os.environ["SENSEA_RATE_LIMIT"] = "100000"
os.environ["SENSEA_FREE_DAILY"] = "100000"
os.environ["SENSEA_IP_DAILY"] = "100000"
os.environ["SENSEA_IP_SWAPS"] = "100000"
os.environ["SENSEA_IP_RATE_LIMIT"] = "100000"
os.environ["SENSEA_AUTH_RATE_LIMIT"] = "100000"
os.environ["SENSEA_SIGNUPS_PER_IP"] = "100000"
os.environ["SENSEA_DEV_TIERS"] = "1"
os.environ["SENSEA_REQUIRE_AUTH"] = "0"  # AI tests call without signing in; test_accounts covers sign-in
os.environ["SENSEA_DB"] = os.path.join(tempfile.mkdtemp(), "usage.db")

# Most tests are about what AI answers, so their guests have allowed it. test_consent.py takes the header off again.
from fastapi.testclient import TestClient  # noqa: E402

from app import consent  # noqa: E402

_init = TestClient.__init__


def _allowing(self, *args, **kwargs):
    _init(self, *args, **kwargs)
    self.headers[consent.GUEST_HEADER] = consent.AI_VERSION


TestClient.__init__ = _allowing
