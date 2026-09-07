import cv2
import numpy as np
import base64
import hashlib
import requests

# Replace with your free API keys from ImgBB and SerpApi
IMGBB_API_KEY = "key"
SERPAPI_API_KEY = "key"

def run_search(image_path):
    print("\n   [Vision] Detecting face and generating fingerprint using OpenCV...")
    try:
        # Load the image
        img = cv2.imread(image_path)
        if img is None:
            return "Error: Could not read image", None
            
        height, width = img.shape[:2]

        # Initialize the lightweight OpenCV models
        detector = cv2.FaceDetectorYN.create("face_detection_yunet_2023mar.onnx", "", (width, height))
        recognizer = cv2.FaceRecognizerSF.create("face_recognition_sface_2021dec.onnx", "")

        # Detect the face
        _, faces = detector.detect(img)
        if faces is None:
            return "Error: No face detected", None

        # Align the crop and extract the 128-dimensional embedding
        aligned_face = recognizer.alignCrop(img, faces[0])
        face_embedding = recognizer.feature(aligned_face)

        # Hash the raw embedding bytes into a clean string for the blockchain
        face_fingerprint = hashlib.sha256(face_embedding.tobytes()).hexdigest()
        print(f"   [Vision] -> Face Hash: 0x{face_fingerprint[:10]}...")

    except Exception as e:
        return f"Error in OpenCV pipeline: {e}", None

    print("   [Vision] Uploading image temporarily for search...")
    with open(image_path, "rb") as file:
        img_base64 = base64.b64encode(file.read()).decode('utf-8')
    
    imgbb_response = requests.post(
        "https://api.imgbb.com/1/upload", 
        data={"key": IMGBB_API_KEY, "image": img_base64}
    ).json()
    
    uploaded_url = imgbb_response["data"]["url"]

    print("   [Vision] Running Google Lens reverse image search...")
    lens_url = f"https://serpapi.com/search.json?engine=google_lens&url={uploaded_url}&api_key={SERPAPI_API_KEY}"
    lens_results = requests.get(lens_url).json()

    print("   [Vision] Filtering for social media matches...")
    social_url = "No social media match found."
    
    if "visual_matches" in lens_results:
        for match in lens_results["visual_matches"]:
            link = match.get("link", "")
            if any(domain in link for domain in ["linkedin.com", "instagram.com", "twitter.com", "x.com"]):
                social_url = link
                break

    return face_fingerprint, social_url

# This ensures the test only runs if you execute vision.py directly, 
# not when pipeline.py imports it.
if __name__ == "__main__":
    hash_result, url_result = run_search("cr7.jpeg")
    print(f"\nFinal Outputs:\nHash: {hash_result}\nURL: {url_result}")