"""Read-only probing helpers for explicit Objective-C properties/KVC keys."""

from __future__ import absolute_import


SAFE_ATTRIBUTE_NAMES = (
    "ssid",
    "bssid",
    "rssiValue",
    "wlanChannel",
    "countryCode",
    "securityMode",
    "ibss",
)


def safe_probe(network, extra_kvc_keys=None):
    result = {"attributes": {}, "kvc": {}, "errors": {}}

    for name in SAFE_ATTRIBUTE_NAMES:
        try:
            value = getattr(network, name)
            if callable(value):
                value = value()
            result["attributes"][name] = value
        except Exception as error:
            result["errors"]["attribute:%s" % name] = repr(error)

    for key in extra_kvc_keys or []:
        try:
            result["kvc"][key] = network.valueForKey_(key)
        except Exception as error:
            result["errors"]["kvc:%s" % key] = repr(error)

    return result
