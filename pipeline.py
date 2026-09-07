"""
TrustChain Pipeline — Main Orchestrator
Runs all three modules in sequence:
  1. Face detection & encoding
  2. Content authenticity / deepfake detection
  3. Blockchain attestation

Usage:
  python pipeline.py register <image>              # Register ownership claim
  python pipeline.py verify <leaf_hash>            # Verify a record
  python pipeline.py compare <image1> <image2>     # Compare two faces
  python pipeline.py list                          # List all records
  python pipeline.py demo                          # Run demo with synthetic image
"""

import json
import os
import sys
import time
from pathlib import Path

# Allow running from either src/ or project root
sys.path.insert(0, str(Path(__file__).parent))

from face_module import process_image, faces_match
from deepfake_module import analyse_image
from blockchain_module import AttestationRecord, attest, verify_record, list_records

# --- NEW: Import your vision module ---
from vision import run_search

try:
    from colorama import Fore, Style, init as colorama_init
    colorama_init()
    HAS_COLOR = True
except ImportError:
    HAS_COLOR = False
    class Fore:
        GREEN = RED = YELLOW = CYAN = MAGENTA = BLUE = WHITE = ""
    class Style:
        BRIGHT = RESET_ALL = DIM = ""


def banner():
    print(f"""
{Fore.CYAN}{Style.BRIGHT}
╔══════════════════════════════════════════════════════╗
║          T R U S T C H A I N   P I P E L I N E       ║
║   Face Auth · Content Verification · Blockchain      ║
╚══════════════════════════════════════════════════════╝
{Style.RESET_ALL}""")


def section(title: str):
    print(f"\n{Fore.YELLOW}{Style.BRIGHT}── {title} {'─' * (50 - len(title))}{Style.RESET_ALL}")


def ok(msg: str):
    print(f"  {Fore.GREEN}✓{Style.RESET_ALL} {msg}")


def warn(msg: str):
    print(f"  {Fore.YELLOW}⚠{Style.RESET_ALL} {msg}")


def err(msg: str):
    print(f"  {Fore.RED}✗{Style.RESET_ALL} {msg}")


def info(msg: str):
    print(f"  {Fore.CYAN}·{Style.RESET_ALL} {msg}")


# ── Register Command ──────────────────────────────────────────────────────────

