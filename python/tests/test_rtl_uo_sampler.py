# SPDX-License-Identifier: Apache-2.0
"""rtl/vgacap_uo_sampler.py: registers `uo` on `strobe`, and feeds the raw framer.

Simulated in Migen on the source. The committed generated `.v` must be what
the source generates today. One test chains the sampler into
`VgacapRawFramer` and `rtl/framer_to_stream.py`, and reads the result back
with vgacap's own reader.
"""

from __future__ import annotations

import pathlib
import random
import struct
import sys

import pytest

migen = pytest.importorskip("migen")
from migen.sim import passive, run_simulation  # noqa: E402

RTL = pathlib.Path(__file__).resolve().parents[2] / "rtl"
sys.path.insert(0, str(RTL))
from framer_to_stream import header_bytes  # noqa: E402
from vgacap_raw_framer import VgacapRawFramer  # noqa: E402
from vgacap_uo_sampler import VgacapUoSampler, verilog  # noqa: E402

from vgacap.stream import read_chunks  # noqa: E402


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


def test_sampler_to_framer_to_stream_reads_back_with_the_vgacap_reader():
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

    stream = header_bytes(0, "test") + bytes(out)
    got = []
    for tag, payload in read_chunks(stream[len(header_bytes(0, "test")):]):
        assert tag == "RAW "
        count = struct.unpack_from("<I", payload, 0)[0]
        for i in range(4, len(payload), 4):
            w = struct.unpack_from("<I", payload, i)[0]
            got += [(w >> 24) & 255, (w >> 16) & 255, (w >> 8) & 255, w & 255]
        assert count == chunk
    assert got == samples
