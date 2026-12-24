---
type: reference
owner: vgacap maintainers
reader: someone wiring the uo_out sampler into an FPGA design
review: 2027-06-03
---

# The uo_out sampler's ports and parameters

**The ports and the parameter of `vgacap_uo_sampler`, and when each output changes.**

The values come from the Migen source [`vgacap_uo_sampler.py`](vgacap_uo_sampler.py), and the generated [`vgacap_uo_sampler.v`](vgacap_uo_sampler.v) has the same ports. Its `data` and `valid` feed [the raw framer](reference-raw-framer.md).

## Ports

Port is the name in the Verilog and in Migen, and Direction is seen from the sampler. Width is in bits, and the committed Verilog has the default width.

| Port | Direction | Width | Meaning |
|---|---|---|---|
| `sys_clk` | in | 1 | the clock every register runs on |
| `sys_rst` | in | 1 | synchronous reset: active high |
| `uo` | in | `width` | the signal to sample: a Tiny Tapeout `uo_out` |
| `strobe` | in | 1 | high on each clock that `uo` is to be taken |
| `data` | out | `width` | the last sample taken |
| `valid` | out | 1 | high for one clock after each `strobe` |
| `count` | out | 32 | the samples taken since reset |

In Migen the clock and reset are the `sys` clock domain's. In the Verilog, `data`, `valid` and `count` hold no value until `sys_rst` has been high for a clock.

## Parameters

Parameter is the argument of `VgacapUoSampler()`, and Default its value in the committed Verilog. Limit is what the constructor refuses outside.

| Parameter | Default | Limit | Meaning |
|---|---|---|---|
| `width` | 8 | at least 1 | bits in `uo` and `data`; the raw framer takes 8 |

## Timing

Each row is a clock edge, and the columns after Edge are the outputs after it. A `strobe` on consecutive edges keeps `valid` high, one sample an edge.

| Edge | `data` after it | `valid` after it | `count` after it |
|---|---|---|---|
| `strobe` high | `uo` at the edge | high | one more, wrapping at 2^32 |
| `strobe` low | unchanged | low | unchanged |
| `sys_rst` high | 0 | low | 0 |

## Connection to the raw framer

Sampler port is the output of `VgacapUoSampler`, and Framer port the input of `VgacapRawFramer` that it drives.

| Sampler port | Framer port |
|---|---|
| `data` | `sample` |
| `valid` | `sample_valid` |
