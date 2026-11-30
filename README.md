# ProcessGuard — Intelligent Process & Resource Manager

**ProcessGuard** is an advanced desktop operating system monitoring and management dashboard designed to provide deep observability, permission-aware control, and automated anomaly detection over background system processes.

---

## 🚀 Core Features

1. **📊 Real-Time Resource Monitoring**:
   - Continuous live telemetry for CPU, RAM, Disk I/O (Read/Write KB/s), and Network throughput (Upload/Download KB/s).
   - Real-time gauge progress bars and live status cards.

2. **🔍 Process Tree Visualization**:
   - Parent-child process hierarchical mapping.
   - Trace parent spawns, daemon workers, and child process trees with per-process CPU & Memory metrics.

3. **⚙️ Process Priority Management**:
   - Dynamically reassign process priority levels on Windows (`Idle`, `Below Normal`, `Normal`, `Above Normal`, `High`, `Realtime`).

4. **⏸️ Process Lifecycle Control**:
   - Graceful termination (`SIGTERM`).
   - Hard force termination (`SIGKILL`).
   - Process suspension / pause (`SIGSTOP` / `suspend`).
   - Process resumption (`SIGCONT` / `resume`).

5. **🧵 Thread-Level Monitoring**:
   - Deep inspection into active kernel and user-space threads for any targeted process.
   - Shows user CPU time, kernel/system CPU time, and thread identifiers (TIDs).

6. **💾 Memory & Resource Breakdown**:
   - Track Resident Set Size (RSS in MB) and RAM percentage per process.

7. **📁 Comprehensive File & Activity Logging**:
   - All management actions (suspend, terminate, priority change, privilege warnings) and detected anomalies are written to `logs/activity.log`.

8. **🚨 Configurable Resource Threshold Alerts**:
   - Interactive sliders to set CPU and RAM system threshold alerts (e.g., alert when usage exceeds 85%).

9. **📈 Historical Resource-Usage Graphs**:
   - Embedded dynamic dark-themed Matplotlib multi-panel charts showing rolling history buffers for:
     - CPU Usage (%)
     - RAM Usage (%)
     - Disk Read & Write throughput
     - Network Upload & Download throughput

10. **🔐 Permission-Aware Process Actions**:
    - Gracefully catches access denied exceptions (`psutil.AccessDenied`) on protected system or elevated processes, warning users clearly when administrator privileges are required.

11. **🧠 Intelligent Anomaly Detection**:
    - Rolling window statistical analysis for processes.
    - Flags suspicious behavior such as sudden CPU surges (e.g. 4–5× above recent baseline) or critical spikes.

---

## 🛠️ Project Structure

```
ProcessGuard/
├── main.py               # Application entry point (GUI launcher & CLI fallback)
├── gui.py                # CustomTkinter & Matplotlib desktop dashboard
├── process_manager.py    # Core monitoring engine, anomaly detector & process controller
├── requirements.txt      # Project dependencies
├── README.md             # Documentation & Guide
└── logs/
    └── activity.log      # Persistent audit log
```

---

## 💻 Installation & Usage

### 1. Requirements
Ensure Python 3.10+ is installed:
```powershell
pip install -r requirements.txt
```

### 2. Launch the Desktop GUI Dashboard
```powershell
python main.py
```

### 3. Run in Headless CLI Monitor Mode
```powershell
python main.py --cli
```

### 4. Direct Command-Line Process Actions
- **Pause process**: `python main.py --pause <PID>`
- **Resume process**: `python main.py --resume <PID>`
- **Terminate process**: `python main.py --terminate <PID>`
- **Force kill process**: `python main.py --kill <PID>`
- **Set Priority**: `python main.py --priority <PID> High`
