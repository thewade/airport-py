from __future__ import absolute_import

from airport_repl import corewlan


class _FakeNetwork(object):
    def __init__(self, ssid=None, bssid=None, rssi=-60, channel=1, security="WPA2"):
        self._ssid = ssid
        self._bssid = bssid
        self._rssi = rssi
        self._channel = channel
        self._security = security

    def ssid(self):
        return self._ssid

    def bssid(self):
        return self._bssid

    def rssiValue(self):
        return self._rssi

    def wlanChannel(self):
        return _FakeChannel(self._channel)

    def countryCode(self):
        return "US"

    def fastestSupportedPHYMode(self):
        return 4

    def security(self):
        return 4

    def noiseMeasurement(self):
        return -90

    def ibss(self):
        return 0

    def __str__(self):
        return "CWNetwork<security=%s, ...>" % self._security


class _FakeChannel(object):
    def __init__(self, channel):
        self._channel = channel

    def channelNumber(self):
        return self._channel


def test_should_attempt_location_prompt_for_missing_ssid_on_14_plus():
    records = [corewlan.NetworkRecord(ssid="", bssid="")]
    assert corewlan._should_attempt_location_prompt(records, (14, 0))


def test_should_attempt_location_prompt_for_missing_bssid_on_13_plus():
    records = [corewlan.NetworkRecord(ssid="Cafe", bssid="")]
    assert corewlan._should_attempt_location_prompt(records, (13, 0))


def test_should_not_attempt_location_prompt_for_missing_bssid_on_10_15():
    records = [corewlan.NetworkRecord(ssid="Cafe", bssid="")]
    assert not corewlan._should_attempt_location_prompt(records, (10, 15, 8))


def test_scan_retries_once_after_location_prompt(monkeypatch):
    class _FakeInterface(object):
        pass

    class _FakeCWInterface(object):
        @staticmethod
        def interfaceNames():
            return ["en0"]

        @staticmethod
        def interfaceWithName_(name):
            assert name == "en0"
            return _FakeInterface()

    class _FakeFramework(object):
        CWInterface = _FakeCWInterface

    scan_calls = {"count": 0}

    def _fake_scan_networks(interface_obj):
        del interface_obj
        scan_calls["count"] += 1
        if scan_calls["count"] == 1:
            return [_FakeNetwork(ssid="", bssid="")]
        return [_FakeNetwork(ssid="Recovered", bssid="00:11:22:33:44:55")]

    monkeypatch.setattr(corewlan, "import_corewlan", lambda: _FakeFramework)
    monkeypatch.setattr(corewlan, "_scan_networks", _fake_scan_networks)
    monkeypatch.setattr(corewlan, "_should_attempt_location_prompt", lambda r: True)
    monkeypatch.setattr(
        corewlan,
        "_trigger_location_services_prompt",
        lambda timeout_seconds=8: (True, "Location permission request attempted"),
    )

    backend = corewlan.CoreWLANBackend()
    records = backend.scan()

    assert scan_calls["count"] == 2
    assert len(records) == 1
    assert records[0].ssid == "Recovered"
    assert records[0].raw["location_prompt_attempted"] == 1


def test_security_label_for_wpa2_aes_pattern():
    label, confidence, evidence = corewlan._airport_security_label(
        128, 3, "WPA2 Personal"
    )
    assert label == "WPA2(PSK/AES/AES)"
    assert confidence == "supported"
    assert evidence == "OBS-0002"


def test_security_label_for_transition_pattern():
    label, confidence, evidence = corewlan._airport_security_label(
        4224, 3, "WPA2/WPA3 Personal"
    )
    assert label == "WPA2(PSK,SAE/AES/AES)"
    assert confidence == "supported"
    assert evidence == "OBS-0002"


def test_security_label_falls_back_for_unmapped_value():
    label, confidence, evidence = corewlan._airport_security_label(None, None, "WEP")
    assert label == "WEP"
    assert confidence == "unknown"
    assert evidence == "OBS-UNMAPPED"
