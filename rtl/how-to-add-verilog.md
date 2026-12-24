---
type: how-to
owner: vgacap maintainers
reader: someone with a Verilog FPGA design who wants it to write a vgacap stream
review: 2027-05-27
---

# How to add the framer's and sampler's Verilog to an FPGA design

**You want your Verilog FPGA design to frame its `uo_out` samples as vgacap chunks, and the host to save them as a stream.**

The Verilog is generated from the Migen source, so it needs no Python to build. A design in Migen or LiteX uses [How to add the framer and sampler to a Migen or LiteX design](how-to-add-migen.md) instead. What the ports do is on [The raw framer's ports, parameters and output](reference-raw-framer.md) and [The uo_out sampler's ports and parameters](reference-uo-sampler.md).

## What you need

- An FPGA design in Verilog, with a link that carries bytes to the host.
- A vgacap checkout, for [`vgacap_raw_framer.v`](vgacap_raw_framer.v), [`vgacap_uo_sampler.v`](vgacap_uo_sampler.v) and [`framer_to_stream.py`](framer_to_stream.py).
- Python 3 on the host.

## Steps

1. In your design's source list, add `rtl/vgacap_raw_framer.v` and `rtl/vgacap_uo_sampler.v` from the vgacap checkout, unchanged.
2. In your design, instantiate `vgacap_uo_sampler` and `vgacap_raw_framer` as shown below, with their clocks and active-high resets on your design's clock and reset.
3. In your design, drive the sampler's `uo` from `uo_out`, and hold its `strobe` high on each clock that is to be sampled.
4. In your design, send `out_data` to the host on each clock with both `out_valid` and `out_ready` high.
5. In your design, stop `strobe` after a whole number of chunks: a multiple of 256 samples.
6. On the host, save every byte the link delivers, in order, as `framer.bin`.
7. On the host, run `python3 rtl/framer_to_stream.py framer.bin out.vgacap --clock-hz HZ`, with the sample rate as `HZ`, to write the stream.

The instances for step 2, with `link_ready` standing for your link's ready signal. `dropped` needs a 32-bit wire, and the sampler's `data` an 8-bit one: `wire [31:0] dropped; wire [7:0] sampled; wire sampled_valid;`.

```verilog
vgacap_uo_sampler sampler (
    .sys_clk(clk), .sys_rst(!rst_n),
    .uo(uo_out), .strobe(strobe),
    .data(sampled), .valid(sampled_valid), .count()
);

vgacap_raw_framer framer (
    .sys_clk(clk), .sys_rst(!rst_n),
    .sample(sampled), .sample_valid(sampled_valid),
    .out_data(link_data), .out_valid(link_valid), .out_ready(link_ready),
    .dropped(dropped)
);
```

## Check

Step 7 prints the chunks it read, with no samples dropped:

```text
wrote out.vgacap: 4 RAW chunks, 1024 samples, 0 dropped
```

`out.vgacap` is then a vgacap stream that every vgacap reader takes, such as [the vgacap command-line tools](../src/tools/README.md).

## If it fails

| Step | What you see | Likely cause | Fix |
|---|---|---|---|
| 7 | `truncated chunk 'RAW '` | Sampling stopped in the middle of a chunk | Stop after a multiple of 256 samples, as in step 5 |
| 7 | More than `0 dropped` | The link took bytes more slowly than samples arrived | Sample less often or use a faster link |
| 7 | `non-printable chunk tag` | The host lost or added bytes | Check the link and repeat steps 6 and 7 |

## Next

- [The raw framer](explanation-raw-framer.md)
- [The raw framer's ports, parameters and output](reference-raw-framer.md)
- [How to regenerate the RTL's Verilog and run its tests](how-to-regenerate.md)
