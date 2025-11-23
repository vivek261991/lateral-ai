# Lateral Native - Mobile Client

This is a React Native (Expo) client for Lateral Native.

## Architecture

Because the Lateral Engine (ChromaDB + Sentence Transformers) requires heavy Python dependencies that do not run natively on Android/iOS easily, this client is designed to connect to your desktop running the `server.py` instance on your local network.

## Setup

1. **Start the Desktop Server:**
   On your computer, run:
   ```bash
   pip install fastapi uvicorn
   python server.py
   ```
   This will start the API on `0.0.0.0:8000`.

2. **Configure IP:**
   Find your computer's local IP address (e.g., `192.168.1.50`).
   Open `mobile/App.js` and update `API_URL`:
   ```javascript
   const API_URL = 'http://192.168.1.50:8000';
   ```

3. **Run Mobile App:**
   Ensure you have Node.js installed.
   ```bash
   cd mobile
   npm install
   npm run android
   ```
   Scan the QR code with the Expo Go app on your Android phone (ensure phone is on same WiFi).
