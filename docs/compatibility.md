# Compatibility matrix

Record only tested combinations.

| macOS | Build | Hardware | Python | PyObjC | Apple command path | Scan | Differential | Notes |
|---|---|---|---|---|---|---|---|---|
| 27.0 | 26A5388g | Apple Silicon (local dev host) | 3.9.6 | via `uv` dev env | missing locally | ☑ | ☐ | CoreWLAN sample scan captured; BSSID null warning observed |
| 10.15.8 | 19H2036 | Intel (wades-mbp) | 2.7.16 + 3.8.2 | available in Python 2.7 env | /usr/local/bin/airport | ☑ | ☑ | Apple and CoreWLAN sample captures collected back-to-back over SSH |
| TODO | TODO | TODO | 2.6.x | TODO | TODO | ☐ | ☐ | Initial legacy host |
| TODO | TODO | TODO | current | current | TODO | ☐ | ☐ | Development host |

## Legacy packaging pins

Record the exact working versions for each legacy host. Start investigation with:

- pip 9.0.3 or the exact version proven to work on that host;
- setuptools below version 37;
- the PyObjC version bundled with or tested on that macOS release.

Do not update system Python packaging tools globally without a rollback plan.
