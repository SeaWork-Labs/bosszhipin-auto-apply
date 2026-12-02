import subprocess
import time
import socket
import os

def check_port(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    result = s.connect_ex(('127.0.0.1', port))
    s.close()
    return result == 0

def kill_chrome():
    print("Closing Chrome...")
    subprocess.run(['taskkill', '/F', '/IM', 'chrome.exe', '/T'], capture_output=True, timeout=15)
    time.sleep(5)
    result = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq chrome.exe', '/FO', 'CSV', '/NH'], capture_output=True, text=True, timeout=10)
    if 'chrome.exe' in result.stdout:
        subprocess.run(['taskkill', '/F', '/IM', 'chrome.exe', '/T'], capture_output=True, timeout=15)
        time.sleep(5)
    print("Chrome closed")

def wait_for_port(port, timeout=60):
    for i in range(timeout // 2):
        time.sleep(2)
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        result = s.connect_ex(('127.0.0.1', port))
        s.close()
        if result == 0:
            print(f'Port {port} open after {(i+1)*2}s')
            return True
        if i < 5 or i % 5 == 0:
            print(f'Waiting... ({(i+1)*2}s)')
    return False

def start_chrome():
    kill_chrome()
    chrome_path = r'C:\Program Files\Google\Chrome\Application\chrome.exe'
    user_data = r'C:\Users\yuewe\AppData\Local\Google\Chrome\User Data'
    cmd = [
        chrome_path,
        '--remote-debugging-port=9223',
        '--remote-allow-origins=*',
        f'--user-data-dir={user_data}',
        '--profile-directory=Default',
        '--no-first-run',
        '--no-default-browser-check',
        '--start-maximized'
    ]
    print("Starting Chrome with CDP...")
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    print(f'Chrome PID: {proc.pid}')
    if wait_for_port(9223, 60):
        print('CDP ready!')
        return True
    else:
        print('Failed')
        return False

if __name__ == "__main__":
    start_chrome()
