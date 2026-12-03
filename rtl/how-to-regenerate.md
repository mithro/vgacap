---
type: how-to
owner: vgacap maintainers
reader: someone with a vgacap checkout who has changed the raw framer's or the sampler's Migen source
review: 2027-05-27
---

# How to regenerate the RTL's Verilog and run its tests

**You changed [`vgacap_raw_framer.py`](vgacap_raw_framer.py) or [`vgacap_uo_sampler.py`](vgacap_uo_sampler.py), and want the committed Verilog to match it and the tests to pass.**

The Verilog is never edited by hand: a test fails when it differs from what the source generates. What the tests cover is listed in [`test_rtl_raw_framer.py`](../python/tests/test_rtl_raw_framer.py) and [`test_rtl_uo_sampler.py`](../python/tests/test_rtl_uo_sampler.py).

## What you need

- A vgacap checkout, and a shell in its top directory.
- [uv](https://docs.astral.sh/uv/), which installs Migen 0.9.2 from the project's `dev` dependency group.
- [Icarus Verilog](https://github.com/steveicarus/iverilog) (`iverilog` and `vvp`), for the tests on the generated Verilog; without it they are skipped.

## Steps

1. In the checkout, run `uv run python rtl/vgacap_raw_framer.py > rtl/vgacap_raw_framer.v` to regenerate the framer's Verilog.
2. In the checkout, run `uv run python rtl/vgacap_uo_sampler.py > rtl/vgacap_uo_sampler.v` to regenerate the sampler's Verilog.
3. In the checkout, run `uv run pytest -q python/tests/test_rtl_raw_framer.py` to simulate the framer's source in Migen and its Verilog in Icarus.
4. In the checkout, run `uv run pytest -q python/tests/test_rtl_uo_sampler.py` to simulate the sampler's source in Migen and its Verilog in Icarus.
5. Commit each changed `.py` and its `.v` together.

## Check

Steps 3 and 4 end with every test passed and none skipped:

```text
17 passed
11 passed
```

The framer's Icarus tests run [`tb_vgacap_raw_framer.v`](tb_vgacap_raw_framer.v), which stops with `$fatal` if a byte offered and not taken changes. The sampler's run [`tb_vgacap_uo_sampler.v`](tb_vgacap_uo_sampler.v), and its outputs must equal Migen's. CI runs them in its `gstreamer` job, which installs Icarus.

## If it fails

| Step | What you see | Likely cause | Fix |
|---|---|---|---|
| 3 | `test_the_committed_verilog_is_what_the_source_generates` fails | The framer's Verilog is stale or was edited by hand | Repeat step 1 |
| 4 | `test_the_committed_verilog_is_what_the_source_generates` fails | The sampler's Verilog is stale or was edited by hand | Repeat step 2 |
| 3 | `4 skipped` | Icarus Verilog is not installed | Install `iverilog` and repeat step 3 |
| 4 | `1 skipped` | Icarus Verilog is not installed | Install `iverilog` and repeat step 4 |
| 4 | `test_the_generated_verilog_matches_the_migen_source_in_icarus` fails | The Verilog behaves differently from the source | Repeat step 2 |
| 3 | `hold violation` in a failing Icarus test | A change lets an offered byte change before it is taken | Fix the source so `out_data` holds until `out_ready` |

## Next

- [The raw framer](explanation-raw-framer.md)
- [The raw framer's ports, parameters and output](reference-raw-framer.md)
- [The uo_out sampler's ports and parameters](reference-uo-sampler.md)
