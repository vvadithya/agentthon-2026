# Agenthon 2026 — Track 3 (Simulation)

- **Team:** LastDigitsOfPi ([`vvadithya`](https://github.com/vvadithya) & [`aadit-n`](https://github.com/aadit-n))
- **Track:** Track 3 — Simulation (QFBench 2.0) — *this repository is for Track 3 only*
- **Placement:** **22 / 55**

This repo only contains my (`vvadithya`'s) solutions. Each version lives on its own branch (`vv2`, `vv7`–`vv14`), and `main` only holds this README. `vv1` and `vv3`–`vv6` were intermediate local Docker builds that were folded into `vv2` and `vv7` without separate branches.

---

## Version Metrics

| Version | Branch | What Changed | CodaBench Dev (EPS) | 71-Unit Host Mean (EPS) | 71-Unit Host Harmonic (EPS) | 71-Unit Self Mean (EPS) | 71-Unit Peak Self (EPS) | 71-Unit Wall Time | Other Benchmarks |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`vv2`** | [`vv2`](https://github.com/vvadithya/agentthon-2026/tree/vv2) | Core matching/queue rewrite, static Parquet metadata, stdio JSON I/O (includes `vv1`) | — | — | — | — | — | — | 12-unit warm mean **~2,000,000**, peak **6,514,882** (`t3-gb-mega-throughput`) |
| **`vv7`** | [`vv7`](https://github.com/vvadithya/agentthon-2026/tree/vv7) | `simdjson` AVX2 loader, `RadixQueue` cleanup, 4096-entry cache, rvalue moves, ring buffer, fused Parquet writes, LTO (includes `vv3`–`vv6`) | **173,390.35** | 161,446.0 | 37,363.2 | 1,465,353.3 | 3,425,545.5 | 43.61s | 12-unit warm mean **2,408,170**, peak **4,818,113** (`t3-mr-deep-book-state-size`) |
| **`vv8`** | [`vv8`](https://github.com/vvadithya/agentthon-2026/tree/vv8) | Concurrent Parquet column bitpacking + `T3SIM_STREAM_LEDGER=1` | **~176,000** *(~176,007)* | 145,655.6 | 33,276.6 | 1,408,837.3 | 3,235,209.6 | 49.41s | 12-unit comparison: **1,596,717** mean, peak **3,470,800** |
| **`vv9`** | [`vv9`](https://github.com/vvadithya/agentthon-2026/tree/vv9) | AVX2 delta packing, radix postpone optimization, aggressive inlining | **~174,000** | 156,986.3 | 34,698.0 | 1,596,033.1 | 3,643,444.3 | 45.97s | 14-unit 4-way: **1,633,199.3** Self / **252,648.0** Host |
| **`vv10`** | [`vv10`](https://github.com/vvadithya/agentthon-2026/tree/vv10) | Direct entrypoint, static runtime linking, radix monotonicity fix, 65k threshold | **~170,000** | 190,014.3 | 39,559.5 | 1,514,288.8 | 4,444,553.5 | 38.07s | Static binary bloat & thread oversubscription hurt CodaBench runtime |
| **`vv11`** | [`vv11`](https://github.com/vvadithya/agentthon-2026/tree/vv11) | Reverted static linking bloat (621 KB), capped Parquet threads to 4 cores | — | 152,811.8 | 34,806.1 | 1,373,505.9 | 3,364,777.3 | 47.29s | 14-unit vs `vv12`: **1,703,397.5** Self / **270,303.4** Host |
| **`vv12`** | [`vv12`](https://github.com/vvadithya/agentthon-2026/tree/vv12) | Merged [`aadit-n`](https://github.com/aadit-n)'s runtime/layout work (48-byte trace rows, lean runtime, `flat_price_book`) with `vv11` | **~199,300** | 140,298.2 | 32,354.0 | 1,143,925.3 | 3,359,406.0 | 50.90s | 14-unit vs `vv11`: **1,563,347.2** Self / **285,681.5** Host |
| **`vv13`** | [`vv13`](https://github.com/vvadithya/agentthon-2026/tree/vv13) | Xeon 8570 tuning, direct trace sort, `FlatOpenOrders`, zero-alloc CLI, fast varint, 256K stdio, scalar MT19937 | **198,983.59** | 136,918.0 | 32,032.5 | 1,098,312.6 | 3,112,767.4 | 50.77s | 14-unit vs `vv12`: **1,299,865.9** Self / **221,287.0** Host (slight CodaBench dip from static pool exit join & 32k parallel threshold) |
| **`vv14`** | [`vv14`](https://github.com/vvadithya/agentthon-2026/tree/vv14) | **Final submitted build:** `_exit(0)` teardown, parallel Trace+Ledger Parquet encoding, `n >= 2048` threshold, 4-worker CFS batching, `-mtune=sapphirerapids` | **Final Dev submission** | **140,670.1** | 31,404.4 | **1,158,824.2** | 3,230,098.8 | 51.14s | Best 71-unit Host Mean among `vv12`–`vv20`; 14-unit 5-way: **1,295,173** Self / **229,552** Host |

---

## Uncommitted Builds

- **`vv1` and `vv3`–`vv6`:** Intermediate local Docker builds that were rolled into `vv2` (`vv1`) and `vv7` (`vv3`–`vv6`) instead of separate branches. On the 12-unit local suite, `vv3` hit **2,151,990 EPS** mean.
- **`vv15`–`vv21`:** Post-`vv14` experiments (oracle caching, momentum ring buffers, 1 MB stdio buffers, adaptive pre-reservation, 2/4-thread Parquet pipelining) tested locally with `--cpus 4`. All trailed `vv14` on the 71-unit suite and were reverted:

| Build | 71-Unit Host Mean (EPS) | 71-Unit Host Harmonic (EPS) | 71-Unit Self Mean (EPS) | 71-Unit Peak Self (EPS) | 71-Unit Wall Time | 14-Unit 5-Way Host / Self (EPS) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `vv15` | 132,286.1 | 30,996.5 | 1,118,070.5 | 3,279,176.4 | 53.52s | — |
| `vv16` | 135,954.6 | 30,970.2 | 1,139,062.0 | 3,414,684.6 | 52.97s | — |
| `vv17` | 137,238.9 | 30,141.2 | 1,122,863.2 | 3,347,959.5 | 52.22s | — |
| `vv18` | 130,151.9 | 30,411.9 | 1,048,580.6 | 3,009,854.7 | 53.95s | — |
| `vv19` | 125,863.6 | 26,848.1 | 1,056,057.1 | 3,035,405.9 | 54.32s | — |
| `vv20` | 129,292.0 | 28,777.9 | 1,060,034.4 | 2,740,749.9 | 54.71s | 228,613 / 1,302,345 |
| `vv21` | — | — | — | — | — | 227,764 / 1,192,026 |

---

## Notes

- **Host vs. Self EPS:** CodaBench scores by arithmetic mean of `events / wall_clock` across all 71 units (65 single + 6 batch), which includes container startup/teardown (`runc`). Short scenarios spend most of their wall time in container overhead, so Host EPS (~130k–200k) is much lower than internal simulator EPS (~1.1M–2.4M).
- **Local `--cpus 4` Pinning:** The Oct 12 71-unit local runs (`vv7`–`vv11`) did not pin `--cpus 4`, whereas the Oct 13 runs (`vv12`–`vv20`) pinned `--cpus 4` to match the competition environment.
- **Verification:** Submitted versions (`vv7`–`vv10`, `vv12`–`vv14`) produced bit-exact SHA-256 outputs and passed all 71 QFBench 2.0 gates (`g0`–`g3`).
