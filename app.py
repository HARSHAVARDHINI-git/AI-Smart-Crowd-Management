from flask import Flask, jsonify, Response, request, send_from_directory
import os
try:
    from dotenv import load_dotenv
    load_dotenv()  # loads variables from .env file automatically
except ImportError:
    pass  # python-dotenv not installed, using system environment variables
from flask_cors import CORS
import random
import time
import cv2
import threading
import numpy as np
import datetime
from ultralytics import YOLO

app = Flask(__name__)
CORS(app)

# --- CONFIGURATION ---
CAMERAS = {
    "0": {"name": "Primary (Internal)", "url": 0},
    "1": {"name": "Mobile (Phone)", "url": "http://192.168.137.37:8080/video"}
}
MODEL_PATH = os.path.join(os.path.dirname(__file__), "yolov8n.pt") 
SETTINGS_FILE = os.path.join(os.path.dirname(__file__), "settings.json")

# Twilio Config — loaded from environment variables (never hardcode secrets here)
# Create a .env file in the backend/ folder with:
#   TWILIO_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
#   TWILIO_AUTH_TOKEN=your_auth_token
#   TWILIO_FROM_NUMBER=+1xxxxxxxxxx
TWILIO_SID = os.environ.get("TWILIO_SID", "")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = os.environ.get("TWILIO_FROM_NUMBER", "")

def load_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                import json
                return json.load(f)
        except: return {}
    return {}

def save_settings(settings):
    import json
    with open(SETTINGS_FILE, "w") as f:
        json.dump(settings, f)

# Global Model Instance
print(f"Loading Global YOLOv8 Engine...")
model_global = YOLO(MODEL_PATH)

