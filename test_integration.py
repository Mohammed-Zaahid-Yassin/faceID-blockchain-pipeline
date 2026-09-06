"""
TrustChain — Integration Test Suite (Person B)
Run this to verify the full pipeline before demo / hackathon submission.

Usage: python test_integration.py
"""

import json
import os
import sys
import time
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent / "src"))

PASS = "\033[92m✓\033[0m"
FAIL = "\033[91m✗\033[0m"
WARN = "\033[93m⚠\033[0m"
HEAD = "\033[96m──\033[0m"

results = []

def check(name, condition, detail=""):
    status = PASS if condition else FAIL
    print(f"  {status} {name}" + (f"  [{detail}]" if detail else ""))
    results.append((name, condition))
    return condition


def section(title):
    print(f"\n{HEAD} {title}")


# ── Generate test images ──────────────────────────────────────────────────────

def make_face_image(path, vary=0):
    img = Image.new("RGB", (256, 256), color=(200 + vary, 180, 160))
    draw = ImageDraw.Draw(img)
    draw.ellipse([60, 40, 196, 216], fill=(220, 190, 160), outline=(180, 150, 120), width=2)
    draw.ellipse([85 + vary, 90, 110 + vary, 115], fill=(60, 40, 20))
    draw.ellipse([146, 90, 171, 115], fill=(60, 40, 20))
    draw.polygon([(128, 120), (118, 150), (138, 150)], fill=(190, 160, 130))
    draw.arc([100, 155, 156, 185], start=0, end=180, fill=(160, 80, 80), width=3)
    img.save(path)
    return path


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_face_module():
    section("Module 1 — Face Encoding")
    from face_module import process_image, faces_match

    img_a = "/tmp/tc_test_a.png"
    img_b = "/tmp/tc_test_b.png"
    img_c = "/tmp/tc_test_c.png"
    make_face_image(img_a, vary=0)
    make_face_image(img_b, vary=2)   # slight variation — should still match
    make_face_image(img_c, vary=40)  # more different

    r = process_image(img_a)
    check("process_image returns dict", isinstance(r, dict))
    check("source_sha256 present (64 hex)", len(r.get("source_sha256", "")) == 64)
    check("encoding keys present", all(k in r["encoding"] for k in ["phash", "dhash", "composite_fingerprint"]))
    check("phash non-empty", len(r["encoding"]["phash"]) > 0)

    ra = process_image(img_a)
    rb = process_image(img_b)
    m = faces_match(ra["encoding"], rb["encoding"])
    check("faces_match returns dict", isinstance(m, dict))
    check("similarity_pct in [0,100]", 0 <= m["similarity_pct"] <= 100)
    check("same image = 100% similarity",
          faces_match(ra["encoding"], ra["encoding"])["similarity_pct"] == 100.0)


def test_deepfake_module():
    section("Module 2 — Authenticity Analysis")
    from deepfake_module import analyse_image

    img = "/tmp/tc_test_a.png"
    r = analyse_image(img)

    check("analyse_image returns dict", isinstance(r, dict))
    check("content_hash present", len(r.get("content_hash", "")) == 64)
    check("scoring block present", "scoring" in r)

    score = r["scoring"]["authenticity_score"]
    check("score is 0–100", 0 <= score <= 100, f"score={score}")
    check("verdict string present", isinstance(r["scoring"]["verdict"], str))
    check("flags is list", isinstance(r["scoring"]["flags"], list))
    check("ela block present", "ela" in r["analysis"])
    check("noise block present", "noise" in r["analysis"])


