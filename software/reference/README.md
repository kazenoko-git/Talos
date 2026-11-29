# Reference models and export

The current scalar `spiking_oracle.py` maintains real LIF state and spikes across steps. `spiking_image.py` exports the implemented sparse row-major memory image; `test_spiking_image.py` checks exact bytes. See [the working build](../../docs/spiking-build.md). The abandoned dense oracle and packing helpers have been removed; their history remains in Git.

Tests: `.venv/bin/python -m pytest -q software/reference/test_spiking_oracle.py software/reference/test_spiking_image.py`. Complete RTL comparisons: `make test-spiking`. Harder temporal/recurrence ablations additionally use NumPy from `scripts/requirements-analysis.txt`.
