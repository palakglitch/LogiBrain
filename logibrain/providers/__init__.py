"""Tracking providers: where live parcel updates come from.
Each provider turns a tracking number into the same simple structure:
    {"status": <one of LOGIBRAIN's statuses>, "estimated_delivery": "YYYY-MM-DD" or None,
     "courier": str or None, "events": [{"timestamp", "location", "status", "details"}, ...]}"""
import os


class ProviderError(Exception):
    """A problem the customer can understand (bad key, no internet, rate limit...)."""


def get_provider():
    """The configured live provider, or None when no API key has been set.
    Set TRACK17_API_KEY (17TRACK) or SHIP24_API_KEY (Ship24). If both are set, 17TRACK is used
    unless TRACKING_PROVIDER=ship24."""
    track17 = os.environ.get("TRACK17_API_KEY", "").strip()
    ship24 = os.environ.get("SHIP24_API_KEY", "").strip()
    choice = os.environ.get("TRACKING_PROVIDER", "").strip().lower()
    if track17 and (choice != "ship24" or not ship24):
        from providers.track17 import Track17Provider
        return Track17Provider(track17)
    if ship24:
        from providers.ship24 import Ship24Provider
        return Ship24Provider(ship24)
    return None
