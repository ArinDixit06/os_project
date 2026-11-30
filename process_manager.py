"""
ProcessGuard - Intelligent Process & Resource Manager
Core monitoring backend, anomaly detection, audit logger, and process control logic.
"""

import os
import sys
import time
import logging
from datetime import datetime
from collections import deque, defaultdict
import threading
import psutil

# Setup process activity logger
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "activity.log")

logger = logging.getLogger("ProcessGuard")
logger.setLevel(logging.INFO)
file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
file_handler.setFormatter(formatter)
if not logger.handlers:
    logger.addHandler(file_handler)


def log_activity(action: str, pid: int, name: str, details: str = "", level: str = "INFO"):
    msg = f"ACTION={action} | PID={pid} | NAME={name} | DETAILS={details}"
    if level == "WARNING":
        logger.warning(msg)
    elif level == "ERROR":
        logger.error(msg)
    else:
        logger.info(msg)


class AnomalyDetector:
    """
    Tracks rolling resource metrics per process to flag sudden CPU spikes (e.g., 5x above baseline)
    and rapid memory allocations.
    """
    def __init__(self, window_size: int = 15, multiplier_threshold: float = 4.0, min_baseline_cpu: float = 3.0):
        self.window_size = window_size
        self.multiplier_threshold = multiplier_threshold
        self.min_baseline_cpu = min_baseline_cpu
        self.history = defaultdict(lambda: deque(maxlen=window_size))
        self.alerts = deque(maxlen=100)

    def check_process(self, pid: int, name: str, current_cpu: float, current_mem_mb: float):
        hist = self.history[pid]
        alert = None

        if len(hist) >= 4:
            avg_cpu = sum(h[0] for h in hist) / len(hist)
            # Check for sudden multiplier spike when CPU is significant
            if current_cpu >= 15.0 and avg_cpu >= self.min_baseline_cpu:
                ratio = current_cpu / avg_cpu
                if ratio >= self.multiplier_threshold:
                    alert = {
                        "timestamp": datetime.now().strftime("%H:%M:%S"),
                        "pid": pid,
                        "name": name,
                        "type": "CPU_SPIKE",
                        "message": f"PID {pid} ({name}) CPU surged to {current_cpu:.1f}% ({ratio:.1f}x baseline {avg_cpu:.1f}%)"
                    }
            elif current_cpu > 85.0 and avg_cpu < 25.0:
                alert = {
                    "timestamp": datetime.now().strftime("%H:%M:%S"),
                    "pid": pid,
                    "name": name,
                    "type": "CPU_SURGE",
                    "message": f"PID {pid} ({name}) spiked to critical {current_cpu:.1f}% from low baseline ({avg_cpu:.1f}%)"
                }

        hist.append((current_cpu, current_mem_mb))
        if alert:
            self.alerts.append(alert)
            log_activity("ANOMALY_DETECTED", pid, name, alert["message"], level="WARNING")
        return alert

    def cleanup_dead_pids(self, active_pids: set):
        tracked = list(self.history.keys())
        for pid in tracked:
            if pid not in active_pids:
                del self.history[pid]


