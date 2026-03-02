import cv2
import requests
import os

url = "http://192.168.137.37:8080/video"
output_file = "debug_phone_frame.jpg"

def capture_debug_frame():
    print(f"Connecting to {url}...")
    cap = cv2.VideoCapture(url)
    if not cap.isOpened():
        print("Failed to open stream")
        return

    ret, frame = cap.read()
    if ret:
        cv2.imwrite(output_file, frame)
        print(f"Saved frame to {output_file}. Size: {frame.shape}")
    else:
        print("Failed to read frame")
    cap.release()

if __name__ == "__main__":
    capture_debug_frame()
