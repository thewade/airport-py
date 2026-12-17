"""Command-line entry point kept compatible with Python 2.7 and Python 3."""

from __future__ import absolute_import

import json
import sys
from optparse import OptionParser

from airport_repl import __version__
from airport_repl.compat import write_text
from airport_repl.corewlan import CoreWLANBackend, records_from_networks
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
    return parser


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