def cmd_register(image_path: str, owner_label: str = "anonymous", backend: str = "local"):
    banner()
    section("MODULE 1 — Face Detection & Encoding")

    try:
        face_result = process_image(image_path)
    except FileNotFoundError as e:
        err(str(e))
        sys.exit(1)

    if face_result["face_detected"]:
        ok(f"Face detected ({face_result['face_candidates']} candidate region(s))")
        ok(f"Face region: {face_result['face_region']}")
    else:
        warn("No clear face region detected — using full image encoding")

    enc = face_result["encoding"]
    ok(f"pHash:      {enc['phash'][:32]}...")
    ok(f"Composite:  {enc['composite_fingerprint'][:32]}...")
    ok(f"Source SHA: {face_result['source_sha256'][:32]}...")

    # ── NEW: MODULE 1B — Genuine Reverse-Image Search ───────────────────
    section("MODULE 2 — Reverse-Image Search (Social Media Match)")
    info("Executing genuine reverse lookup via Google Lens API...")
    _, social_url = run_search(image_path)
    if "http" in social_url:
        ok(f"Verified Social Match: {Fore.GREEN}{social_url}{Style.RESET_ALL}")
    else:
        warn(f"Social Match: {social_url}")

    section("MODULE 3 — Content Authenticity Analysis")
    auth_result = analyse_image(image_path)
    scoring = auth_result["scoring"]

    score = scoring["authenticity_score"]
    verdict = scoring["verdict"]
    color = Fore.GREEN if score >= 70 else (Fore.YELLOW if score >= 40 else Fore.RED)
    print(f"\n  Authenticity score: {color}{Style.BRIGHT}{score}/100{Style.RESET_ALL}")
    print(f"  Verdict: {color}{verdict}{Style.RESET_ALL}")

    if scoring["flags"]:
        for flag in scoring["flags"]:
            warn(flag)
    else:
        ok("No authenticity flags raised")

    ela = auth_result["analysis"]["ela"]
    info(f"ELA mean={ela['ela_mean']:.3f}  std={ela['ela_std']:.3f}")
    noise = auth_result["analysis"]["noise"]
    info(f"Noise std={noise['noise_std']:.3f}  kurtosis={noise['noise_kurtosis']:.3f}")

    section("MODULE 4 — Blockchain Attestation")

    # --- UPDATED: Added social_media_match to metadata ---
    record = AttestationRecord(
        record_type="face_ownership_claim",
        content_hash=face_result["source_sha256"],
        face_fingerprint=enc["composite_fingerprint"],
        authenticity_score=score,
        verdict=verdict,
        timestamp=int(time.time()),
        owner_label=owner_label,
        metadata_json=json.dumps({
            "social_media_match": social_url,
            "phash": enc["phash"],
            "dhash": enc["dhash"],
            "ela_mean": ela["ela_mean"],
            "noise_std": noise["noise_std"],
            "image_size": list(face_result["encoding"]["image_dims"]),
        }),
    )

    info(f"Writing to backend: {backend}")
    attestation = attest(record, backend=backend)
    local = attestation.get("local", attestation)

    ok(f"Record ID:     {local['record_id']}")
    ok(f"Leaf hash:     {local['leaf_hash'][:32]}...")
    ok(f"Merkle root:   {local['merkle_root'][:32]}...")
    ok(f"Block index:   {local['block_index']}")
    ok(f"Total records: {local['total_records']}")

    if attestation.get("ethereum"):
        eth = attestation["ethereum"]
        if eth.get("tx_hash"):
            ok(f"Ethereum TX:   {eth['tx_hash'][:32]}...")
            ok(f"Etherscan:     {eth['verification_url']}")
        else:
            warn(f"Ethereum write failed: {eth.get('error', 'unknown')}")

    print(f"""
{Fore.GREEN}{Style.BRIGHT}
  ╔─────────────────────────────────────────────────╗
  ║   RECORD SAVED — SAVE YOUR LEAF HASH TO VERIFY  ║
  ╚─────────────────────────────────────────────────╝
{Style.RESET_ALL}
  Leaf hash (your receipt): {Fore.CYAN}{local['leaf_hash']}{Style.RESET_ALL}
  Social Media Match:       {Fore.CYAN}{social_url}{Style.RESET_ALL}

  Verify later with:
    python pipeline.py verify {local['leaf_hash']}
""")

    return attestation


# ── Verify Command ────────────────────────────────────────────────────────────

def cmd_verify(leaf_hash: str):
    banner()
    section("Verifying Record")

    result = verify_record(leaf_hash)

    if not result["found"]:
        err(f"No record found for leaf hash: {leaf_hash}")
        sys.exit(1)

    ok(f"Record found   (ID #{result['record_id']}, block #{result['block_index']})")
    ok(f"Type:          {result['record_type']}")
    ok(f"Owner:         {result['owner_label']}")
    ok(f"Timestamp:     {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime(result['timestamp']))}")
    ok(f"Verdict:       {result['verdict']}")
    ok(f"Content hash:  {result['content_hash'][:32]}...")
    
    # NEW: Extract and display social match if it exists
    metadata = json.loads(result.get("metadata_json", "{}"))
    if "social_media_match" in metadata:
        ok(f"Social Match:  {metadata['social_media_match']}")

    print()
    if result["integrity_valid"]:
        print(f"  {Fore.GREEN}{Style.BRIGHT}✓ MERKLE INTEGRITY VALID{Style.RESET_ALL}")
        ok(f"Stored root:   {result['stored_merkle_root'][:32]}...")
        ok(f"Computed root: {result['computed_merkle_root'][:32]}...")
        ok(f"Proof steps:   {len(result['merkle_proof'])}")
    else:
        print(f"  {Fore.RED}{Style.BRIGHT}✗ MERKLE INTEGRITY FAILURE — LEDGER MAY HAVE BEEN TAMPERED WITH{Style.RESET_ALL}")

    print()


# ── Compare Command ───────────────────────────────────────────────────────────