class SystemMonitor:
    """
    Collects system-wide stats and per-process details.
    Maintains rolling history buffers for real-time graphs.
    """
    def __init__(self, history_len: int = 60):
        self.history_len = history_len
        self.cpu_history = deque(maxlen=history_len)
        self.ram_history = deque(maxlen=history_len)
        self.disk_read_history = deque(maxlen=history_len)
        self.disk_write_history = deque(maxlen=history_len)
        self.net_sent_history = deque(maxlen=history_len)
        self.net_recv_history = deque(maxlen=history_len)

        # Baseline disk & network counters
        self.last_disk_io = psutil.disk_io_counters()
        self.last_net_io = psutil.net_io_counters()
        self.last_time = time.time()

        self.anomaly_detector = AnomalyDetector()
        self.alerts_list = deque(maxlen=100)

        # Configurable alert thresholds
        self.cpu_threshold = 85.0
        self.ram_threshold = 85.0

    def sample_system_metrics(self):
        now = time.time()
        dt = max(now - self.last_time, 0.1)
        self.last_time = now

        # CPU & RAM
        cpu_pct = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()
        mem_pct = mem.percent

        self.cpu_history.append(cpu_pct)
        self.ram_history.append(mem_pct)

        # Disk I/O rate (KB/s)
        current_disk = psutil.disk_io_counters()
        read_speed_kb = 0.0
        write_speed_kb = 0.0
        if current_disk and self.last_disk_io:
            read_speed_kb = (current_disk.read_bytes - self.last_disk_io.read_bytes) / (1024.0 * dt)
            write_speed_kb = (current_disk.write_bytes - self.last_disk_io.write_bytes) / (1024.0 * dt)
        self.last_disk_io = current_disk
        self.disk_read_history.append(max(0.0, read_speed_kb))
        self.disk_write_history.append(max(0.0, write_speed_kb))

        # Network I/O rate (KB/s)
        current_net = psutil.net_io_counters()
        sent_speed_kb = 0.0
        recv_speed_kb = 0.0
        if current_net and self.last_net_io:
            sent_speed_kb = (current_net.bytes_sent - self.last_net_io.bytes_sent) / (1024.0 * dt)
            recv_speed_kb = (current_net.bytes_recv - self.last_net_io.bytes_recv) / (1024.0 * dt)
        self.last_net_io = current_net
        self.net_sent_history.append(max(0.0, sent_speed_kb))
        self.net_recv_history.append(max(0.0, recv_speed_kb))

        # Threshold breach alerts
        if cpu_pct >= self.cpu_threshold:
            msg = f"System CPU usage exceeded threshold: {cpu_pct:.1f}% >= {self.cpu_threshold}%"
            alert = {"timestamp": datetime.now().strftime("%H:%M:%S"), "pid": 0, "name": "System", "type": "SYSTEM_CPU_LIMIT", "message": msg}
            self.alerts_list.append(alert)
            log_activity("ALERT_SYSTEM_CPU", 0, "System", msg, "WARNING")

        if mem_pct >= self.ram_threshold:
            msg = f"System RAM usage exceeded threshold: {mem_pct:.1f}% >= {self.ram_threshold}%"
            alert = {"timestamp": datetime.now().strftime("%H:%M:%S"), "pid": 0, "name": "System", "type": "SYSTEM_RAM_LIMIT", "message": msg}
            self.alerts_list.append(alert)
            log_activity("ALERT_SYSTEM_RAM", 0, "System", msg, "WARNING")

        return {
            "cpu_percent": cpu_pct,
            "ram_percent": mem_pct,
            "ram_used_gb": mem.used / (1024**3),
            "ram_total_gb": mem.total / (1024**3),
            "disk_read_kb": read_speed_kb,
            "disk_write_kb": write_speed_kb,
            "net_sent_kb": sent_speed_kb,
            "net_recv_kb": recv_speed_kb,
        }

    def fetch_all_processes(self):
        """
        Retrieves a snapshot of all active processes with detailed resource metrics.
        """
        procs = []
        active_pids = set()

        for p in psutil.process_iter(['pid', 'ppid', 'name', 'status', 'num_threads', 'username', 'create_time']):
            try:
                info = p.info
                pid = info['pid']
                active_pids.add(pid)

                # CPU & Memory
                cpu_p = p.cpu_percent(interval=None)
                mem_info = p.memory_info()
                mem_rss_mb = mem_info.rss / (1024 * 1024)
                mem_pct = p.memory_percent()

                # Priority class / nice
                try:
                    prio = p.nice()
                except Exception:
                    prio = "N/A"

                proc_data = {
                    "pid": pid,
                    "ppid": info.get('ppid', 0),
                    "name": info.get('name') or "Unknown",
                    "status": info.get('status') or "unknown",
                    "cpu_percent": cpu_p,
                    "memory_mb": mem_rss_mb,
                    "memory_percent": mem_pct,
                    "num_threads": info.get('num_threads') or 0,
                    "user": info.get('username') or "System",
                    "nice": prio,
                }
                procs.append(proc_data)

                # Check anomaly
                anomaly = self.anomaly_detector.check_process(pid, proc_data['name'], cpu_p, mem_rss_mb)
                if anomaly:
                    self.alerts_list.append(anomaly)

            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
            except Exception:
                continue

        self.anomaly_detector.cleanup_dead_pids(active_pids)
        return procs

    def get_process_threads(self, pid: int):
        """
        Fetches thread details for a specific process.
        """
        try:
            p = psutil.Process(pid)
            threads = p.threads()
            result = []
            for t in threads:
                result.append({
                    "thread_id": t.id,
                    "user_time": f"{t.user_time:.2f}s",
                    "system_time": f"{t.system_time:.2f}s",
                    "total_time": f"{(t.user_time + t.system_time):.2f}s"
                })
            return result
        except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
            return [{"error": str(e)}]

    def get_process_children(self, pid: int):
        try:
            p = psutil.Process(pid)
            children = p.children(recursive=True)
            return [{"pid": c.pid, "name": c.name()} for c in children]
        except Exception:
            return []


