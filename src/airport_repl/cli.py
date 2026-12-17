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
        epilog=(
            "Helping collect evidence? Run with --collect-evidence ~/Desktop "
            "--archive and send the .tar.gz file it names. Full steps: "
            "docs/collecting-evidence.md in the project repository."
        ),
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
        "--collect-evidence",
        dest="evidence_dir",
        metavar="DIR",
        help=(
            "run Apple airport -s, a CoreWLAN capture and airport -s again, and "
            "write them with host metadata to a new bundle directory inside DIR"
        ),
    )
    parser.add_option(
        "--sanitize",
        action="store_true",
        dest="sanitize",
        default=False,
        help=(
            "replace SSIDs/BSSIDs with consistent pseudonyms and leave out "
            "identifying extras (with --collect-evidence or --save-capture)"
        ),
    )
    parser.add_option(
        "--archive",
        action="store_true",
        dest="archive",
        default=False,
        help="also pack the evidence bundle into a .tar.gz",
    )
    parser.add_option(
        "--note",
        dest="note",
        metavar="TEXT",
        help="free-text note stored in the evidence metadata (e.g. what changed)",
    )
    parser.add_option(
        "--airport-path",
        dest="airport_path",
        metavar="PATH",
        help="Apple airport executable to use for evidence collection",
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


def _save_capture(path, backend, networks, sanitize=False):
    from airport_repl.capture import build_capture, dump_capture
    from airport_repl.capture import environment_metadata, sanitize_capture

    metadata = environment_metadata(backend.resolved_interface_name)
    capture = build_capture(networks, metadata)
    if sanitize:
        capture = sanitize_capture(capture)
    handle = open(path, "w")
    try:
        dump_capture(capture, handle)
    finally:
        handle.close()
    if sanitize:
        sys.stderr.write("saved sanitized capture to %s\n" % path)
    else:
        sys.stderr.write(
            "saved unsanitized capture to %s; sanitize before sharing\n" % path
        )


# Exit status when the bundle was written but a step failed.
EXIT_PARTIAL_EVIDENCE = 3


def _collect_evidence(options):
    from airport_repl import evidence

    try:
        result = evidence.collect(
            options.evidence_dir,
            interface_name=options.interface_name,
            sanitize=options.sanitize,
            note=options.note,
            airport_path=options.airport_path,
            archive=options.archive,
        )
    except Exception as error:
        sys.stderr.write("evidence collection failed: %s\n" % error)
        return 1

    write_text(sys.stdout, result.path + "\n")
    if result.archive_path:
        write_text(sys.stdout, result.archive_path + "\n")
    sys.stdout.flush()

    # stderr is read by people running the collection by hand; keep it plain
    # and end with what to do next (docs/collecting-evidence.md).
    if result.network_count is None:
        sys.stderr.write(
            "CoreWLAN capture failed; the reason is recorded in errors.txt\n"
        )
    else:
        sys.stderr.write("captured %d networks\n" % result.network_count)
    if result.identifiers_blank:
        from airport_repl.diagnostics import blank_scan_warning

        sys.stderr.write(
            blank_scan_warning(
                interpreter_bundle_id(), sys.executable, location_gated()
            )
        )
        sys.stderr.write(
            "If macOS asked to let Python use your location, allow it and "
            "run the command again.\n"
        )
    if result.failed_steps:
        sys.stderr.write(
            "Some steps failed (%s). That is expected on some Macs and the "
            "reasons are recorded inside. Send it anyway.\n"
            % ", ".join(result.failed_steps)
        )
    if result.sanitized:
        sys.stderr.write(
            "Network names and router addresses were replaced with stand-ins.\n"
        )
    else:
        sys.stderr.write(
            "It contains nearby network names and router addresses; share it "
            "privately, not publicly.\n"
        )
    if result.archive_path:
        sys.stderr.write("Done. Send this file: %s\n" % result.archive_path)
    else:
        sys.stderr.write("Done. Evidence folder: %s\n" % result.path)
    if result.failed_steps:
        return EXIT_PARTIAL_EVIDENCE
    return 0


def _check_option_combinations(parser, options):
    if options.replay_path and options.interface_name:
        parser.error("--interface cannot be combined with --replay")
    if options.evidence_dir:
        for flag, value in (
            ("--replay", options.replay_path),
            ("--save-capture", options.save_capture_path),
            ("--json", options.as_json),
            ("--security-debug", options.security_debug),
            ("--location-diagnostics", options.location_diagnostics),
        ):
            if value:
                parser.error("--collect-evidence cannot be combined with %s" % flag)
    else:
        for flag, value in (
            ("--archive", options.archive),
            ("--note", options.note),
            ("--airport-path", options.airport_path),
        ):
            if value:
                parser.error("%s requires --collect-evidence" % flag)
        if options.sanitize and not options.save_capture_path:
            parser.error("--sanitize requires --collect-evidence or --save-capture")


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    parser = build_parser()
    options, arguments = parser.parse_args(argv)
    if arguments:
        parser.error("unexpected arguments: %s" % " ".join(arguments))
    _check_option_combinations(parser, options)
    if options.evidence_dir:
        return _collect_evidence(options)
    if options.location_diagnostics:
        if options.replay_path:
            parser.error("--location-diagnostics cannot be combined with --replay")
        return _run_location_diagnostics(options)

    try:
        backend = _make_backend(options)
        if options.save_capture_path:
            networks = backend.scan_networks()
            _save_capture(
                options.save_capture_path, backend, networks, options.sanitize
            )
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
