# Architecture

The dependency direction is:

```text
cli -> corewlan -> model
cli -> formatter -> model
probe -> corewlan
system_airport -> subprocess compatibility helper
flags -> no platform dependencies
```

CoreWLAN objects must not leak into formatting. Formatting must be testable on Linux without PyObjC.
