PYTHON ?= python3
VENV := .venv
VENV_PYTHON := $(VENV)/bin/python

.PHONY: help setup check-env

help:
	@echo "make setup      Create local Python environment and install simulation dependencies"
	@echo "make check-env  Check development dependencies (does not run RTL tests)"

setup:
	$(PYTHON) -m venv $(VENV)
	$(VENV_PYTHON) -m pip install -r test/requirements.txt

check-env:
	$(VENV_PYTHON) scripts/check_environment.py

.PHONY: test-spiking test-host setup-analysis area-spiking

test-spiking:
	$(VENV_PYTHON) -m pytest -q software/reference/test_spiking_oracle.py software/reference/test_spiking_image.py test/test_spiking_engine.py test/test_spiking_system.py

test-host:
	mkdir -p build/host
	$(CC) -std=c99 -Wall -Wextra -Werror test/test_talos_host.c software/host/talos.c -o build/host/test_talos_host
	build/host/test_talos_host

setup-analysis:
	$(VENV_PYTHON) -m pip install -r scripts/requirements-analysis.txt

area-spiking:
	$(VENV_PYTHON) scripts/prepare_gf180_analysis_library.py
	$(VENV_PYTHON) scripts/measure_spiking_core_area.py

.PHONY: test-sqi
test-sqi:
	SNN_QUAD=1 SNN_CACHE=0 $(VENV_PYTHON) -m pytest -q test/test_spiking_system.py
