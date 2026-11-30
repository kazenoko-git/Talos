# Talos 2 carrier: first design brief

30 November 2026. Planning and reference pin mapping only; no schematic, PCB or manufacturing BOM is approved. The submitted chip remains unchanged: 3.3 V, approximately 27 MHz, 64×8, INT16 membranes, cache off and quad SRAM.

## Connector findings

Kai pointed to wafer.space's chip-on-board reference. Its public Run 2 full-slot PCB uses a 70-contact, 0.4 mm-pitch HCTL `HC-PBB40C-70DP-0.4V-02` footprint (U101). The Run 1 reference names LCSC C19089236 and the DS mating candidate C19089262 (`HC-PBB40C-70DS-0.4V-2.0-02`). Another symbol in the Run 2 schematic references a 3.0 mm DS variant. Choose the mate from the delivered module's mechanical specification, not from the similar names alone.

The public repository says connector choices and pinouts are run-specific. It currently provides Run 1 and Run 2 references, not a confirmed Hack Club module release. The reference 1×1 label describes a full wafer.space die package, not Talos's 2×2 internal tile allocation.

`reference-pinmap.csv` joins the reference PCB's actual connector pad nets to the pinned multiplexer wrapper. It is not a released Hack Club connector pinout. Pin numbers are contact numbers, not a top-view drawing; verify mating orientation. In particular, bond pad 0 is reference connector pin 8, not pin 1. Do not use the old “bond pad + 1” breakout table as this connector's numbering rule.

Before freezing J1, obtain the actual module revision, mating part and stack height, pin-1/orientation drawing, PCB outline/keepout, and rail requirements. This blocks manufacturing the connector section, not planning the SRAM/host circuitry.

## Signal plan

| Function | ASIC signal | Reference connector pin | Connection |
| --- | --- | ---: | --- |
| Host clock | ui[0] | 35 | Host SCK |
| Host data in | ui[1] | 34 | Host MOSI |
| Host select | ui[2] | 33 | Host CS#, weak pull-up |
| Host data out | uo[0] | 70 | Host MISO |
| Result interrupt | uo[1] | 69 | Optional host GPIO |
| Busy | uo[2] | 68 | Optional host GPIO |
| SRAM clock | uio[0] | 43 | SRAM pin 6 |
| SRAM IO0 | uio[1] | 42 | SRAM pin 5 |
| SRAM IO1 | uio[2] | 41 | SRAM pin 2 |
| SRAM select | uio[3] | 40 | SRAM pin 1 |
| SRAM IO2 | uio[4] | 39 | SRAM pin 3 |
| SRAM IO3 | uio[5] | 38 | SRAM pin 7 |
| Core clock | u_clk | 26 | One selected clock source |
| Core reset | u_rst_n | 27 | Host-controlled active-low reset |
| Project enable | ctrl_ena | 8 | Host-controlled; default disabled |
| Selection pulse | ctrl_sel_inc | 7 | Host-controlled; default low |
| Selection reset | ctrl_sel_rst_n | 6 | Host-controlled; default low |

Connector numbers in this table are reference-only. Signal names and Talos pin functions are established by the submitted RTL and pinned shared-chip wrapper.

## SRAM

Use Microchip **23LC1024-I/SN**, 128 KiB, 8-pin SOIC, as the initial device choice. The datasheet specifies 2.5–5.5 V, SQI and up to 20 MHz for industrial temperature. The 23A1024 is a different, 1.7–2.2 V part and is not a drop-in 3.3 V substitute.

At a 27 MHz core, Talos's divider produces 6.75 MHz SRAM SCK. At a conservative 25 MHz core it produces 6.25 MHz. These are digital clock rates, not measured board timing margins; include ASIC pad/mux delays and board loads in the later timing check.

Supply SRAM VCC pin 8 from 3.3 V and VSS pin 4 from ground. Start with a 100 nF local bypass and nearby 1 µF bulk capacitor. Use weak pull-ups, provisionally 47 kΩ, on CS# and HOLD#/SIO3. SIO3 must remain bidirectional in quad mode: never tie it directly to VCC. Keep all six lines short, over a continuous ground plane, and add test points. Reserve source-series damping footprints on SRAM clock and CS; fit values only after considering edges and load.

Talos owns this memory bus. The host uploads and inspects SRAM through Talos's register interface; it must not also drive the six SRAM wires. Memory startup sends quad-exit/reset, selects sequential mode and enters SQI. Configuration is volatile and must be uploaded after SRAM power loss.

## Power

The integration build selects **3.3 V core**. Plan a matching 3.3 V I/O rail, but verify the module's actual pad-supply instructions before wiring it. Core, I/O and auxiliary/analog supplies are separate connections in the chip wrapper.

Reference connector supply contacts:

