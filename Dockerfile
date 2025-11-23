FROM python:3.12-slim

# Install system dependencies required for PyQt and ChromaDB (and OpenGL for GUI)
# libgl1-mesa-glx and libx11-6 are crucial for Qt
# python3-tk is sometimes needed for pyperclip clipboard fallback if xclip/xsel missing
RUN apt-get update && apt-get install -y \
    gcc \
    python3-dev \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libx11-6 \
    libxext6 \
    libxrender1 \
    libxtst6 \
    libxi6 \
    xclip \
    xsel \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements first for cache efficiency
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app source
COPY . .

# Create memory directory
RUN mkdir -p lateral_memory

# Environment variable for Qt
ENV QT_DEBUG_PLUGINS=0
# Fix for some Docker X11 forwarding issues
ENV QT_X11_NO_MITSHM=1

# Entry point
CMD ["python", "main.py"]
