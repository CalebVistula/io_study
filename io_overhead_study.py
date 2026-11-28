#!/usr/bin/env python3
"""
Storage I/O Overhead Study - single large file vs many small files
Author: Caleb Mugisha Nkwaya (77853, Group 5) - Architecture of Computers, Vistula 2026/27

Usage (run in a terminal opened "As Administrator" on Windows):
  1) python io_overhead_study.py generate --work C:\\io_study
  2) python io_overhead_study.py run      --work C:\\io_study --target E:\\io_target --runs 10
  3) python io_overhead_study.py analyze  --work C:\\io_study

All sizes use decimal units: 1 MB = 1,000,000 bytes. Every dataset has the SAME total size.
"""
import argparse, csv, json, os, platform, random, shutil, sys, tarfile, time
from datetime import datetime
from pathlib import Path

# name: (number of files, description)
CONDITIONS = {
    "A_single":   (1,     "1 x 2000 MB"),
    "B_small":    (2000,  "2000 x 1 MB"),
    "S_200":      (200,   "200 x 10 MB  (scaling check)"),
    "S_20000":    (20000, "20000 x 100 KB (scaling check)"),
    "E_empty":    (2000,  "2000 x 0 bytes (pure metadata)"),
}
CHUNK = 8 * 1024 * 1024


# ---------------------------------------------------------------- helpers
def flush_volume(path: Path) -> str:
    """Force cached writes for the volume of `path` onto the physical device."""
    if hasattr(os, "sync"):                      # Linux / macOS
        os.sync()
        return "os.sync"
    if sys.platform == "win32":                  # Windows: FlushFileBuffers on the volume (needs admin)
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        drive = os.path.splitdrive(str(path.resolve()))[0]       # "E:"
        h = k32.CreateFileW("\\\\.\\" + drive, 0x80000000 | 0x40000000, 0x1 | 0x2, None, 3, 0, None)
        if h in (None, wintypes.HANDLE(-1).value):
            return "none(run-as-admin!)"
        ok = k32.FlushFileBuffers(h)
        k32.CloseHandle(h)
        return "FlushFileBuffers" if ok else "none(flush-failed)"
    return "none"


def sizes_for(name: str, total: int):
    n = CONDITIONS[name][0]
    if name == "E_empty":
        return [0] * n
    base = total // n
    sizes = [base] * n
    sizes[-1] += total - base * n            # keep total exactly equal
    return sizes


def write_random_file(p: Path, size: int):
    with open(p, "wb") as f:
        left = size
        while left > 0:
            k = min(CHUNK, left)
            f.write(os.urandom(k))           # random bytes -> no compression / dedup tricks
            left -= k


def copy_dir_flat(src: Path, dst: Path):
    dst.mkdir(parents=True, exist_ok=True)
    for p in sorted(src.iterdir()):
        shutil.copyfile(p, dst / p.name)


def clear(path: Path):
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def volume_info(path: Path) -> dict:
    info = {}
    try:
        du = shutil.disk_usage(path)
        info["total_GB"] = round(du.total / 1e9, 2)
        info["free_GB"] = round(du.free / 1e9, 2)
    except OSError:
        pass
    if sys.platform == "win32":
        try:
            import ctypes
            fs = ctypes.create_unicode_buffer(64)
            root = os.path.splitdrive(str(path.resolve()))[0] + "\\"
            ctypes.windll.kernel32.GetVolumeInformationW(root, None, 0, None, None, None, fs, 64)
            info["filesystem"] = fs.value
        except Exception:
            pass
    return info


# ---------------------------------------------------------------- commands
def cmd_generate(a):
    work = Path(a.work); total = int(a.total_mb * 1_000_000)
    for name in CONDITIONS:
        d = work / "datasets" / name
        clear(d); d.mkdir(parents=True)
        sizes = sizes_for(name, total)
        t = time.perf_counter()
        for i, s in enumerate(sizes):
            write_random_file(d / f"file_{i:05d}.bin", s)
        print(f"[generate] {name:9s} {len(sizes):>6} files, {sum(sizes):>13,} bytes  ({time.perf_counter()-t:.1f}s)")
    print("Datasets ready in", work / "datasets")


