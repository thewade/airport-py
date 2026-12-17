# Compatibility matrix

Record only tested combinations. The current minimum runtime is Python 2.7.

Unit tests and replay smoke checks (`tools/run_py27_tests.sh`) also run on Python 2.7.18 built with pyenv on the development Mac and in the `python:2.7.18-slim` container in CI. Those runs do not exercise PyObjC/CoreWLAN.

| macOS | Build | Hardware | Python | PyObjC | Apple command path | Scan | Differential | Notes |
|---|---|---|---|---|---|---|---|---|
| 27.0 | 26A5388g | Apple Silicon (local dev host) | 3.9.6 | via `uv` dev env | missing locally | ☑ | ☐ | CoreWLAN sample scan captured; BSSID null warning observed |
| 10.15.8 | 19H2036 | Intel (wades-mbp) | 2.7.16 + 3.8.2 | available in Python 2.7 env | /usr/local/bin/airport | ☑ | ☑ | Apple and CoreWLAN sample captures collected back-to-back over SSH |
| 27.2.1 | 26B131 | Mac16,12 arm64 (local dev host) | 3.14.3 (Homebrew framework) | 13.1 | missing locally | ☑ | ☐ | SSID/BSSID visible with Location Services; `scanRecord` RSN/WPA elements available (OBS-0003) |

## Legacy packaging pins

Open question: `setup.py` declares `pyobjc-framework-CoreWLAN; sys_platform == 'darwin'` in `install_requires`. Environment markers there need a newer setuptools than the pins below, and old Macs usually supply PyObjC from the system Python instead. Verify on the first legacy install.

Record the exact working versions for each legacy host. Start investigation with:

- pip 9.0.3 or the exact version proven to work on that host;
- setuptools below version 37;
- the PyObjC version bundled with or tested on that macOS release.

Do not update system Python packaging tools globally without a rollback plan.