- Core: 11 and 46.
- I/O: 9, 24, 44 and 62.
- Grounds: 10, 18, 25, 45, 53 and 61; connector mounting pads also connect to ground in the reference PCB.
- Auxiliary/analog: 19 and 54. Keep these on separately configurable nets; do not assume they are 3.3 V, 5 V or safe to leave floating without the module instructions.

Initial power tree: a power-only USB-C 5 V input, protection and a 3.3 V regulator, feeding separately measurable core, I/O and SRAM branches. USB-C requires separate nominal 5.1 kΩ sink resistors on CC1 and CC2. Keep an alternative external 3.3 V input disconnected unless a source-selection jumper selects it; do not join an MCU board's regulator output to the carrier regulator output.

Reserve at least a provisional 300 mA regulator budget, subject to whole-module current, dropout, thermal and stability calculations before part selection. Existing Talos core power estimates do not cover the whole shared die or its pads. Place local bypass capacitors at module power entries and fit regulator capacitors according to the chosen datasheet. Use removable links/test points for current measurement rather than inserting an arbitrary high-resistance shunt into the core supply.

## Clock and reset

Provide an external 3.3 V CMOS clock input for slow bring-up and a footprint for a fixed 25 MHz, 3.3 V LVCMOS oscillator. Use a jumper or proper clock selector so only one source drives the module. A 25 MHz choice stays below the verified approximately 27 MHz target, but increases step time to 931.84 µs before host traffic. A later 27 MHz oscillator is an option after its tolerances and signal path are checked. Do not use a crystal directly on the digital clock input.

Keep core reset asserted and project enable low at startup. Provide weak default pulls and host GPIO control, with defined behavior while the host is disconnected or unpowered. Power SRAM and I/O before enabling Talos and releasing reset. Expose clock, reset, select-reset, select-increment and enable test points.

The site's project_id 31 is submission metadata, not proof that the final mux address is 31. Obtain the generated final project map. Firmware should disable output, reset the selector, send the documented number of selection pulses, then enable Talos and release core reset. The selector reset and the neuron core reset are different signals.

## Host connection

Start with a generic labelled 3.3 V host header, avoiding a fixed MCU footprint: SCK, MOSI, CS#, MISO, IRQ, busy, core reset, selection reset, selection increment, project enable, clock-input option, ground and voltage reference. Use ground contacts beside clock/data where practical. Host power input is an explicit jumper option, not an automatic connection.

ESP32, RP2040/RP2350 and Raspberry Pi hosts can use their 3.3 V interfaces once module I/O supply and logic thresholds are verified. A 5 V Uno/Mega needs proper fixed-direction translation for both command and return signals; keep that on an optional host adapter so it does not burden the quad SRAM bus. No auto-direction translator is selected.

Use SPI mode 0, MSB first, at 1 MHz initially. Host SCK must be no faster than core_clock/16 and each high/low phase must last at least eight core clocks. If bring-up uses a slow core clock, lower host SCK too. Read identity 64/8 and protocol 0x21, upload/read back the 1,152-byte image, clear state, step, read spikes and acknowledge. Leave power-off GPIO backfeeding protection/isolation to the schematic review; series resistors alone are not a power isolation guarantee.

## Sources

Pinned revisions and derivation inputs are recorded in `sources.json`.

- [wafer.space COB repository](https://github.com/wafer-space/chip-on-board-wire-bonded-pcbs/tree/8572b309f1fed3c847581968b0dd383083680082/run-2/1x1-cob)
- [Run-specific connector notice and proposed mating pair](https://github.com/wafer-space/chip-on-board-wire-bonded-pcbs/blob/8572b309f1fed3c847581968b0dd383083680082/run-1/README.md)
- [Pinned chip wrapper and physical bond pads](https://github.com/TinyTapeout/tt-multiplexer/blob/aab1e278ef8e10eaa78b30369438c86107d02a8b/ol2/tt_top/tt_gf_wrapper.v)
- [Pinned 3.3 V integration configuration](https://github.com/TinyTapeout/tt-multiplexer/blob/aab1e278ef8e10eaa78b30369438c86107d02a8b/ol2/tt_top/build.py#L365-L390)
- [Submitted Talos pinout](https://github.com/kazenoko-git/Talos/blob/b2a574f727a73ff13f1305e190583736f0cb5d7d/info.yaml)
- [Microchip 23LC1024 datasheet](https://ww1.microchip.com/downloads/en/DeviceDoc/20005142C.pdf)
- [USB-C sink CC guidance](https://developerhelp.microchip.com/xwiki/bin/view/applications/usb/typec-features/cc-vconn-signals/)

Next: confirm the connector/rails, choose the first host, then draw and review the schematic before PCB placement. No manufacturing files or purchase list are released by this brief.
