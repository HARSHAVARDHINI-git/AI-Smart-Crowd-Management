import cv2
import requests
import time

url = "http://192.168.137.37:8080/video"

def test_connection():
    print(f"Testing connection to {url}...")
    try:
        # First try a simple ping/request to see if the server is up
        start = time.time()
        response = requests.get(url, timeout=2, stream=True)
        print(f"HTTP Status: {response.status_code}")
        if response.status_code == 200:
            print("Server is responding. Attempting to open video stream...")
            cap = cv2.VideoCapture(url)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret:
                    print("✅ SUCCESS: Successfully captured a frame from the phone camera.")
                else:
                    print("❌ ERROR: Connected but failed to read a frame.")
                cap.release()
            else:
                print("❌ ERROR: OpenCV failed to open the stream.")
    except Exception as e:
        print(f"❌ ERROR: Connection failed. {e}")

if __name__ == "__main__":
    test_connection()
