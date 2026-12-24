# SPDX-License-Identifier: Apache-2.0
"""rtl/vgacap_uo_sampler.py: registers `uo` on `strobe`, and feeds the raw framer.

Simulated in Migen on the source. The committed generated `.v` must be what
the source generates today. One test chains the sampler into
`VgacapRawFramer` and `rtl/framer_to_stream.py`, and reads the result back
with vgacap's own stream reader. Another runs the committed `.v` in Icarus.
"""

from __future__ import annotations

import pathlib
import random
import shutil
import subprocess
import sys

import pytest

migen = pytest.importorskip("migen")
from migen.sim import passive, run_simulation  # noqa: E402

RTL = pathlib.Path(__file__).resolve().parents[2] / "rtl"
sys.path.insert(0, str(RTL))
import framer_to_stream  # noqa: E402
from vgacap_raw_framer import VgacapRawFramer  # noqa: E402
from vgacap_uo_sampler import VgacapUoSampler, verilog  # noqa: E402

from vgacap.stream import read_stream  # noqa: E402


def run_sampler(uo_values, strobes, width=8, tail=2):
    """Drive one (uo, strobe) pair a clock; return the (data, valid, count) seen each clock."""
    dut = VgacapUoSampler(width)
    seen = []

    def bench():
        for uo, strobe in zip(uo_values, strobes):
            yield dut.uo.eq(uo)
            yield dut.strobe.eq(strobe)
            yield
            seen.append(((yield dut.data), (yield dut.valid), (yield dut.count)))
        yield dut.strobe.eq(0)
        for _ in range(tail):
            yield
            seen.append(((yield dut.data), (yield dut.valid), (yield dut.count)))

    run_simulation(dut, bench())
    return seen


def test_data_and_valid_appear_the_cycle_after_a_strobe():
    # seen[i] is read after the edge that follows inputs i: the register
    # updated by inputs i-1 shows there.
    seen = run_sampler([0xA5, 0x3C, 0x77, 0x11], [1, 0, 1, 0])

    assert seen[1][:2] == (0xA5, 1)
    assert seen[2][1] == 0
    assert seen[3][:2] == (0x77, 1)


def test_data_holds_its_last_sample_while_valid_is_low():
    seen = run_sampler([0x42, 0x99, 0x99], [1, 0, 0], tail=3)

    assert [d for d, _, _ in seen[1:]] == [0x42] * (len(seen) - 1)
    assert [v for _, v, _ in seen[1:]] == [1] + [0] * (len(seen) - 2)


def test_valid_is_one_cycle_per_strobe_even_for_back_to_back_strobes():
    values = [5, 6, 7, 8]
    seen = run_sampler(values, [1, 1, 1, 1], tail=2)

    assert [(d, v) for d, v, _ in seen[1:5]] == [(5, 1), (6, 1), (7, 1), (8, 1)]
    assert seen[5][1] == 0


def test_count_counts_samples_taken():
    seen = run_sampler([1, 2, 3, 4, 5], [1, 0, 1, 1, 0], tail=2)

    assert seen[-1][2] == 3
    assert [c for _, _, c in seen] == [0, 1, 1, 2, 3, 3, 3]


def test_count_wraps_at_2_to_the_32():
    dut = VgacapUoSampler()
    seen = []

    def bench():
        yield dut.count.eq(2**32 - 2)
        yield
        yield dut.strobe.eq(1)
        for _ in range(4):
            yield
            seen.append((yield dut.count))

    run_simulation(dut, bench())

    assert seen == [2**32 - 2, 2**32 - 1, 0, 1]


def test_width_sets_the_port_widths():
    dut = VgacapUoSampler(width=3)

    assert (len(dut.uo), len(dut.data), len(dut.count)) == (3, 3, 32)
    seen = run_sampler([0b101], [1], width=3)
    assert seen[1][:2] == (0b101, 1)


def test_the_default_width_is_8():
    assert len(VgacapUoSampler().uo) == 8


def test_a_width_below_one_is_refused():
    with pytest.raises(ValueError, match="width must be at least 1"):
        VgacapUoSampler(0)


def test_the_committed_verilog_is_what_the_source_generates():
    assert (RTL / "vgacap_uo_sampler.v").read_text() == verilog()


@pytest.mark.skipif(shutil.which("iverilog") is None, reason="needs Icarus Verilog")
def test_the_generated_verilog_matches_the_migen_source_in_icarus(tmp_path):
    rng = random.Random(3)
    uo = [rng.randrange(256) for _ in range(64)]
    strobes = [rng.randrange(2) for _ in range(64)]
    (tmp_path / "in.hex").write_text("\n".join("%03x" % (s << 8 | u) for u, s in zip(uo, strobes)) + "\n")
    vvp = tmp_path / "tb.vvp"
    subprocess.run(["iverilog", "-g2012", "-o", str(vvp), str(RTL / "tb_vgacap_uo_sampler.v"),
                    str(RTL / "vgacap_uo_sampler.v")], check=True, capture_output=True, text=True)
    subprocess.run(["vvp", "-n", str(vvp), "+in=%s" % (tmp_path / "in.hex"), "+count=64",
                    "+out=%s" % (tmp_path / "out.txt"), "+tail=2"],
                   check=True, capture_output=True, text=True, cwd=tmp_path)

    got = [(int(d, 16), int(v), int(c)) for d, v, c in
           (line.split() for line in (tmp_path / "out.txt").read_text().splitlines())]

    assert got == run_sampler(uo, strobes)
    assert got[-1][2] == sum(strobes)


def test_sampler_to_framer_to_stream_reads_back_with_the_vgacap_reader(tmp_path, capsys):
    chunk = 16
    n_chunks = 4
    rng = random.Random(5)
    samples = [rng.randrange(256) for _ in range(chunk * n_chunks)]

    class Chain(migen.Module):
        def __init__(self):
            self.submodules.sampler = VgacapUoSampler()
            self.submodules.framer = VgacapRawFramer(chunk, 8)
            self.comb += [
                self.framer.sample.eq(self.sampler.data),
                self.framer.sample_valid.eq(self.sampler.valid),
                self.framer.out_ready.eq(1),
            ]

    dut = Chain()
    out = bytearray()

    def drive():
        for s in samples:
            yield dut.sampler.uo.eq(s)
            yield dut.sampler.strobe.eq(1)
            yield
            yield dut.sampler.uo.eq(s ^ 0xFF)  # a different uo in the gap clock
            yield dut.sampler.strobe.eq(0)
            yield  # a sample every other clock: the framer needs the headroom
        for _ in range(200):
            yield

    @passive
    def sink():
        while True:
            if (yield dut.framer.out_valid):
                out.append((yield dut.framer.out_data))
            yield

    run_simulation(dut, [drive(), sink()])

    (tmp_path / "framer.bin").write_bytes(bytes(out))
    rc = framer_to_stream.main([str(tmp_path / "framer.bin"), str(tmp_path / "out.vgacap"),
                                "--clock-hz", "25175000"])

    assert rc == 0
    assert capsys.readouterr().out.endswith(": 4 RAW chunks, 64 samples, 0 dropped\n")
    header, items = read_stream((tmp_path / "out.vgacap").read_bytes())
    assert header.clock_hz == 25175000
    assert [v for kind, v, *_ in items if kind == "run"] == samples