class ProcessController:
    """
    Handles permission-aware process lifecycle actions:
    Terminate, Kill, Suspend (Pause), Resume, and Priority management.
    """

    @staticmethod
    def terminate_process(pid: int) -> tuple[bool, str]:
        try:
            p = psutil.Process(pid)
            name = p.name()
            p.terminate()
            log_activity("TERMINATE", pid, name, "Process gracefully terminated")
            return True, f"Process {name} (PID: {pid}) terminated successfully."
        except psutil.AccessDenied:
            log_activity("TERMINATE_FAILED", pid, "N/A", "Access Denied (Permission error)", "ERROR")
            return False, f"Permission Denied: Run ProcessGuard as Administrator to manage PID {pid}."
        except psutil.NoSuchProcess:
            return False, f"Process with PID {pid} no longer exists."
        except Exception as e:
            return False, f"Failed to terminate PID {pid}: {str(e)}"

    @staticmethod
    def kill_process(pid: int) -> tuple[bool, str]:
        try:
            p = psutil.Process(pid)
            name = p.name()
            p.kill()
            log_activity("FORCE_KILL", pid, name, "Process forcefully killed")
            return True, f"Process {name} (PID: {pid}) force killed."
        except psutil.AccessDenied:
            log_activity("KILL_FAILED", pid, "N/A", "Access Denied", "ERROR")
            return False, f"Permission Denied: Administrator rights required to kill PID {pid}."
        except psutil.NoSuchProcess:
            return False, f"Process PID {pid} not found."
        except Exception as e:
            return False, f"Error killing PID {pid}: {str(e)}"

    @staticmethod
    def pause_process(pid: int) -> tuple[bool, str]:
        try:
            p = psutil.Process(pid)
            name = p.name()
            p.suspend()
            log_activity("SUSPEND", pid, name, "Process suspended / paused")
            return True, f"Process {name} (PID: {pid}) suspended/paused."
        except psutil.AccessDenied:
            return False, f"Permission Denied: Run as Administrator to suspend PID {pid}."
        except psutil.NoSuchProcess:
            return False, f"Process PID {pid} does not exist."
        except Exception as e:
            return False, f"Failed to suspend PID {pid}: {str(e)}"

    @staticmethod
    def resume_process(pid: int) -> tuple[bool, str]:
        try:
            p = psutil.Process(pid)
            name = p.name()
            p.resume()
            log_activity("RESUME", pid, name, "Process resumed")
            return True, f"Process {name} (PID: {pid}) resumed."
        except psutil.AccessDenied:
            return False, f"Permission Denied: Run as Administrator to resume PID {pid}."
        except psutil.NoSuchProcess:
            return False, f"Process PID {pid} does not exist."
        except Exception as e:
            return False, f"Failed to resume PID {pid}: {str(e)}"

    @staticmethod
    def set_priority(pid: int, priority_name: str) -> tuple[bool, str]:
        """
        Sets process priority.
        Windows classes: IDLE, BELOW_NORMAL, NORMAL, ABOVE_NORMAL, HIGH, REALTIME
        """
        priority_map = {}
        if sys.platform == "win32":
            priority_map = {
                "Idle": psutil.IDLE_PRIORITY_CLASS,
                "Below Normal": psutil.BELOW_NORMAL_PRIORITY_CLASS,
                "Normal": psutil.NORMAL_PRIORITY_CLASS,
                "Above Normal": psutil.ABOVE_NORMAL_PRIORITY_CLASS,
                "High": psutil.HIGH_PRIORITY_CLASS,
                "Realtime": psutil.REALTIME_PRIORITY_CLASS
            }
        else:
            priority_map = {
                "Idle": 19,
                "Below Normal": 10,
                "Normal": 0,
                "Above Normal": -5,
                "High": -10,
                "Realtime": -20
            }

        target_val = priority_map.get(priority_name)
        if target_val is None:
            return False, f"Invalid priority level: {priority_name}"

        try:
            p = psutil.Process(pid)
            name = p.name()
            p.nice(target_val)
            log_activity("SET_PRIORITY", pid, name, f"Priority changed to {priority_name}")
            return True, f"Priority of {name} (PID: {pid}) updated to {priority_name}."
        except psutil.AccessDenied:
            return False, f"Permission Denied: Elevation required to alter priority of PID {pid}."
        except psutil.NoSuchProcess:
            return False, f"Process PID {pid} does not exist."
        except Exception as e:
            return False, f"Could not set priority: {str(e)}"
