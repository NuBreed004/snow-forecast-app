# Lift sources by region

Each `*.py` file here runs inside `tools/lift_status.py` after its own sources and providers are defined, so it can
use `fetch`, `clean`, `nice_case`, `kind_of`, `hhmm`, `local_iso`, `NONE` and every `p_*` provider there. A file
adds to `SOURCES` (id → `{"resort", "provider", "operator", "url", "tz", ...}`) and, for a platform the main file
does not read yet, registers a new provider in `PROVIDERS`. Sources on one host are read one at a time; give
`"host"` when the provider reads another host than `url`'s.
