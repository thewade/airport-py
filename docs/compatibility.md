# Compatibility matrix

Record only tested combinations.

| macOS | Build | Hardware | Python | PyObjC | Apple command path | Scan | Differential | Notes |
|---|---|---|---|---|---|---|---|---|
| TODO | TODO | TODO | 2.6.x | TODO | TODO | ☐ | ☐ | Initial legacy host |
| TODO | TODO | TODO | current | current | TODO | ☐ | ☐ | Development host |

## Legacy packaging pins

Record the exact working versions for each legacy host. Start investigation with:

- pip 9.0.3 or the exact version proven to work on that host;
- setuptools below version 37;
- the PyObjC version bundled with or tested on that macOS release.

Do not update system Python packaging tools globally without a rollback plan.
