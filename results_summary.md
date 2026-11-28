# Results summary

| Condition | Phase | Files | n | Mean (s) | SD (s) | Min | Max | MB/s |
|---|---|---|---|---|---|---|---|---|
| A_single | transfer | 1 | 10 | 126.49 | 1.17 | 125.97 | 129.81 | 15.81 |
| S_200 | transfer | 200 | 10 | 132.38 | 0.34 | 131.61 | 132.79 | 15.11 |
| B_small | transfer | 2000 | 10 | 175.12 | 1.39 | 173.01 | 177.13 | 11.42 |
| S_20000 | transfer | 20000 | 10 | 533.91 | 17.04 | 511.94 | 567.21 | 3.75 |
| E_empty | transfer | 2000 | 10 | 5.55 | 0.35 | 4.80 | 6.02 | 0.00 |
| C_archive | transfer | 2000 | 10 | 125.92 | 0.21 | 125.61 | 126.22 | 15.88 |
| C_archive | create | 2000 | 10 | 11.86 | 1.94 | 9.12 | 15.00 | 168.64 |
| C_archive | extract | 2000 | 10 | 303.24 | 0.99 | 300.70 | 304.52 | 6.60 |
| C_archive | total | 2000 | 10 | 441.01 | 2.44 | 438.12 | 445.46 | 4.54 |

- Throughput drop, 2000 small files vs 1 large file: **27.8 %**
- Extra time per file (B - A) / 2000: **24.32 ms per file**
- 2000 empty files (metadata only): **5.55 s** = 2.77 ms per file
- Archive route total (create + transfer + extract): **441.01 s** vs direct small-file copy **175.12 s**