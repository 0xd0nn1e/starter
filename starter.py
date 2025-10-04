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
    "--no-sandbox",
    "--restore-last-session"  # reopen tabs
]

MEMORY_THRESHOLD_MB = 3072      # Restart if Chromium > 3 GB RAM
CPU_THRESHOLD_PERCENT = 90      # Restart if total CPU > 90 %
CHECK_INTERVAL = 10             # Check every 10 seconds
CHROMIUM_MOVE_CMD = ["wmctrl", "-r", "Chromium", "-e", "0,960,0,960,1080"]
HANG_IDLE_SECONDS = 60          # Restart if Chromium idle for 60s (0% CPU)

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
    """Check if a subprocess is still alive."""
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

def restart_all():
    """Restart Chromium, Gunicorn, and automation.py"""
    global gunicorn_proc, automation_proc, chromium_proc
    print("🔄 Restarting all processes...")

    # Stop backend
    for p in [gunicorn_proc, automation_proc]:
        if is_running(p):
            p.terminate()

    time.sleep(2)
    kill_process_by_name("chromium")

    # Reopen Chromium
    chromium_proc = start_process(CHROMIUM_CMD)
    # time.sleep(10)
    # move_chromium_window()

    # Restart backend
    gunicorn_proc = start_process(GUNICORN_CMD)
    automation_proc = start_process(AUTOMATION_CMD)

    print("✅ Restart complete.\n")

# === MAIN SUPERVISOR LOOP ===
def main():
    global gunicorn_proc, automation_proc, chromium_proc
    print("🚀 Launching Gunicorn, automation script, and Chromium...")
    gunicorn_proc = start_process(GUNICORN_CMD)
    automation_proc = start_process(AUTOMATION_CMD)
    chromium_proc = start_process(CHROMIUM_CMD)
    # time.sleep(5)
    # move_chromium_window()

    last_chromium_active = time.time()

    while True:
        mem = get_chromium_memory_mb()
        cpu = psutil.cpu_percent(interval=1)

        print(f"📊 Chromium RAM: {mem:.1f} MB | CPU: {cpu:.1f}%")

        # Chromium crashed
        if not is_running(chromium_proc):
            print("⚠️ Chromium crashed — restarting...")
            chromium_proc = start_process(CHROMIUM_CMD)
            # time.sleep(10)
            # move_chromium_window()
            last_chromium_active = time.time()
            continue

        # Chromium hang detection (0% CPU for too long)
        if cpu < 1.0:
            if time.time() - last_chromium_active > HANG_IDLE_SECONDS:
                print("⚠️ Chromium appears hung (0% CPU for too long) — restarting...")
                restart_all()
                last_chromium_active = time.time()
                continue
        else:
            last_chromium_active = time.time()

        # Threshold-based restart
        if mem > MEMORY_THRESHOLD_MB: # or cpu > CPU_THRESHOLD_PERCENT:
            print("⚠️ Resource limit exceeded — restarting processes...")
            restart_all()
            last_chromium_active = time.time()

        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    main()
