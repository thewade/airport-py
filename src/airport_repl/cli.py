"""Command-line entry point kept compatible with Python 2.6."""

from __future__ import absolute_import

import json
import sys
from optparse import OptionParser

from airport_repl import __version__
from airport_repl.corewlan import CoreWLANBackend
from airport_repl.formatter import format_records


def build_parser():
    parser = OptionParser(
        usage="%prog [options]",
        version="%prog %s" % __version__,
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
    return parser


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    parser = build_parser()
    options, arguments = parser.parse_args(argv)
    if arguments:
        parser.error("unexpected arguments: %s" % " ".join(arguments))

    backend = CoreWLANBackend(options.interface_name)
    records = backend.scan()

    if options.as_json:
        json.dump([record.as_dict() for record in records], sys.stdout, indent=2)
        sys.stdout.write("\n")
    else:
        sys.stdout.write(format_records(records))
    return 0
