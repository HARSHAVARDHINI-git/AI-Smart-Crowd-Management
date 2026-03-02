import cv2

def check_cameras():
    print("Checking available camera indices...")
    available_cameras = []
    for i in range(5):  # Check indices 0 to 4
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret:
                print(f"Found functional camera at index {i}")
                available_cameras.append(i)
            cap.release()
    
    if not available_cameras:
        print("No functional cameras found.")
    return available_cameras

if __name__ == "__main__":
    check_cameras()
