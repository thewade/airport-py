"""Command-line entry point kept compatible with Python 2.7 and Python 3."""

from __future__ import absolute_import

import json
import sys
from optparse import OptionParser

from airport_repl import __version__
from airport_repl.compat import write_text
from airport_repl.corewlan import CoreWLANBackend, records_from_networks
from airport_repl.corewlan import _empty_text, _scan_networks
from airport_repl.corewlan import interpreter_bundle_id, location_gated
from airport_repl.formatter import format_records, format_security_debug


def build_parser():
    parser = OptionParser(
        usage="%prog [options]",
        version="%%prog %s" % __version__,
        description="CoreWLAN reimplementation of the macOS airport scan CLI",
    )
    parser.add_option(
        "-i",
        "--interface",
        dest="interface_name",
        help="scan a specific Wi-Fi interface",
    )
    parser.add_option(
        "--json",
        action="store_true",
        dest="as_json",
        default=False,
        help="emit normalized records as JSON",
    )
    parser.add_option(
        "--security-debug",
        action="store_true",
        dest="security_debug",
        default=False,
        help="append security integer and bit-level diagnostics",
    )
    parser.add_option(
        "--replay",
        dest="replay_path",
        metavar="CAPTURE",
        help="read networks from a saved capture file instead of scanning",
    )
    parser.add_option(
        "--save-capture",
        dest="save_capture_path",
        metavar="CAPTURE",
        help=(
            "write raw CoreWLAN values from this scan to a capture file "
            "(contains real SSIDs/BSSIDs; keep under captures/private/)"
        ),
    )
    parser.add_option(
        "--location-diagnostics",
        action="store_true",
        dest="location_diagnostics",
        default=False,
        help=(
            "report interpreter identity, code signature, Location Services "
            "authorization and whether scans expose SSID/BSSID"
        ),
    )
    return parser


def _run_location_diagnostics(options):
    from airport_repl import diagnostics

    try:
        backend = CoreWLANBackend(options.interface_name)
    except Exception as error:
        sys.stderr.write("diagnostics failed: %s\n" % error)
        return 1

    def scan_networks():
        # Plain scan without the prompt-and-retry path, to show the raw state.
        return _scan_networks(backend._resolve_interface())

    def write(text):
        write_text(sys.stdout, text)

    return diagnostics.run(scan_networks, write)


def _all_identifiers_blank(records):
    if not records:
        return False
    for record in records:
        if not _empty_text(record.ssid) or not _empty_text(record.bssid):
            return False
    return True


def _make_backend(options):
    if options.replay_path:
        from airport_repl.capture import ReplayBackend

        return ReplayBackend(options.replay_path)
    return CoreWLANBackend(options.interface_name)


def _save_capture(path, backend, networks):
    from airport_repl.capture import build_capture, dump_capture
    from airport_repl.capture import environment_metadata

    metadata = environment_metadata(backend.resolved_interface_name)
    handle = open(path, "w")
    try:
        dump_capture(build_capture(networks, metadata), handle)
    finally:
        handle.close()
    sys.stderr.write(
        "saved unsanitized capture to %s; sanitize before sharing\n" % path
    )


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    parser = build_parser()
    options, arguments = parser.parse_args(argv)
    if arguments:
        parser.error("unexpected arguments: %s" % " ".join(arguments))
    if options.replay_path and options.interface_name:
        parser.error("--interface cannot be combined with --replay")
    if options.location_diagnostics:
        if options.replay_path:
            parser.error("--location-diagnostics cannot be combined with --replay")
        return _run_location_diagnostics(options)

    try:
        backend = _make_backend(options)
        if options.save_capture_path:
            networks = backend.scan_networks()
            _save_capture(options.save_capture_path, backend, networks)
            records = records_from_networks(networks)
        else:
            records = backend.scan()
    except Exception as error:
        sys.stderr.write("scan failed: %s\n" % error)
        return 1

    if not options.replay_path and _all_identifiers_blank(records):
        from airport_repl.diagnostics import blank_scan_warning

        sys.stderr.write(
            blank_scan_warning(
                interpreter_bundle_id(), sys.executable, location_gated()
            )
        )

    if options.as_json:
        text = json.dumps(
            [record.as_dict() for record in records],
            indent=2,
            sort_keys=True,
            separators=(",", ": "),
        )
        write_text(sys.stdout, text + "\n")
    else:
        write_text(sys.stdout, format_records(records))
        if options.security_debug:
            write_text(sys.stdout, "\n")
            write_text(sys.stdout, format_security_debug(records))
    return 0
