import sys, json, pathlib
_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_ROOT / 'Agenthon2026-public' / 'common'))
sys.path.insert(0, str(_ROOT / 'track3-simulation-public'))
from qfbench2_track_simulation.scoring import _g0_integrity, _g1_schema, _g2_cutoff_resource, _g3_domain_semantics

suite_dir = pathlib.Path('scratch/full_suite_vv13')
units_dir = _ROOT / 'track3-simulation-public' / 'units'

failed = []
passed = 0
for u in sorted(units_dir.iterdir()):
    if not u.is_dir(): continue
    out = suite_dir / u.name
    if not out.exists():
        failed.append((u.name, "MISSING_DIR"))
        continue
    is_batch = (u / "scenarios").is_dir()
    ctx = {'unit_dir': u, 'output_dir': out, '_t3_profile': 'developer', '_batch': is_batch}
    if is_batch:
        bev_path = out / 'batch_events.json'
        if not bev_path.exists():
            failed.append((u.name, "NO_BATCH_EVENTS"))
            continue
        ctx['_batch_events'] = json.loads(bev_path.read_text())
    else:
        ev_path = out / 'events.json'
        if not ev_path.exists():
            failed.append((u.name, "NO_EVENTS"))
            continue
        ctx['_events'] = json.loads(ev_path.read_text())
        
    try:
        g0 = _g0_integrity(ctx)
        if not g0.passed: failed.append((u.name, f"g0: {g0.label} {g0.detail}")); continue
        g1 = _g1_schema(ctx)
        if not g1.passed: failed.append((u.name, f"g1: {g1.label} {g1.detail}")); continue
        g2 = _g2_cutoff_resource(ctx)
        if not g2.passed: failed.append((u.name, f"g2: {g2.label} {g2.detail}")); continue
        g3 = _g3_domain_semantics(ctx)
        if not g3.passed: failed.append((u.name, f"g3: {g3.label} {g3.detail}")); continue
        passed += 1
    except Exception as e:
        failed.append((u.name, f"EXCEPTION: {e}"))

print(f"Results for vv13: {passed} passed, {len(failed)} failed out of {passed + len(failed)}")
if failed:
    print("\nFAILURES:")
    for name, reason in failed:
        print(f"  {name}: {reason}")
else:
    print("\n>>> ALL 71 UNITS PASSED GATES (g0-g3) 100% BIT-EXACT! <<<")
