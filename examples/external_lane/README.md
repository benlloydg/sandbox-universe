# Example External Lane

This is a minimal installable lane package for contributors who want to verify the `LaneAdapter` entry-point workflow before wiring a real memory system.

It is deliberately simple and not a competitive baseline.

```bash
pip install -e . -e examples/external_lane
sandbox-universe list-lanes
sandbox-universe run --lane example-echo --universes-version v0 --output-dir /tmp/example-echo-v0
sandbox-universe validate-run /tmp/example-echo-v0 --lane example-echo
```

A real lane should replace `example_lane.py` with calls into the memory provider under test while preserving the same public contract: `probe()` returns health metadata, and `run()` returns a `LaneResult` with raw output plus command/evidence logs.
