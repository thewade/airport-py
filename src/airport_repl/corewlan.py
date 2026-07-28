"""PyObjC/CoreWLAN acquisition boundary.

Integrate the user's known-good sample scan here. Keep selector/version
compatibility in this module and preserve every raw field used by research.
"""

from __future__ import absolute_import


class CoreWLANUnavailable(RuntimeError):
    pass


class ScanNotIntegrated(NotImplementedError):
    pass


def import_corewlan():
    try:
        import CoreWLAN
    except ImportError as error:
        raise CoreWLANUnavailable(
            "CoreWLAN PyObjC bindings are unavailable: %s" % (error,)
        )
    return CoreWLAN


class CoreWLANBackend(object):
    def __init__(self, interface_name=None):
        self.interface_name = interface_name
        self.framework = import_corewlan()

    def scan(self):
        """Return a list of NetworkRecord instances.

        Paste/adapt the existing scan implementation here. Do not add guessed
        flag meanings in this layer.
        """
        raise ScanNotIntegrated(
            "CoreWLAN scan sample has not yet been integrated into corewlan.py"
        )
