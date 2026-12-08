import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase


class PublicOriginTests(SimpleTestCase):
    def test_listener_addresses_cannot_be_printed_as_public_qr_destinations(self):
        for origin in ("http://0.0.0.0:8000", "http://[::]:8000"):
            with self.subTest(origin=origin):
                result = subprocess.run(
                    [
                        sys.executable, "-B", "-c",
                        "import os, sys; os.environ['EQUIPMENT_PUBLIC_ORIGIN'] = sys.argv[1]; "
                        "import config.settings",
                        origin,
                    ],
                    cwd=Path(__file__).resolve().parents[1],
                    capture_output=True, text=True, timeout=10,
                )

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("EQUIPMENT_PUBLIC_ORIGIN", result.stderr)
