# Lateral Native (MVP)

A local-first "second brain" for the desktop. Captures thoughts and retrieves relevant past context using local embeddings.

## Features
- **Local Only:** Runs completely offline.
- **Smart Retrieval:** Uses `sentence-transformers` (all-MiniLM-L6-v2) and `chromadb` to find semantically similar thoughts.
- **Smart Context:** Monitors your clipboard in the background. if you copy text that matches a past thought, you get a notification!
- **Memory Stats:** Visual indicator of your memory bank's usage.
- **Modern UI:** Built with `PyQt6` and `PyQt6-Fluent-Widgets` for a sleek, Spotlight-like interface.

## Installation

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

Run the application:
```bash
python main.py
```

**Interaction:**
1. A frameless search bar will appear centered on your screen.
2. Type a thought and press **Enter**.
3. The thought is saved to `./lateral_memory`.
4. The window expands to show the 3 most similar past thoughts.
5. **Context Monitor:** Keep the app running. Copy text from another app. If it matches a saved thought, a system notification will appear.

## Docker

To run in Docker (requires X11 forwarding):

```bash
docker build -t lateral .
docker run -e DISPLAY=$DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix -v $(pwd)/lateral_memory:/app/lateral_memory lateral
```
*(Note: X11 forwarding config varies by OS)*

## Building for macOS

To create a standalone `.app`:

```bash
chmod +x build_mac.sh
./build_mac.sh
```
The output will be in `dist/Lateral.app`.

## Architecture
- `main.py`: GUI implementation (PyQt6).
- `lateral_engine.py`: Core logic (Embeddings + Database).
- `test_engine.py`: Unit tests for the core engine.
