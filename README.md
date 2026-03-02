# Smart Crowd Management System

## Project Overview
This project is a real-time crowd monitoring system designed for public safety in high-density areas. It utilizes a **Python Flask backend** to process crowd data and a **Modern Web Dashboard** to visualize real-time alerts and statistics.

---

## 🛠 Working Model

### 1. Backend (The Brain)
- **Technology**: Python, Flask
- **Logic**: The backend serves a JSON API at `http://127.0.0.1:8001/crowd-data`.
- **Real-Life Extension**: In a production environment, the `app.py` script would integrate with **OpenCV** and a deep learning model (like **YOLOv8** or **DeepSORT**). The script would capture video from an IP camera, count the number of human bounding boxes, and update the API response dynamically.

### 2. Frontend (The Interface)
- **Technology**: HTML5, CSS3 (Glassmorphism), JavaScript (ES6+), Lucide Icons.
- **Connection**: The frontend uses the **JavaScript Fetch API** to communicate with the Flask server.
- **API Polling**: A `setInterval` function runs every 2 seconds, triggering an `async/await` fetch request. This ensures the dashboard reflects the very latest data without requiring a page reload.

### 3. Data Flow
1. **Camera Feed** → AI Model (OpenCV/YOLO) → Calculates Count.
2. **Flask Backend** → Receives Count → Assigns Status (SAFE/WARNING/DANGER).
3. **Frontend Dashboard** → Polls API → Updates UI Components & Fires System Alerts.

---

## 🚀 How to Run

### Step 1: Start the Backend
Navigate to the `backend` folder and run the Flask server:
```bash
cd backend
python app.py
```
*Note: Ensure `flask` and `flask-cors` are installed (`pip install flask flask-cors`).*

### Step 2: Open the Dashboard
Open the `index.html` file in your browser (Chrome or Edge recommended).

---

## 💡 Real-Life Application
- **Stampede Prevention**: Authorities receive instant "DANGER" alerts on their mobile devices or control room screens when density exceeds safe limits.
- **Smart Policing**: Identify peak hours and locations to deploy security personnel effectively.
- **Event Management**: Organizers of festivals or political rallies can monitor flow in real-time to manage barricades and entry points.

## ✅ Technology Highlights
- **CORS Enabled**: Cross-Origin Resource Sharing is enabled to allow frontend-backend communication.
- **Async Polling**: Non-blocking data updates for a smooth user experience.
- **Responsive UI**: Optimized for both high-resolution control room monitors and tablets.
