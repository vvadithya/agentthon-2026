import json
import pathlib
import subprocess
import time
import sys
import statistics

UNITS = [
    "t3-ca-baseline-calm",
    "t3-as01-base-mix",
    "t3-as06-throughput-fast",
    "t3-s019-latency-jitter-kendall",
    "t3-gb-base-30agent-30s",
    "t3-gb-highfreq-40hz-60s",
    "t3-gb-mega-throughput",
    "t3-mr-deep-book-state-size",
    "t3-mp05-cancel-churn-newest",
    "t3-ra01-fundamental-shock-mid",
    "t3-sf-01-baseline-regime",
    "t3-gbatch-dense-3",
    "t3-gbatch-homog-8",
    "t3-gbatch-hetero-mix",
]

IMAGES = {
    "vv12": "agenthon-t3:vv12",
    "vv13": "agenthon-t3:vv13",
}

ROOT = pathlib.Path(__file__).resolve().parent.parent
TRACK_REPO = ROOT.parent / "track3-simulation-public"
OUTPUT_BASE = ROOT / "results" / "benchmark_vv12_vs_vv13"
OUTPUT_BASE.mkdir(parents=True, exist_ok=True)

def run_one(image_tag: str, unit_name: str, out_dir: pathlib.Path) -> dict:
    unit_dir = TRACK_REPO / "units" / unit_name
    is_batch = (unit_dir / "scenarios").is_dir()
    
    out_dir.mkdir(parents=True, exist_ok=True)
    for f in out_dir.iterdir():
        if f.is_file():
            f.unlink()
        
    u_mount = str(unit_dir.resolve()).replace("\\", "/")
    o_mount = str(out_dir.resolve()).replace("\\", "/")
    
    if is_batch:
        cmd = [
            "docker", "run", "--rm",
            "--network", "none",
            "--cpus", "4",
            "-v", f"{u_mount}:/input:ro",
            "-v", f"{o_mount}:/output",
            image_tag,
            "simulate-batch",
            "--batch-dir", "/input/scenarios",
            "--out-dir", "/output"
        ]
        result_file = out_dir / "batch_events.json"
    else:
        cmd = [
            "docker", "run", "--rm",
            "--network", "none",
            "--cpus", "4",
            "-v", f"{u_mount}:/input:ro",
            "-v", f"{o_mount}:/output",
            image_tag,
            "simulate",
            "--config", "/input/scenario.json",
            "--out", "/output/trace.parquet"
        ]
        result_file = out_dir / "events.json"

    t0 = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    t1 = time.perf_counter()
    
    wall_docker = t1 - t0
    if proc.returncode != 0:
        return {"error": proc.stderr or proc.stdout, "returncode": proc.returncode}
        
    if not result_file.exists():
        return {"error": f"Missing {result_file.name}", "returncode": 1}
        
    data = json.loads(result_file.read_text())
    events = data.get("total_events") or data.get("n_events", 0)
    reported_eps = data.get("events_per_sec", 0.0)
    reported_wall = data.get("wall_clock_sec", 0.0)
    docker_eps = events / wall_docker if wall_docker > 0 else 0
    trace_sha = data.get("trace_sha256") or (data.get("per_scenario", [{}])[0].get("trace_sha256", ""))
    
    return {
        "events": events,
        "reported_eps": reported_eps,
        "reported_wall": reported_wall,
        "docker_eps": docker_eps,
        "docker_wall": wall_docker,
        "trace_sha": trace_sha,
    }

def main():
    print("=" * 80)
    print(f"HEAD-TO-HEAD BENCHMARK (4 CPUS CFS BUDGET): vv12 vs vv13 across {len(UNITS)} units")
    print("=" * 80)
    
    results = {}
    for i, unit in enumerate(UNITS, 1):
        print(f"[{i:02d}/{len(UNITS):02d}] Testing {unit:<32} ...", end=" ", flush=True)
        results[unit] = {}
        for ver, tag in IMAGES.items():
            out_dir = OUTPUT_BASE / ver / unit
            res = run_one(tag, unit, out_dir)
            results[unit][ver] = res
            
        r12 = results[unit]["vv12"]
        r13 = results[unit]["vv13"]
        if "error" in r12 or "error" in r13:
            print(f"ERROR: vv12={r12.get('error')}, vv13={r13.get('error')}")
            continue
            
        ratio_rep = ((r13["reported_eps"] / r12["reported_eps"]) - 1.0) * 100 if r12["reported_eps"] else 0
        ratio_doc = ((r13["docker_eps"] / r12["docker_eps"]) - 1.0) * 100 if r12["docker_eps"] else 0
        sha_ok = "PASS" if r12["trace_sha"] == r13["trace_sha"] else "DIFF"
        
        print(f"vv12={r12['reported_eps']:>10,.0f} | vv13={r13['reported_eps']:>10,.0f} eps ({ratio_rep:>+6.1f}%) | docker={ratio_doc:>+6.1f}% | sha={sha_ok}")

    results_file = ROOT / "results" / "benchmark_vv12_vs_vv13_results.json"
    results_file.write_text(json.dumps(results, indent=2))
    
    print("\n" + "=" * 100)
    print(f"{'Unit':<32} | {'Events':>8} | {'vv12 Rep':>11} | {'vv13 Rep':>11} | {'Rep Speedup':>11} | {'vv12 Doc':>11} | {'vv13 Doc':>11} | {'Doc Speedup':>11}")
    print("-" * 100)
    
    rep_12, rep_13 = [], []
    doc_12, doc_13 = [], []
    
    for unit, r in results.items():
        if "error" in r["vv12"] or "error" in r["vv13"]:
            continue
        ev = r["vv12"]["events"]
        e12_r = r["vv12"]["reported_eps"]
        e13_r = r["vv13"]["reported_eps"]
        e12_d = r["vv12"]["docker_eps"]
        e13_d = r["vv13"]["docker_eps"]
        
        rep_12.append(e12_r)
        rep_13.append(e13_r)
        doc_12.append(e12_d)
        doc_13.append(e13_d)
        
        s_rep = ((e13_r / e12_r) - 1.0) * 100 if e12_r else 0
        s_doc = ((e13_d / e12_d) - 1.0) * 100 if e12_d else 0
        print(f"{unit:<32} | {ev:>8,d} | {e12_r:>11,.0f} | {e13_r:>11,.0f} | {s_rep:>+10.1f}% | {e12_d:>11,.0f} | {e13_d:>11,.0f} | {s_doc:>+10.1f}%")

    print("-" * 100)
    mean_rep12 = statistics.mean(rep_12)
    mean_rep13 = statistics.mean(rep_13)
    mean_doc12 = statistics.mean(doc_12)
    mean_doc13 = statistics.mean(doc_13)
    
    speedup_rep = ((mean_rep13 / mean_rep12) - 1.0) * 100
    speedup_doc = ((mean_doc13 / mean_doc12) - 1.0) * 100
    
    print(f"{'ARITHMETIC MEAN':<32} | {'-':>8} | {mean_rep12:>11,.0f} | {mean_rep13:>11,.0f} | {speedup_rep:>+10.1f}% | {mean_doc12:>11,.0f} | {mean_doc13:>11,.0f} | {speedup_doc:>+10.1f}%")
    print("=" * 100)

if __name__ == "__main__":
    main()