def test_blockchain_module():
    section("Module 3 — Blockchain / Ledger")
    # Use a temp DB so tests don't pollute the real ledger
    import blockchain_module
    original_db = blockchain_module.DB_PATH
    blockchain_module.DB_PATH = Path("/tmp/tc_test.db")
    if blockchain_module.DB_PATH.exists():
        blockchain_module.DB_PATH.unlink()

    from blockchain_module import AttestationRecord, attest, verify_record, list_records, merkle_root, merkle_proof

    # Merkle correctness
    leaves = ["aaa", "bbb", "ccc"]
    root = merkle_root(leaves)
    check("merkle_root returns 64-char hex", len(root) == 64)
    proof = merkle_proof(leaves, 0)
    check("merkle_proof returns list", isinstance(proof, list))

    # Write and verify
    rec = AttestationRecord(
        record_type="test_claim",
        content_hash="a" * 64,
        face_fingerprint="b" * 64,
        authenticity_score=77,
        verdict="LIKELY AUTHENTIC",
        timestamp=int(time.time()),
        owner_label="test_user",
        metadata_json=json.dumps({"test": True}),
    )

    result = attest(rec, backend="local")
    local = result.get("local", result)
    leaf = local["leaf_hash"]

    check("leaf_hash is 64 chars", len(leaf) == 64)
    check("record_id assigned", local["record_id"] is not None)
    check("block_index >= 1", local["block_index"] >= 1)
    check("merkle_root in result", len(local["merkle_root"]) == 64)

    # Verify
    v = verify_record(leaf)
    check("verify finds record", v["found"])
    check("integrity valid", v["integrity_valid"])
    check("tampered=False", not v["tampered"])
    check("root matches", v["stored_merkle_root"] == v["computed_merkle_root"])

    # Write second record — root should change
    rec2 = AttestationRecord(
        record_type="test_claim2",
        content_hash="c" * 64,
        face_fingerprint="d" * 64,
        authenticity_score=55,
        verdict="UNCERTAIN",
        timestamp=int(time.time()) + 1,
        owner_label="test_user2",
        metadata_json="{}",
    )
    r2 = attest(rec2, backend="local")
    local2 = r2.get("local", r2)
    check("second record gets new block", local2["block_index"] == local["block_index"] + 1)
    check("total_records increments", local2["total_records"] == 2)

    # Both old records still verify
    v1 = verify_record(leaf)
    v2 = verify_record(local2["leaf_hash"])
    check("first record still verifies after second write", v1["integrity_valid"])
    check("second record verifies", v2["integrity_valid"])

    # list_records
    records = list_records()
    check("list_records returns list", isinstance(records, list))
    check("list has 2 entries", len(records) == 2)

    # Restore DB path
    blockchain_module.DB_PATH = original_db


def test_pipeline_integration():
    section("Full Pipeline Integration")
    import subprocess
    img = "/tmp/tc_test_a.png"
    make_face_image(img)

    result = subprocess.run(
        [sys.executable, "src/pipeline.py", "register", img, "test_owner", "local"],
        capture_output=True, text=True, cwd=str(Path(__file__).parent)
    )

    check("pipeline exits 0", result.returncode == 0, f"stderr={result.stderr[:80]}")
    check("leaf hash in output", "Leaf hash" in result.stdout)

    # Extract leaf hash
    leaf = None
    for line in result.stdout.splitlines():
        if "verify" in line and len(line.strip()) > 60:
            parts = line.strip().split()
            for p in parts:
                if len(p) == 64:
                    leaf = p
                    break

    check("leaf hash extractable from output", leaf is not None, str(leaf)[:16] if leaf else "not found")

    if leaf:
        r2 = subprocess.run(
            [sys.executable, "src/pipeline.py", "verify", leaf],
            capture_output=True, text=True, cwd=str(Path(__file__).parent)
        )
        check("verify command exits 0", r2.returncode == 0)
        check("MERKLE INTEGRITY VALID in output", "MERKLE INTEGRITY VALID" in r2.stdout)

    r3 = subprocess.run(
        [sys.executable, "src/pipeline.py", "list"],
        capture_output=True, text=True, cwd=str(Path(__file__).parent)
    )
    check("list command exits 0", r3.returncode == 0)


def test_demo_file():
    section("Demo UI")
    demo_path = Path(__file__).parent / "demo" / "index.html"
    check("demo/index.html exists", demo_path.exists())
    html = demo_path.read_text()
    check("upload zone present", 'upload-zone' in html)
    check("score ring present", 'score-ring' in html)
    check("merkle visual present", 'merkle-visual' in html)
    check("verify section present", 'verify-section' in html)


# ── Summary ───────────────────────────────────────────────────────────────────

def main():
    print("\n\033[96m\033[1mTrustChain Integration Tests\033[0m")
    print("=" * 48)

    test_face_module()
    test_deepfake_module()
    test_blockchain_module()
    test_pipeline_integration()
    test_demo_file()

    passed = sum(1 for _, ok in results if ok)
    total  = len(results)
    failed = total - passed

    print(f"\n{'=' * 48}")
    print(f"  {PASS} Passed: {passed}/{total}")
    if failed:
        print(f"  {FAIL} Failed: {failed}/{total}")
        for name, ok in results:
            if not ok:
                print(f"       {FAIL} {name}")
    else:
        print(f"\n  \033[92m\033[1mAll tests passed — ready to demo!\033[0m")

    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()
