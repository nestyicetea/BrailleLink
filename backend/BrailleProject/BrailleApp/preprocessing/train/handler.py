import runpod
import base64
import io
import traceback
from PIL import Image
from ultralytics import YOLO

# ==========================================
# 1. LOAD MODELS & IMPORTS (Runs once on startup)
# ==========================================
# Use absolute paths inside the container (/app/...)
MODEL_PATH = "/app/models/best.pt"
print(f"Loading YOLO model from {MODEL_PATH}...")
model = YOLO(MODEL_PATH)

# TODO: Import your actual preprocessing scripts here
# from enhance import enhance_image
# from extract_braille import extract_braille
# from GeoTr import unwarp_image 
# from IllTr import correct_illumination

# ==========================================
# 2. THE HANDLER FUNCTION (Runs per request)
# ==========================================
def handler(job):
    try:
        job_input = job["input"]
        
        # 1. Get the image from the Django payload
        image_b64 = job_input.get("image_base64")
        if not image_b64:
            return {"error": "Missing 'image_base64' in input payload"}

        # 2. Decode Base64 to PIL Image
        image_bytes = base64.b64decode(image_b64)
        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")

        # ==========================================
        # 3. RUN PREPROCESSING (TODO: Update this!)
        # ==========================================
        # Call your custom functions here in the correct order.
        # Example:
        # image = correct_illumination(image)
        # image = unwarp_image(image)
        # image = enhance_image(image)

        # ==========================================
        # 4. RUN YOLO INFERENCE
        # ==========================================
        # Run inference on the (hopefully) preprocessed image
        results = model(image)

        # 5. Extract Results
        # This extracts the bounding boxes, classes, and confidence scores
        detections = []
        for r in results:
            for box in r.boxes:
                detections.append({
                    "class": model.names[int(box.cls[0])],
                    "confidence": float(box.conf[0]),
                    "bbox": box.xyxy[0].tolist() # [x1, y1, x2, y2]
                })

        # ==========================================
        # 6. RETURN TO DJANGO
        # ==========================================
        return {
            "status": "success",
            "detections": detections,
            # Add any translated text here if your script generates it
            # "translated_text": "..." 
        }

    except Exception as e:
        # Print the full error to RunPod logs for debugging
        print(f"Error processing job: {traceback.format_exc()}")
        return {"error": str(e)}

# ==========================================
# 3. START RUNPOD SERVERLESS
# ==========================================
if __name__ == "__main__":
    print("--- Starting Braille RunPod Worker ---")
    runpod.serverless.start({"handler": handler})