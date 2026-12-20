"""Checks the live tracking connection with ONE tracking number.
Usage:   python tools/try_tracking.py <tracking number> [17TRACK courier code]
First set your key, for example (Windows Command Prompt):   set TRACK17_API_KEY=your-key"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import providers
from providers import ProviderError

if len(sys.argv) not in (2, 3):
    sys.exit("Usage: python tools/try_tracking.py <tracking number> [courier code]")
provider = providers.get_provider()
if provider is None:
    sys.exit("No API key is set. See docs/REAL_TRACKING_SETUP.md")

print("Using:", type(provider).__name__)
try:
    carrier = sys.argv[2] if len(sys.argv) == 3 else None
    raw = provider.request_raw(sys.argv[1].strip().upper(), carrier)
except ProviderError as err:
    sys.exit(f"Failed: {err}")

print("=== RAW REPLY (first 3000 characters) ===")
print(json.dumps(raw, indent=2)[:3000])
print("\n=== WHAT LOGIBRAIN UNDERSTOOD ===")
try:
    print(json.dumps(provider.parse(raw), indent=2))
except ProviderError as err:
    print("Nothing found:", err)
