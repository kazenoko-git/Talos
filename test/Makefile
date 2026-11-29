# Makefile for Cocotb simulation
# See https://docs.cocotb.org/

SIM ?= icarus
FST ?= -fst
TOPLEVEL_LANG ?= verilog
# Absolute path to test and src directories
TEST_DIR := $(shell dirname $(realpath $(lastword $(MAKEFILE_LIST))))
SRC_DIR  := $(realpath $(TEST_DIR)/../src)

DUT ?= submission

ifeq ($(DUT),submission)
    TOPLEVEL = tb
    COCOTB_TEST_MODULES = test_submission
    ifeq ($(GATES),yes)
        COMPILE_ARGS += -DGL_TEST -DFUNCTIONAL -DUSE_POWER_PINS -DSIM -DUNIT_DELAY=\#1
        VERILOG_SOURCES += $(PDK_ROOT)/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu7t5v0/verilog/primitives.v
        VERILOG_SOURCES += $(PDK_ROOT)/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu7t5v0/verilog/gf180mcu_fd_sc_mcu7t5v0.v
        VERILOG_SOURCES += $(TEST_DIR)/gate_level_netlist.v
    else
        PROJECT_SOURCES = project.v talos_spiking_core.v spiking_engine.v lif_update.v host_spi.v spi_ram.v
    endif
    VERILOG_SOURCES += $(TEST_DIR)/spi_sram_model.v
else ifeq ($(DUT),output_scaler)
    PROJECT_SOURCES = output_scaler.v
    TOPLEVEL = tb_output_scaler
    COCOTB_TEST_MODULES = test_output_scaler
else
    PROJECT_SOURCES = ternary_pe.v
    TOPLEVEL = tb_ternary_pe
    COCOTB_TEST_MODULES = test_ternary_pe
endif

SIM_BUILD = $(TEST_DIR)/sim_build/$(DUT)/$(if $(filter yes,$(GATES)),gl,rtl)
VERILOG_SOURCES += $(addprefix $(SRC_DIR)/,$(PROJECT_SOURCES))
COMPILE_ARGS += -I$(SRC_DIR)
VERILOG_SOURCES += $(TEST_DIR)/$(if $(filter submission,$(DUT)),tb.v,$(TOPLEVEL).v)
export PYTHONPATH := $(TEST_DIR)/..:$(TEST_DIR):$(PYTHONPATH)

include $(shell cocotb-config --makefiles)/Makefile.sim