def cmd_run(a):
    work = Path(a.work); target = Path(a.target)
    ds = work / "datasets"
    if not ds.exists():
        sys.exit("Run 'generate' first.")
    target.mkdir(parents=True, exist_ok=True)
    conds = list(CONDITIONS) if not a.quick else ["A_single", "B_small"]
    conds = conds + ["C_archive"]
    rng = random.Random(a.seed)

    meta = {
        "started": datetime.now().isoformat(timespec="seconds"),
        "platform": platform.platform(), "processor": platform.processor(),
        "python": platform.python_version(), "runs": a.runs, "seed": a.seed,
        "source_volume": volume_info(work), "target_volume": volume_info(target),
        "target_path": str(target.resolve()), "conditions": conds,
    }
    (work / "system_info.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))

    out = work / "results_raw.csv"
    new = not out.exists()
    f = open(out, "a", newline="")
    w = csv.writer(f)
    if new:
        w.writerow(["timestamp", "round", "condition", "files", "total_bytes", "phase",
                    "seconds", "MB_per_s", "flush"])

    def log(rnd, cond, files, nbytes, phase, sec, flush):
        mbps = (nbytes / 1e6) / sec if nbytes and sec > 0 else ""
        w.writerow([datetime.now().isoformat(timespec="seconds"), rnd, cond, files, nbytes, phase,
                    f"{sec:.4f}", f"{mbps:.2f}" if mbps != "" else "", flush])
        f.flush()
        print(f"  r{rnd:02d} {cond:9s} {phase:9s} {sec:9.3f}s  " + (f"{mbps:8.2f} MB/s" if mbps != "" else ""))

    for rnd in range(1, a.runs + 1):
        order = conds[:]; rng.shuffle(order)       # randomised order each round
        print(f"\n=== Round {rnd}/{a.runs}  order: {order}")
        for cond in order:
            dest = target / "copy"
            clear(dest); flush_volume(target)      # clean, settled target before each trial
            if a.pause:
                input(f"  -> Eject and re-plug the USB now, then press Enter for {cond}...")
            src = ds / ("B_small" if cond == "C_archive" else cond)
            files = sorted(src.iterdir())
            nbytes = sum(p.stat().st_size for p in files)

            if cond != "C_archive":
                t = time.perf_counter()
                copy_dir_flat(src, dest)
                fl = flush_volume(target)
                log(rnd, cond, len(files), nbytes, "transfer", time.perf_counter() - t, fl)
            else:
                tar_local = work / "bundle.tar"; clear(tar_local)
                t0 = time.perf_counter()
                with tarfile.open(tar_local, "w") as tf:          # uncompressed
                    for p in files:
                        tf.add(p, arcname=p.name)
                flush_volume(work)
                t1 = time.perf_counter()
                dest.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(tar_local, dest / "bundle.tar")
                fl = flush_volume(target)
                t2 = time.perf_counter()
                with tarfile.open(dest / "bundle.tar", "r") as tf:
                    kw = {"filter": "data"} if sys.version_info >= (3, 12) else {}
                    tf.extractall(dest / "extracted", **kw)
                flush_volume(target)
                t3 = time.perf_counter()
                log(rnd, cond, len(files), nbytes, "create", t1 - t0, fl)
                log(rnd, cond, len(files), nbytes, "transfer", t2 - t1, fl)
                log(rnd, cond, len(files), nbytes, "extract", t3 - t2, fl)
                log(rnd, cond, len(files), nbytes, "total", t3 - t0, fl)
                clear(tar_local)
    clear(target / "copy")
    f.close()
    print("\nDone. Raw data:", out)


def cmd_analyze(a):
    import statistics as st
    work = Path(a.work)
    rows = list(csv.DictReader(open(work / "results_raw.csv")))
    groups = {}
    for r in rows:
        groups.setdefault((r["condition"], r["phase"]), []).append(r)

    summary = []
    for (cond, phase), rs in groups.items():
        secs = [float(r["seconds"]) for r in rs]
        nbytes = int(rs[0]["total_bytes"])
        mean = st.mean(secs); sd = st.stdev(secs) if len(secs) > 1 else 0.0
        summary.append({"condition": cond, "phase": phase, "files": rs[0]["files"], "n": len(secs),
                        "mean_s": mean, "sd_s": sd, "min_s": min(secs), "max_s": max(secs),
                        "MB_per_s": (nbytes / 1e6) / mean if nbytes else 0.0})
    order = ["A_single", "S_200", "B_small", "S_20000", "E_empty", "C_archive"]
    porder = ["transfer", "create", "extract", "total"]
    summary.sort(key=lambda s: (order.index(s["condition"]) if s["condition"] in order else 99,
                                porder.index(s["phase"]) if s["phase"] in porder else 99))

    get = lambda c, p="transfer": next((s for s in summary if s["condition"] == c and s["phase"] == p), None)
    A, B, C = get("A_single"), get("B_small"), get("C_archive", "total")

    lines = ["# Results summary", "", "| Condition | Phase | Files | n | Mean (s) | SD (s) | Min | Max | MB/s |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s in summary:
        lines.append(f"| {s['condition']} | {s['phase']} | {s['files']} | {s['n']} | {s['mean_s']:.2f} | "
                     f"{s['sd_s']:.2f} | {s['min_s']:.2f} | {s['max_s']:.2f} | {s['MB_per_s']:.2f} |")
    lines.append("")
    if A and B:
        drop = (A["MB_per_s"] - B["MB_per_s"]) / A["MB_per_s"] * 100
        per_file = (B["mean_s"] - A["mean_s"]) / 2000 * 1000
        lines += [f"- Throughput drop, 2000 small files vs 1 large file: **{drop:.1f} %**",
                  f"- Extra time per file (B - A) / 2000: **{per_file:.2f} ms per file**"]
    E = get("E_empty")
    if E:
        lines.append(f"- 2000 empty files (metadata only): **{E['mean_s']:.2f} s** "
                     f"= {E['mean_s']/2000*1000:.2f} ms per file")
    if B and C:
        lines.append(f"- Archive route total (create + transfer + extract): **{C['mean_s']:.2f} s** "
                     f"vs direct small-file copy **{B['mean_s']:.2f} s**")
    text = "\n".join(lines)
    (work / "results_summary.md").write_text(text)
    with open(work / "results_summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0].keys())); w.writeheader(); w.writerows(summary)
    print(text)

    try:
        import matplotlib; matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        bars = [s for s in summary if s["phase"] == "transfer" and s["condition"] != "C_archive"]
        if C: bars.append({**C, "condition": "C_archive (total)"})
        fig, ax = plt.subplots(figsize=(8, 4.5))
        ax.bar([b["condition"] for b in bars], [b["mean_s"] for b in bars],
               yerr=[b["sd_s"] for b in bars], capsize=5, color="#4C72B0")
        ax.set_ylabel("Transfer time (s), mean ± SD"); ax.set_title("Transfer time by dataset (2000 MB total each)")
        plt.xticks(rotation=20, ha="right"); plt.tight_layout()
        fig.savefig(work / "fig_transfer_time.png", dpi=200)
        print("Chart saved:", work / "fig_transfer_time.png")
    except ImportError:
        print("(Install matplotlib for the chart:  pip install matplotlib)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate"); g.add_argument("--work", required=True)
    g.add_argument("--total-mb", type=float, default=2000)
    r = sub.add_parser("run"); r.add_argument("--work", required=True); r.add_argument("--target", required=True)
    r.add_argument("--runs", type=int, default=10); r.add_argument("--seed", type=int, default=77853)
    r.add_argument("--quick", action="store_true", help="only A, B and archive (skip scaling checks)")
    r.add_argument("--pause", action="store_true", help="pause before each trial so you can re-plug the USB")
    n = sub.add_parser("analyze"); n.add_argument("--work", required=True)
    a = ap.parse_args()
    {"generate": cmd_generate, "run": cmd_run, "analyze": cmd_analyze}[a.cmd](a)


if __name__ == "__main__":
    main()
