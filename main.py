import time
import json
import sys
from vision import run_search
from blockchain import AttestationRecord, attest

def main():
    image_path = "cr7.jpeg"
    
    print("\n==========================================")
    print("  STEP 1: FACE ID & SOCIAL MEDIA MATCH")
    print("==========================================")
    
    # 1. Run your vision script
    face_hash, social_url = run_search(image_path)

    if not face_hash or "Error" in face_hash:
        print("\n[!] Pipeline stopped: Could not detect face.")
        sys.exit(1)

    print("\n==========================================")
    print("  STEP 2: BLOCKCHAIN ATTESTATION")
    print("==========================================")
    
    # 2. Package your results into your friend's Blockchain record format
    record = AttestationRecord(
        record_type="social_identity_verification",
        content_hash=face_hash,
        face_fingerprint=face_hash,
        authenticity_score=100,
        verdict="Match Found",
        timestamp=int(time.time()),
        owner_label="Hackathon_Submission",
        metadata_json=json.dumps({
            "social_media_match": social_url
        })
    )

    print("--> Sending data to the ledger...")
    
    try:
        # Change backend="local" to backend="sepolia" if you filled out the .env file!
        attestation = attest(record, backend="local") 
        local_data = attestation.get("local", attestation)
        eth_data = attestation.get("ethereum", {})
        
        print("\n==========================================")
        print("  HACKATHON PIPELINE COMPLETE! ✅")
        print("==========================================")
        print(f"  Biometric Hash : {face_hash}")
        print(f"  Matched Post   : {social_url}")
        print(f"  Local Hash ID  : {local_data.get('leaf_hash', 'N/A')}")
        
        if eth_data.get("tx_hash"):
            print(f"  Ethereum TX    : {eth_data.get('tx_hash')}")
            print(f"  Explorer Link  : {eth_data.get('verification_url')}")
        
    except Exception as e:
        print(f"\n[!] Blockchain Error: {e}")

if __name__ == "__main__":
    main()