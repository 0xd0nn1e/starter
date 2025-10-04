import subprocess
import time
import psutil
import os
import signal

# === CONFIGURATION ===
GUNICORN_CMD = ["gunicorn", "-w", "1", "-b", "127.0.0.1:5000", "listener:app"]
AUTOMATION_CMD = ["python3", "automation.py"]
CHROMIUM_CMD = [
    "chromium-browser",
    "--disable-gpu",
    "--disable-software-rasterizer",
    "--no-sandbox"
]

MEMORY_THRESHOLD_MB = 3072     # Restart if Chromium > 3 GB RAM
CPU_THRESHOLD_PERCENT = 90     # Restart if total CPU > 90 %
CHECK_INTERVAL = 10            # Check every 10 seconds
CHROMIUM_MOVE_CMD = ["wmctrl", "-r", "Chromium", "-e", "0,960,0,960,1080"]  # right half of 1920×1080

# === UTILITIES ===
def kill_process_by_name(name):
    """Force kill all processes matching the given name."""
    for proc in psutil.process_iter(['pid', 'name']):
        if name.lower() in proc.info['name'].lower():
            try:
                os.kill(proc.info['pid'], signal.SIGKILL)
            except Exception:
                pass

def start_process(cmd):
    """Start a subprocess quietly."""
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def is_running(proc):
    return proc and proc.poll() is None

def get_chromium_memory_mb():
    """Return total RAM used by Chromium processes in MB."""
    total = 0
    for proc in psutil.process_iter(['name', 'memory_info']):
        if 'chromium' in proc.info['name'].lower():
            total += proc.info['memory_info'].rss / (1024 * 1024)
    return total

def move_chromium_window():
    """Reposition Chromium window (requires wmctrl)."""
    try:
        subprocess.run(CHROMIUM_MOVE_CMD)
        print("🪟 Chromium window moved to right half of the screen.")
    except FileNotFoundError:
        print("⚠️ wmctrl not installed. Run: sudo apt install wmctrl")

# === MAIN SUPERVISOR LOOP ===
def main():
    print("🚀 Launching Gunicorn, automation script, and Chromium...")
    gunicorn_proc = start_process(GUNICORN_CMD)
    automation_proc = start_process(AUTOMATION_CMD)
    chromium_proc = start_process(CHROMIUM_CMD)
    time.sleep(5)
    move_chromium_window()

    while True:
        mem = get_chromium_memory_mb()
        cpu = psutil.cpu_percent(interval=1)

        print(f"📊 Chromium RAM: {mem:.1f} MB | CPU: {cpu:.1f}%")

        # Trigger restart if thresholds exceeded
        if mem > MEMORY_THRESHOLD_MB or cpu > CPU_THRESHOLD_PERCENT:
            print("⚠️ Limit exceeded — restarting processes...")

            # Stop backend
            for p in [gunicorn_proc, automation_proc]:
                if is_running(p):
                    p.terminate()

            time.sleep(2)
            kill_process_by_name("chromium")

            # Reopen Chromium and reposition
            chromium_proc = start_process(CHROMIUM_CMD)
            time.sleep(10)
            move_chromium_window()

            # Restart backend
            gunicorn_proc = start_process(GUNICORN_CMD)
            automation_proc = start_process(AUTOMATION_CMD)

            print("✅ Restart complete.\n")

        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()