class CrowdAnalyzer:
    def __init__(self, camera_id, camera_url):
        self.camera_id = camera_id
        self.camera_url = camera_url
        self.current_count = 0
        self.status = "SAFE"
        self.lock = threading.Lock()
        self.count_buffer = [] 
        self.latest_frame = None
        self.annotated_frame = None
        self.frame_count = 0 
        self.cached_boxes = [] 
        
        # SOTA Model reference
        self.model = model_global
        
        # Feature States
        self.heatmap_enabled = False
        settings = load_settings()
        self.privacy_mode = False
        self.alerts_enabled = False
        self.safe_limit = settings.get("safe_limit", 1)
        self.warning_limit = settings.get("warning_limit", 2)
        self.admin_mobile = settings.get("admin_mobile", "")
        self.last_call_time = 0
        self.call_cooldown = 60 # 1 minute
        self.density_map = None
        
        # Alert Logic
        self.last_alert_time = 0
        self.alert_cooldown = 60
        self.evidence_dir = os.path.join(os.path.dirname(__file__), "evidence")
        if not os.path.exists(self.evidence_dir):
            os.makedirs(self.evidence_dir)

        # Dijkstra Mode State
        self.dijkstra_enabled = False
        self.grid_size = (10, 10) # 10x10 Grid for pathfinding

    def get_dijkstra_path(self, grid_weights):
        """Standard Dijkstra Implementation for 2D Grid"""
        import heapq
        rows, cols = self.grid_size
        start = (rows - 1, cols // 2) # Bottom center
        end = (0, cols // 2) # Top center
        
        queue = [(0, start, [])]
        seen = set()
        mins = {start: 0}

        while queue:
            (cost, v1, path) = heapq.heappop(queue)
            if v1 not in seen:
                seen.add(v1)
                path = path + [v1]
                if v1 == end:
                    return path

                for dr, dc in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
                    r, c = v1[0] + dr, v1[1] + dc
                    if 0 <= r < rows and 0 <= c < cols:
                        v2 = (r, c)
                        if v2 in seen: continue
                        
                        next_cost = cost + grid_weights[r][c]
                        if v2 not in mins or next_cost < mins[v2]:
                            mins[v2] = next_cost
                            heapq.heappush(queue, (next_cost, v2, path))
        return []

    def frame_reader(self):
        """Ultra-fast frame grabber with automatic fallback diagnostics"""
        target = self.camera_url
        print(f"🔍 [CAMERA {self.camera_id}] Linking to source: {target}...")
        
        try:
            if target == 0: 
                cap = cv2.VideoCapture(target, cv2.CAP_DSHOW)
                if not cap.isOpened():
                    cap = cv2.VideoCapture(target, cv2.CAP_MSMF)
            else: 
                # IP Camera optimization
                cap = cv2.VideoCapture(target)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1) # Reduce latency
        except Exception as e:
            print(f"❌ [CAMERA {self.camera_id}] Connection error {e}")
            return

        if cap.isOpened():
            print(f"✅ [CAMERA {self.camera_id}] Connected to source")
        else:
            print(f"❌ [CAMERA {self.camera_id}] Failed to open source!")
            return

        while True:
            ret, frame = cap.read()
            if not ret:
                print(f"⚠️ [CAMERA {self.camera_id}] Frame lost. Reconnecting...")
                time.sleep(1)
                cap.release()
                cap = cv2.VideoCapture(target)
                continue
            
            # If frame is too large, downsample immediately to save memory/cpu
            h, w = frame.shape[:2]
            if w > 1280 or h > 1280:
                frame = cv2.resize(frame, (w//2, h//2))

            with self.lock:
                self.latest_frame = frame

    def start_processing(self):
        """High-Accuracy Asynchronous Inference Loop"""
        while True:
            if self.latest_frame is None:
                time.sleep(0.01)
                continue

            raw_frame = self.latest_frame
            ai_frame = cv2.resize(raw_frame, (640, 640))
            
            self.frame_count += 1
            boxes = []
            
            if self.frame_count % 3 == 0:
                results = self.model.predict(ai_frame, classes=[0], conf=0.25, verbose=False, device='cpu', imgsz=640)
                
                person_count = 0
                if results and len(results[0].boxes) > 0:
                    person_count = len(results[0].boxes)
                    for box in results[0].boxes:
                        b = box.xyxy[0].cpu().numpy()
                        boxes.append({'box': [int(b[0]), int(b[1]), int(b[2]), int(b[3])]})
                self.cached_boxes = boxes
            else:
                boxes = self.cached_boxes
                person_count = len(boxes)

            with self.lock:
                display_frame = cv2.resize(raw_frame, (640, 480))
                
                # A. Density Heatmap Overlay
                if self.heatmap_enabled and len(boxes) > 0:
                    try:
                        small_h, small_w = 60, 80
                        heatmap_mask = np.zeros((small_h, small_w), dtype=np.uint8)
                        scale_factor = 0.125
                        for item in boxes:
                            x1, y1, x2, y2 = item['box']
                            cx = int(((x1 + x2) // 2) * scale_factor)
                            cy = int(((y1 + y2) // 2) * scale_factor)
                            cv2.circle(heatmap_mask, (cx, cy), 5, (255), -1)
                        heatmap_blur = cv2.GaussianBlur(heatmap_mask, (15, 15), 0)
                        heatmap_upscaled = cv2.resize(heatmap_blur, (640, 480), interpolation=cv2.INTER_LINEAR)
                        heatmap_color = cv2.applyColorMap(heatmap_upscaled, cv2.COLORMAP_JET)
                        display_frame = cv2.addWeighted(display_frame, 0.6, heatmap_color, 0.4, 0)
                    except: pass

                # B. Bounding Boxes
                for item in boxes:
                    x, y, x2, y2 = item['box']
                    if self.privacy_mode:
                        roi = display_frame[y:y2, x:x2]
                        if roi.size > 0:
                            k_w = (x2 - x) // 3 | 1 
                            k_h = (y2 - y) // 3 | 1
                            roi = cv2.GaussianBlur(roi, (k_w, k_h), 30)
                            display_frame[y:y2, x:x2] = roi
                        cv2.rectangle(display_frame, (x, y), (x2, y2), (200, 200, 200), 1)
                    else:
                        cv2.rectangle(display_frame, (x, y), (x2, y2), (99, 102, 241), 2)

                # C. Dijkstra Evacuation Overlay
                if self.dijkstra_enabled:
                    rows, cols = self.grid_size
                    grid_weights = [[1 for _ in range(cols)] for _ in range(rows)]
                    
                    # Compute weights based on crowd zones
                    # Boxes are in 640x640 space, display_frame is 640x480
                    # We use a 10x10 grid on the 640x480 frame
                    cell_w = 640 // cols
                    cell_h = 480 // rows
                    
                    for item in boxes:
                        bx1, by1, bx2, by2 = item['box']
                        # Map 640x640 box to 640x480 view
                        by1 = int(by1 * (480/640))
                        by2 = int(by2 * (480/640))
                        
                        grid_x = max(0, min(cols-1, ((bx1 + bx2) // 2) // cell_w))
                        grid_y = max(0, min(rows-1, ((by1 + by2) // 2) // cell_h))
                        grid_weights[grid_y][grid_x] += 20 # High cost for occupied cells
                    
                    path = self.get_dijkstra_path(grid_weights)
                    
                    if path:
                        # Draw Path
                        for i in range(len(path) - 1):
                            pt1 = (path[i][1] * cell_w + cell_w//2, path[i][0] * cell_h + cell_h//2)
                            pt2 = (path[i+1][1] * cell_w + cell_w//2, path[i+1][0] * cell_h + cell_h//2)
                            cv2.line(display_frame, pt1, pt2, (0, 0, 255), 3) # Red path
                        
                        # Highlight Points
                        start_pt = (path[0][1] * cell_w + cell_w//2, path[0][0] * cell_h + cell_h//2)
                        end_pt = (path[-1][1] * cell_w + cell_w//2, path[-1][0] * cell_h + cell_h//2)
                        cv2.circle(display_frame, start_pt, 10, (10, 185, 129), -1) # Green Start
                        cv2.circle(display_frame, end_pt, 10, (239, 68, 68), -1) # Red Exit
                        cv2.putText(display_frame, "START", (start_pt[0]+15, start_pt[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (10, 185, 129), 2)
                        cv2.putText(display_frame, "EXIT", (end_pt[0]+15, end_pt[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (239, 68, 68), 2)
                
                self.annotated_frame = display_frame
                self.current_count = person_count
                
                if person_count < self.safe_limit: self.status = "SAFE"
                elif person_count < self.warning_limit: self.status = "WARNING"
                else: 
                    self.status = "DANGER"
                    self.trigger_danger_actions(display_frame)
                    # Verbose logging to confirm it reached here
                    if self.frame_count % 30 == 0:
                        print(f"🚩 [CAM {self.camera_id}] DANGER state confirmed. Count: {person_count}")
                    self.trigger_missed_call()

            time.sleep(0.001)

    def trigger_danger_actions(self, frame):
        current_time = time.time()
        if not hasattr(self, 'last_snapshot_time'): self.last_snapshot_time = 0
            
        if self.status == "DANGER" and (current_time - self.last_snapshot_time) > 5:
            self.last_snapshot_time = current_time
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"danger_snapshot_cam{self.camera_id}_{timestamp}.jpg"
            filepath = os.path.join(self.evidence_dir, filename)
            cv2.imwrite(filepath, frame)
        
        if self.alerts_enabled and (current_time - self.last_alert_time) > self.alert_cooldown:
            self.last_alert_time = current_time
            print(f"🚨 [CAM {self.camera_id}] SYSTEM ALERT: Maximum crowd capacity exceeded!")

    def trigger_missed_call(self):
        """Trigger a missed call alert via Twilio"""
        current_time = time.time()
        # Debugging print
        if not self.admin_mobile:
            # Only print every 60 seconds to avoid spam
            if int(current_time) % 60 == 0:
                print("⚠️ [DEBUG] No admin mobile number set.", flush=True)
            return

        if (current_time - self.last_call_time) < self.call_cooldown:
            return

        self.last_call_time = current_time
        print(f"📞 [SYSTEM] Attempting missed call alert to {self.admin_mobile} using from: {TWILIO_FROM_NUMBER}...", flush=True)

        def make_call():
            try:
                from twilio.rest import Client
                client = Client(TWILIO_SID, TWILIO_AUTH_TOKEN)
                # Define the voice message using TwiML (with a small pause)
                twiml_msg = '<Response><Pause length="1"/><Say>Attention. Overcrowding has been detected in the monitored area. Please take immediate action.</Say></Response>'
                
                call = client.calls.create(
                    twiml=twiml_msg,
                    to=self.admin_mobile,
                    from_=TWILIO_FROM_NUMBER,
                    timeout=30 
                )
                print(f"✅ [VOICE ALERT] Initiated. SID: {call.sid}", flush=True)
            except Exception as e:
                import traceback
                print(f"❌ [TWILIO ERROR] {str(e)}", flush=True)
                if hasattr(e, 'code'):
                    print(f"   Error Code: {e.code}", flush=True)
                if hasattr(e, 'msg'):
                    print(f"   Message: {e.msg}", flush=True)

        threading.Thread(target=make_call, daemon=True).start()

analyzers = {}

def generate_frames(cam_id):
    start_time = time.time()
    timeout = 10  # Seconds to wait for first frame
    
    while True:
        analyzer = analyzers.get(cam_id)
        if not analyzer: break
        
        with analyzer.lock:
            if analyzer.annotated_frame is None:
                # If we've waited too long for the first frame, exit to stop the "loading" state
                if time.time() - start_time > timeout:
                    print(f"⚠️ [SYSTEM] Video feed timeout for Camera {cam_id}")
                    break
                time.sleep(0.5)
                continue
            
            (flag, encodedImage) = cv2.imencode(".jpg", analyzer.annotated_frame)
            if not flag:
                time.sleep(0.01)
                continue
        
        yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + bytearray(encodedImage) + b'\r\n')
        # Reset start_time once we have frames flowing
        start_time = time.time()

@app.route("/video_feed")
def video_feed_default():
    return Response(generate_frames("0"), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route("/video_feed/<cam_id>")
def video_feed(cam_id):
    return Response(generate_frames(cam_id), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route("/crowd-data")
def crowd_data_default():
    return crowd_data("0")

@app.route("/crowd-data/<cam_id>")
def crowd_data(cam_id):
    analyzer = analyzers.get(cam_id)
    if not analyzer: return jsonify({"error": "Camera not found"}), 404
    with analyzer.lock:
        return jsonify({
            "cam_id": cam_id,
            "cam_name": CAMERAS[cam_id]["name"],
            "crowd_count": analyzer.current_count,
            "status": analyzer.status,
            "timestamp": time.strftime("%H:%M:%S"),
            "admin_mobile": analyzer.admin_mobile,
            "safe_limit": analyzer.safe_limit,
            "warning_limit": analyzer.warning_limit
        })

@app.route("/debug-status")
def debug_status():
    status = {}
    for cam_id, analyzer in analyzers.items():
        with analyzer.lock:
            status[cam_id] = {
                "has_latest_frame": analyzer.latest_frame is not None,
                "latest_frame_shape": str(analyzer.latest_frame.shape) if analyzer.latest_frame is not None else None,
                "has_annotated_frame": analyzer.annotated_frame is not None,
                "annotated_frame_shape": str(analyzer.annotated_frame.shape) if analyzer.annotated_frame is not None else None,
                "current_count": analyzer.current_count
            }
    return jsonify(status)

@app.route("/cameras")

def list_cameras():
    return jsonify({"cameras": [{"id": k, "name": v["name"]} for k, v in CAMERAS.items()]})

@app.route("/settings", methods=["POST"])
def update_settings():
    data = request.json
    cam_id = data.get("cam_id", "0")
    analyzer = analyzers.get(cam_id)
    if not analyzer: return jsonify({"error": "Camera not found"}), 404
    
    if "heatmap" in data: analyzer.heatmap_enabled = data["heatmap"]
    if "privacy" in data: analyzer.privacy_mode = data["privacy"]
    if "alerts" in data: analyzer.alerts_enabled = data["alerts"]
    if "dijkstra" in data: analyzer.dijkstra_enabled = data["dijkstra"]
    if "safe_limit" in data: analyzer.safe_limit = int(data["safe_limit"])
    if "warning_limit" in data: analyzer.warning_limit = int(data["warning_limit"])
    
    # Persist critical settings
    current_settings = load_settings()
    if "admin_mobile" in data:
        analyzer.admin_mobile = data["admin_mobile"]
        current_settings["admin_mobile"] = analyzer.admin_mobile
    
    current_settings["safe_limit"] = analyzer.safe_limit
    current_settings["warning_limit"] = analyzer.warning_limit
    save_settings(current_settings)

    return jsonify({"status": "updated"})

@app.route("/test-call")
def test_call():
    cam_id = request.args.get("cam_id", "0")
    analyzer = analyzers.get(cam_id)
    if not analyzer: return jsonify({"status": "error", "message": "Camera not found"}), 404
    
    print(f"🛠️ [TEST] Manual test call triggered for {analyzer.admin_mobile}", flush=True)
    analyzer.last_call_time = 0 # Reset cooldown for test
    analyzer.trigger_missed_call()
    return jsonify({"status": "triggering", "mobile": analyzer.admin_mobile})

@app.route("/evidence-list")
def list_evidence():
    files = [f for f in os.listdir(os.path.join(os.path.dirname(__file__), "evidence")) if f.startswith("danger_snapshot_") and f.endswith(".jpg")]
    files.sort(reverse=True)
    return jsonify({"evidence": files[:12]})

@app.route("/evidence/<path:filename>")
def get_evidence(filename):
    return send_from_directory(os.path.join(os.path.dirname(__file__), "evidence"), filename)

@app.route("/delete-evidence", methods=["POST"])
def delete_evidence():
    data = request.json
    filename = data.get("filename")
    if not filename: return jsonify({"status": "error"}), 400
    filepath = os.path.join(os.path.dirname(__file__), "evidence", filename)
    if os.path.exists(filepath):
        os.remove(filepath)
        return jsonify({"status": "deleted"})
    return jsonify({"status": "error"}), 404

@app.route("/delete-all-evidence")
def delete_all_evidence():
    confirm = request.args.get("confirm")
    if confirm != "true":
        return jsonify({"status": "error", "message": "Confirmation required"}), 400
        
    evidence_dir = os.path.join(os.path.dirname(__file__), "evidence")
    files = [f for f in os.listdir(evidence_dir) if f.startswith("danger_snapshot_") and f.endswith(".jpg")]
    
    deleted_count = 0
    for file in files:
        try:
            os.remove(os.path.join(evidence_dir, file))
            deleted_count += 1
        except Exception as e:
            print(f"Error deleting {file}: {e}")
            
    return jsonify({"status": "success", "deleted_count": deleted_count})

if __name__ == "__main__":
    for cam_id, config in CAMERAS.items():
        analyzer = CrowdAnalyzer(cam_id, config["url"])
        analyzers[cam_id] = analyzer
        threading.Thread(target=analyzer.frame_reader, daemon=True).start()
        threading.Thread(target=analyzer.start_processing, daemon=True).start()
    
    print("🚀 [SYSTEM] Multi-Camera AI Core Online.")
    app.run(host="0.0.0.0", port=8001, threaded=True)
