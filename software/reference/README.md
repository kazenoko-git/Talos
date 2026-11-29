# Reference models & image exporter

Bit-exact software reference for the frozen Talos 2 `SNN-0x21` numerical contract:

- **`spiking_oracle.py`**: Scalar LIF simulator maintaining persistent INT16 membranes, ceil-magnitude shift leak, and previous-step ternary recurrence.
- **`spiking_image.py`**: Exports validated little-endian 1,152-byte (`64×8`) sparse row-major SRAM images (`512 B` graph + `512 B` params + `128 B` membranes).
- **`test_spiking_oracle.py` / `test_spiking_image.py`**: Golden-byte and numerical edge-case tests.

Run reference tests:

```sh
.venv/bin/python -m pytest -q software/reference/test_spiking_oracle.py software/reference/test_spiking_image.py
make test-spiking   # full RTL vs. software comparisons
```

See the [numerical contract](../../docs/numerical-contract.md) and [implementation guide](../../docs/spiking-build.md). *(Abandoned dense oracle helpers were removed; Git history preserves them.)*