def cmd_compare(image_a: str, image_b: str):
    banner()
    section("Face Comparison")

    result_a = process_image(image_a)
    result_b = process_image(image_b)

    match = faces_match(result_a["encoding"], result_b["encoding"])

    info(f"Image A: {Path(image_a).name}")
    info(f"Image B: {Path(image_b).name}")
    print()

    if match["match"]:
        print(f"  {Fore.GREEN}{Style.BRIGHT}✓ FACES MATCH{Style.RESET_ALL}")
    else:
        print(f"  {Fore.RED}{Style.BRIGHT}✗ FACES DO NOT MATCH{Style.RESET_ALL}")

    ok(f"Similarity:       {match['similarity_pct']}%")
    ok(f"Hamming distance: {match['hamming_distance']} / 256 bits")
    ok(f"Threshold:        {match['threshold']} bits")
    ok(f"Composite match:  {match['composite_match']}")
    print()


# ── List Command ──────────────────────────────────────────────────────────────

def cmd_list():
    banner()
    section("Recent Attestation Records")

    records = list_records(20)
    if not records:
        warn("No records found. Run: python pipeline.py register <image>")
        return

    print(f"  {'ID':>4}  {'Type':<22}  {'Verdict':<28}  {'Owner':<15}  {'Block':>5}")
    print(f"  {'─'*4}  {'─'*22}  {'─'*28}  {'─'*15}  {'─'*5}")
    for r in records:
        ts = time.strftime("%m-%d %H:%M", time.gmtime(r["timestamp"]))
        print(f"  {r['id']:>4}  {r['record_type']:<22}  {r['verdict']:<28}  {r['owner_label']:<15}  {r['block_index']:>5}")
    print()


# ── Demo Command ──────────────────────────────────────────────────────────────

def cmd_demo():
    """Generate a synthetic test image and run the full pipeline on it."""
    from PIL import Image, ImageDraw
    import random

    banner()
    section("Generating Demo Image")

    # Create a simple synthetic face-like image
    img = Image.new("RGB", (256, 256), color=(200, 180, 160))
    draw = ImageDraw.Draw(img)

    # Face oval
    draw.ellipse([60, 40, 196, 216], fill=(220, 190, 160), outline=(180, 150, 120), width=2)
    # Eyes
    draw.ellipse([85, 90, 110, 115], fill=(60, 40, 20))
    draw.ellipse([146, 90, 171, 115], fill=(60, 40, 20))
    # Nose
    draw.polygon([(128, 120), (118, 150), (138, 150)], fill=(190, 160, 130))
    # Mouth
    draw.arc([100, 155, 156, 185], start=0, end=180, fill=(160, 80, 80), width=3)
    # Eyebrows
    draw.arc([82, 72, 113, 92], start=200, end=340, fill=(80, 50, 30), width=3)
    draw.arc([143, 72, 174, 92], start=200, end=340, fill=(80, 50, 30), width=3)

    demo_path = "/tmp/trustchain_demo.png"
    img.save(demo_path)
    ok(f"Demo image saved to {demo_path}")

    cmd_register(demo_path, owner_label="demo_user", backend="local")


# ── Entry Point ───────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)

    cmd = sys.argv[1].lower()

    if cmd == "register":
        if len(sys.argv) < 3:
            err("Usage: python pipeline.py register <image> [owner_label] [local|sepolia]")
            sys.exit(1)
        image = sys.argv[2]
        owner = sys.argv[3] if len(sys.argv) > 3 else "anonymous"
        backend = sys.argv[4] if len(sys.argv) > 4 else "local"
        cmd_register(image, owner, backend)

    elif cmd == "verify":
        if len(sys.argv) < 3:
            err("Usage: python pipeline.py verify <leaf_hash>")
            sys.exit(1)
        cmd_verify(sys.argv[2])

    elif cmd == "compare":
        if len(sys.argv) < 4:
            err("Usage: python pipeline.py compare <image1> <image2>")
            sys.exit(1)
        cmd_compare(sys.argv[2], sys.argv[3])

    elif cmd == "list":
        cmd_list()

    elif cmd == "demo":
        cmd_demo()

    else:
        err(f"Unknown command: {cmd}")
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()