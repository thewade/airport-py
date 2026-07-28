"""Stable, loss-preserving network model."""

from __future__ import absolute_import


class NetworkRecord(object):
    """Normalized scan record with interpreted and raw fields."""

    FIELD_NAMES = (
        "ssid",
        "bssid",
        "rssi",
        "channel",
        "ht",
        "country_code",
        "security",
        "raw",
    )

    def __init__(
        self,
        ssid=None,
        bssid=None,
        rssi=None,
        channel=None,
        ht=None,
        country_code=None,
        security=None,
        raw=None,
    ):
        self.ssid = ssid
        self.bssid = bssid
        self.rssi = rssi
        self.channel = channel
        self.ht = ht
        self.country_code = country_code
        self.security = security or []
        self.raw = raw or {}

    def as_dict(self):
        return {
            "ssid": self.ssid,
            "bssid": self.bssid,
            "rssi": self.rssi,
            "channel": self.channel,
            "ht": self.ht,
            "country_code": self.country_code,
            "security": list(self.security),
            "raw": dict(self.raw),
        }
