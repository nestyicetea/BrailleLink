# Use a slim Python 3.10 image (stable for PyTorch/Ultralytics)
FROM python:3.10-slim

# Set the working directory inside the container
WORKDIR /app

# Install system dependencies required for OpenCV
# (libgl1 and libglib2.0-0 are mandatory to prevent cv2 import errors)
RUN apt-get update && apt-get install -y \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first to leverage Docker caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy all files from the train folder (including models/ and your scripts)
COPY . .

# Start the RunPod handler
CMD ["python", "-u", "handler.py"]