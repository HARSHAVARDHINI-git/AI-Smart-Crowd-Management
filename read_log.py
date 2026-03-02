import os

log_path = r"c:\Users\ThiruKumaran\Desktop\thiru\CrowdAlertSystem\backend\app_log.txt"

def read_log():
    if not os.path.exists(log_path):
        print("Log file not found.")
        return
    
    try:
        # Try different encodings
        for enc in ['utf-16-le', 'utf-8', 'latin-1']:
            try:
                with open(log_path, 'r', encoding=enc) as f:
                    content = f.read()
                    if content:
                        print(f"--- LOG CONTENT ({enc}) ---")
                        print(content)
                        return
            except:
                continue
        print("Could not read log file with known encodings.")
    except Exception as e:
        print(f"Error reading log: {e}")

if __name__ == "__main__":
    read_log()
