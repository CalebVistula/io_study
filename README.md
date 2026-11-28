# Storage I/O Overhead: Single Large File vs. Many Small Files

**Author:** Caleb Mugisha Nkwaya (Student ID 77853, Group 5)
**Course:** Architecture of Computers – Student Research Challenge, Vistula University, 2026/27

## Research question
How does per-file overhead (file-system metadata and allocation) affect transfer performance when moving a single 2 GB file versus 2,000 small files of the same total size to a USB flash drive?

## What this repository contains
| File | Description |
|---|---|
| `io_overhead_study.py` | Experiment script: generates datasets, runs timed transfers, analyses results |
| `results_raw.csv` | Raw measurements: every trial (90 rows, 10 rounds) |
| `results_summary.csv` / `results_summary.md` | Mean, standard deviation, min, max, throughput per condition |
| `system_info.json` | Hardware/OS/file-system details recorded automatically at the start of the run |
| `fig_transfer_time.png` | Figure: mean transfer time per dataset (error bars = SD) |
| `evidence/` | Screenshots of the setup (Python check, USB properties, removal policy, CrystalDiskMark baseline, run, analysis) |

The generated datasets (~8 GB) are **not** included; they are recreated exactly by the `generate` command.

## Test environment
- Laptop: Dell, Intel Core (Family 6 Model 142), Windows 11 (10.0.26300), Python 3.15.2
- Source: internal NVMe SSD (KBG40ZNS256G), NTFS
- Target: USB flash drive "MXT-USB Storage Device", 32 GB, **FAT32**, Windows removal policy **Quick removal** (write caching disabled)
- Baseline (CrystalDiskMark 9.0.3, 3 × 1 GiB): SEQ1M Q1T1 write 16.73 MB/s; RND4K Q1T1 write 3.19 MB/s

## Datasets (all exactly 2,000,000,000 bytes except E)
| ID | Contents |
|---|---|
| A_single | 1 × 2000 MB |
| S_200 | 200 × 10 MB |
| B_small | 2000 × 1 MB |
| S_20000 | 20000 × 100 KB |
| E_empty | 2000 × 0 bytes (metadata-only control) |
| C_archive | B_small bundled into one uncompressed `.tar` (create + transfer + extract measured separately) |

Files contain random bytes (no compression/deduplication effects). 1 MB = 1,000,000 bytes.

## Procedure
- 10 rounds; the order of conditions is randomised each round (seed 77853).
- Before every trial the target folder is deleted and the volume flushed.
- Each timing includes a volume-level `FlushFileBuffers` call, so data is physically written before the clock stops (verified: all 90 rows record `FlushFileBuffers`).

## How to reproduce (Windows, Command Prompt **as Administrator**)
```
python io_overhead_study.py generate --work C:\io_study
python io_overhead_study.py run      --work C:\io_study --target D:\io_target --runs 10
python io_overhead_study.py analyze  --work C:\io_study
```
Replace `D:` with your USB drive letter. Requires Python 3.12+ and `pip install matplotlib` (for the figure). A full 10-round run took about 4 hours on the hardware above.

## Main results (mean of 10 runs)
| Condition | Mean time (s) | SD (s) | MB/s |
|---|---|---|---|
| A_single (1 file) | 126.49 | 1.17 | 15.81 |
| S_200 (200 files) | 132.38 | 0.34 | 15.11 |
| B_small (2000 files) | 175.12 | 1.39 | 11.42 |
| S_20000 (20000 files) | 533.91 | 17.04 | 3.75 |
| E_empty (2000 × 0 B) | 5.55 | 0.35 | – |
| C_archive total | 441.01 | 2.44 | 4.54 |

- Throughput drop, 2000 small files vs 1 large file: **27.8 %** (≈ 24.3 ms extra per file).
- Creating 2000 empty files costs 2.77 ms per file, about 11 % of the extra per-file time.
- Archive route: create 11.86 s + transfer 125.92 s + extract 303.24 s = 441.01 s, slower than copying the small files directly (175.12 s).

## AI assistance
The experiment script and this README were drafted with the help of Claude (Anthropic). All measurements were collected by the author on his own hardware; the code was run and checked by the author.
