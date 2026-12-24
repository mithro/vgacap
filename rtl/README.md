---
type: landing
owner: vgacap maintainers
reader: someone who wants an FPGA design to write a vgacap stream itself
review: 2027-05-27
---

# vgacap/rtl: capture in an FPGA

- [The raw framer](explanation-raw-framer.md): how samples become vgacap chunks inside the FPGA, and what happens when the sink falls behind.
- [How to add the framer's and sampler's Verilog to an FPGA design](how-to-add-verilog.md): the generated Verilog in a Verilog design.
- [How to add the framer and sampler to a Migen or LiteX design](how-to-add-migen.md): the Migen modules in a Migen or LiteX design.
- Also under Reference: [The raw framer's ports, parameters and output](reference-raw-framer.md).
- Also under Reference: [The uo_out sampler's ports and parameters](reference-uo-sampler.md).
- Also under Developing vgacap: [How to regenerate the RTL's Verilog and run its tests](how-to-regenerate.md).
