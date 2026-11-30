"""
ProcessGuard - UI Application
A modern, dark-themed desktop operating system monitoring and management dashboard.
Built using CustomTkinter and Matplotlib.
"""

import sys
import os
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import time

try:
    import customtkinter as ctk
except ImportError:
    ctk = None

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from process_manager import SystemMonitor, ProcessController, LOG_FILE


class ProcessGuardApp(ctk.CTk if ctk else tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("ProcessGuard — Intelligent Process & Resource Manager")
        self.geometry("1240x820")
        self.minsize(1050, 700)

        # Style configuration
        if ctk:
            ctk.set_appearance_mode("dark")
            ctk.set_default_color_theme("blue")

        self.monitor = SystemMonitor(history_len=60)
        self.selected_pid = None
        self.is_running = True

        # Search and sorting filters
        self.filter_text = ""
        self.sort_col = "cpu_percent"
        self.sort_reverse = True

        self.setup_ui()
        self.start_background_workers()

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def setup_ui(self):
        # Main layout: Left navigation/stats panel & Right tabbed workspace
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # 1. Left Sidebar (Overview Cards & Controls)
        self.sidebar = ctk.CTkFrame(self, width=280, corner_radius=12) if ctk else tk.Frame(self, bg="#1e1e24")
        self.sidebar.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.sidebar.grid_propagate(False)

        # Header Title
        title_label = ctk.CTkLabel(
            self.sidebar,
            text="🛡️ ProcessGuard",
            font=ctk.CTkFont(size=20, weight="bold")
        ) if ctk else tk.Label(self.sidebar, text="🛡️ ProcessGuard", font=("Arial", 16, "bold"), fg="white", bg="#1e1e24")
        title_label.pack(pady=(15, 5), padx=10)

        sub_label = ctk.CTkLabel(
            self.sidebar,
            text="Intelligent OS Manager",
            font=ctk.CTkFont(size=12, slant="italic"),
            text_color="gray"
        ) if ctk else tk.Label(self.sidebar, text="Intelligent OS Manager", fg="gray", bg="#1e1e24")
        sub_label.pack(pady=(0, 15))

        # Real-time Metrics Card
        self.metrics_card = ctk.CTkFrame(self.sidebar, corner_radius=8) if ctk else tk.Frame(self.sidebar, bg="#2a2a32")
        self.metrics_card.pack(fill="x", padx=10, pady=5)

        self.lbl_cpu = ctk.CTkLabel(self.metrics_card, text="CPU: 0.0%", font=ctk.CTkFont(size=13, weight="bold")) if ctk else tk.Label(self.metrics_card, text="CPU: 0.0%", fg="white", bg="#2a2a32")
        self.lbl_cpu.pack(anchor="w", padx=10, pady=(8, 2))

        self.progress_cpu = ctk.CTkProgressBar(self.metrics_card) if ctk else None
        if self.progress_cpu:
            self.progress_cpu.pack(fill="x", padx=10, pady=(0, 8))
            self.progress_cpu.set(0)

        self.lbl_ram = ctk.CTkLabel(self.metrics_card, text="RAM: 0.0% (0 / 0 GB)", font=ctk.CTkFont(size=13, weight="bold")) if ctk else tk.Label(self.metrics_card, text="RAM: 0.0%", fg="white", bg="#2a2a32")
        self.lbl_ram.pack(anchor="w", padx=10, pady=(8, 2))

        self.progress_ram = ctk.CTkProgressBar(self.metrics_card) if ctk else None
        if self.progress_ram:
            self.progress_ram.pack(fill="x", padx=10, pady=(0, 8))
            self.progress_ram.set(0)

        self.lbl_disk = ctk.CTkLabel(self.metrics_card, text="Disk I/O: R 0 KB/s | W 0 KB/s", font=ctk.CTkFont(size=11)) if ctk else tk.Label(self.metrics_card, text="Disk I/O: 0", fg="#ccc", bg="#2a2a32")
        self.lbl_disk.pack(anchor="w", padx=10, pady=4)

        self.lbl_net = ctk.CTkLabel(self.metrics_card, text="Network: ↑ 0 KB/s | ↓ 0 KB/s", font=ctk.CTkFont(size=11)) if ctk else tk.Label(self.metrics_card, text="Net: 0", fg="#ccc", bg="#2a2a32")
        self.lbl_net.pack(anchor="w", padx=10, pady=(4, 10))

        # Alert Threshold Settings Section
        thresh_frame = ctk.CTkFrame(self.sidebar, corner_radius=8) if ctk else tk.Frame(self.sidebar, bg="#2a2a32")
        thresh_frame.pack(fill="x", padx=10, pady=10)

        ctk.CTkLabel(thresh_frame, text="⚙️ Alert Thresholds", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=10, pady=(6, 2))
        
        self.lbl_thresh_cpu = ctk.CTkLabel(thresh_frame, text="CPU Alert: 85%", font=ctk.CTkFont(size=11))
        self.lbl_thresh_cpu.pack(anchor="w", padx=10)
        self.slider_cpu = ctk.CTkSlider(thresh_frame, from_=50, to=100, number_of_steps=10, command=self.on_cpu_slider)
        self.slider_cpu.set(85)
        self.slider_cpu.pack(fill="x", padx=10, pady=(0, 8))

        self.lbl_thresh_ram = ctk.CTkLabel(thresh_frame, text="RAM Alert: 85%", font=ctk.CTkFont(size=11))
        self.lbl_thresh_ram.pack(anchor="w", padx=10)
        self.slider_ram = ctk.CTkSlider(thresh_frame, from_=50, to=100, number_of_steps=10, command=self.on_ram_slider)
        self.slider_ram.set(85)
        self.slider_ram.pack(fill="x", padx=10, pady=(0, 8))

        # Quick Process Action Box
        action_frame = ctk.CTkFrame(self.sidebar, corner_radius=8) if ctk else tk.Frame(self.sidebar, bg="#2a2a32")
        action_frame.pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(action_frame, text="Selected Process Action", font=ctk.CTkFont(size=12, weight="bold")).pack(pady=4)
        self.lbl_selected_info = ctk.CTkLabel(action_frame, text="No process selected", text_color="#a0a0a0", font=ctk.CTkFont(size=11))
        self.lbl_selected_info.pack(pady=2)

        btn_row1 = ctk.CTkFrame(action_frame, fg_color="transparent")
        btn_row1.pack(fill="x", padx=5, pady=3)
        self.btn_pause = ctk.CTkButton(btn_row1, text="⏸️ Pause", width=115, height=28, fg_color="#d97706", hover_color="#b45309", command=self.action_pause)
        self.btn_pause.pack(side="left", padx=3)
        self.btn_resume = ctk.CTkButton(btn_row1, text="▶️ Resume", width=115, height=28, fg_color="#059669", hover_color="#047857", command=self.action_resume)
        self.btn_resume.pack(side="right", padx=3)

        btn_row2 = ctk.CTkFrame(action_frame, fg_color="transparent")
        btn_row2.pack(fill="x", padx=5, pady=3)
        self.btn_term = ctk.CTkButton(btn_row2, text="⏹️ Terminate", width=115, height=28, fg_color="#dc2626", hover_color="#b91c1c", command=self.action_terminate)
        self.btn_term.pack(side="left", padx=3)
        self.btn_kill = ctk.CTkButton(btn_row2, text="⚡ Force Kill", width=115, height=28, fg_color="#7f1d1d", hover_color="#450a0a", command=self.action_kill)
        self.btn_kill.pack(side="right", padx=3)

        # Priority Selection
        self.prio_var = tk.StringVar(value="Normal")
        self.prio_menu = ctk.CTkOptionMenu(
            action_frame,
            values=["Idle", "Below Normal", "Normal", "Above Normal", "High", "Realtime"],
            variable=self.prio_var,
            command=self.action_change_priority
        )
        self.prio_menu.pack(fill="x", padx=8, pady=(6, 8))

        # 2. Main Right Tabs (Processes, Tree View, Historical Graphs, Anomaly & Alerts, Logs)
        self.tabview = ctk.CTkTabview(self, corner_radius=12)
        self.tabview.grid(row=0, column=1, sticky="nsew", padx=(0, 10), pady=10)

        self.tab_procs = self.tabview.add("📊 Processes")
        self.tab_tree = self.tabview.add("🔍 Process Tree")
        self.tab_graphs = self.tabview.add("📈 Resource Graphs")
        self.tab_threads = self.tabview.add("🧵 Thread Monitor")
        self.tab_alerts = self.tabview.add("🚨 Alerts & Anomalies")
        self.tab_logs = self.tabview.add("📁 Audit Logs")

        self.build_processes_tab()
        self.build_tree_tab()
        self.build_graphs_tab()
        self.build_threads_tab()
        self.build_alerts_tab()
        self.build_logs_tab()

    def build_processes_tab(self):
        # Search & Filter bar
        top_bar = ctk.CTkFrame(self.tab_procs, height=45, fg_color="transparent")
        top_bar.pack(fill="x", padx=5, pady=(2, 6))

        search_lbl = ctk.CTkLabel(top_bar, text="Filter:", font=ctk.CTkFont(size=12, weight="bold"))
        search_lbl.pack(side="left", padx=(5, 5))

        self.search_entry = ctk.CTkEntry(top_bar, placeholder_text="Search process name or PID...", width=260)
        self.search_entry.pack(side="left", padx=5)
        self.search_entry.bind("<KeyRelease>", self.on_search_change)

        refresh_btn = ctk.CTkButton(top_bar, text="🔄 Refresh Now", width=100, command=self.refresh_process_table)
        refresh_btn.pack(side="right", padx=5)

        self.lbl_proc_count = ctk.CTkLabel(top_bar, text="Total Processes: 0", font=ctk.CTkFont(size=12))
        self.lbl_proc_count.pack(side="right", padx=15)

        # Treeview for table
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#18181b", foreground="#f4f4f5", fieldbackground="#18181b", rowheight=26, bordercolor="#27272a")
        style.map("Treeview", background=[('selected', '#2563eb')], foreground=[('selected', '#ffffff')])
        style.configure("Treeview.Heading", background="#27272a", foreground="#f4f4f5", font=('Arial', 10, 'bold'))

        columns = ("pid", "name", "cpu", "mem_mb", "mem_pct", "threads", "status", "nice", "user")
        self.proc_tree = ttk.Treeview(self.tab_procs, columns=columns, show="headings", selectmode="browse")

        headers = {
            "pid": ("PID", 70),
            "name": ("Process Name", 200),
            "cpu": ("CPU %", 80),
            "mem_mb": ("Memory (MB)", 110),
            "mem_pct": ("RAM %", 75),
            "threads": ("Threads", 75),
            "status": ("Status", 95),
            "nice": ("Priority", 100),
            "user": ("User", 140),
        }

        for col, (text, width) in headers.items():
            self.proc_tree.heading(col, text=text, command=lambda c=col: self.on_sort_column(c))
            self.proc_tree.column(col, width=width, anchor="w" if col in ("name", "user") else "center")

        tree_scroll = ttk.Scrollbar(self.tab_procs, orient="vertical", command=self.proc_tree.yview)
        self.proc_tree.configure(yscrollcommand=tree_scroll.set)

        self.proc_tree.pack(side="left", fill="both", expand=True, padx=(5, 0), pady=5)
        tree_scroll.pack(side="right", fill="y", pady=5)

        self.proc_tree.bind("<<TreeviewSelect>>", self.on_process_select)
        self.proc_tree.bind("<Double-1>", self.on_process_double_click)

    def build_tree_tab(self):
        container = ctk.CTkFrame(self.tab_tree, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=5, pady=5)

        t_bar = ctk.CTkFrame(container, fg_color="transparent")
        t_bar.pack(fill="x", pady=(2, 6))
        ctk.CTkLabel(t_bar, text="Parent-Child Process Hierarchy (Tree View)", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        ctk.CTkButton(t_bar, text="🌲 Refresh Tree", width=120, command=self.refresh_hierarchy_tree).pack(side="right")

        self.hier_tree = ttk.Treeview(container, columns=("pid", "cpu", "memory"), show="tree headings")
        self.hier_tree.heading("#0", text="Process Hierarchy")
        self.hier_tree.heading("pid", text="PID")
        self.hier_tree.heading("cpu", text="CPU %")
        self.hier_tree.heading("memory", text="Memory MB")

        self.hier_tree.column("#0", width=420)
        self.hier_tree.column("pid", width=90, anchor="center")
        self.hier_tree.column("cpu", width=90, anchor="center")
        self.hier_tree.column("memory", width=120, anchor="center")

        tree_scroll = ttk.Scrollbar(container, orient="vertical", command=self.hier_tree.yview)
        self.hier_tree.configure(yscrollcommand=tree_scroll.set)

        self.hier_tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")
        self.hier_tree.bind("<<TreeviewSelect>>", self.on_tree_item_select)

    def build_graphs_tab(self):
        self.graph_frame = ctk.CTkFrame(self.tab_graphs, fg_color="#18181b")
        self.graph_frame.pack(fill="both", expand=True, padx=5, pady=5)

        # Matplotlib Dark Theme Figure
        self.fig = Figure(figsize=(8, 5.5), facecolor="#18181b")
        self.ax_cpu = self.fig.add_subplot(221)
        self.ax_ram = self.fig.add_subplot(222)
        self.ax_disk = self.fig.add_subplot(223)
        self.ax_net = self.fig.add_subplot(224)

        for ax in (self.ax_cpu, self.ax_ram, self.ax_disk, self.ax_net):
            ax.set_facecolor("#222228")
            ax.tick_params(colors="#d1d5db", labelsize=8)
            for spine in ax.spines.values():
                spine.set_color("#3f3f46")
            ax.grid(True, color="#2e2e36", linestyle="--", linewidth=0.5)

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.graph_frame)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def build_threads_tab(self):
        t_frame = ctk.CTkFrame(self.tab_threads, fg_color="transparent")
        t_frame.pack(fill="both", expand=True, padx=5, pady=5)

        self.lbl_thread_target = ctk.CTkLabel(t_frame, text="Select a process from the 'Processes' tab to view thread details.", font=ctk.CTkFont(size=12, weight="bold"))
        self.lbl_thread_target.pack(anchor="w", pady=(0, 6))

        columns = ("tid", "user_time", "system_time", "total_time")
        self.thread_tree = ttk.Treeview(t_frame, columns=columns, show="headings")
        self.thread_tree.heading("tid", text="Thread ID")
        self.thread_tree.heading("user_time", text="User CPU Time")
        self.thread_tree.heading("system_time", text="System CPU Time")
        self.thread_tree.heading("total_time", text="Total CPU Time")

        for col in columns:
            self.thread_tree.column(col, anchor="center", width=150)

        t_scroll = ttk.Scrollbar(t_frame, orient="vertical", command=self.thread_tree.yview)
        self.thread_tree.configure(yscrollcommand=t_scroll.set)

        self.thread_tree.pack(side="left", fill="both", expand=True)
        t_scroll.pack(side="right", fill="y")

    def build_alerts_tab(self):
        a_frame = ctk.CTkFrame(self.tab_alerts, fg_color="transparent")
        a_frame.pack(fill="both", expand=True, padx=5, pady=5)

        header_frame = ctk.CTkFrame(a_frame, fg_color="transparent")
        header_frame.pack(fill="x", pady=(2, 6))

        ctk.CTkLabel(header_frame, text="🧠 Anomaly Detections & System Threshold Breaches", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        ctk.CTkButton(header_frame, text="🧹 Clear Alerts", width=110, command=self.clear_alerts).pack(side="right")

        cols = ("time", "type", "pid", "process", "message")
        self.alert_tree = ttk.Treeview(a_frame, columns=cols, show="headings")
        self.alert_tree.heading("time", text="Time")
        self.alert_tree.heading("type", text="Alert Type")
        self.alert_tree.heading("pid", text="PID")
        self.alert_tree.heading("process", text="Target")
        self.alert_tree.heading("message", text="Details")

        self.alert_tree.column("time", width=90, anchor="center")
        self.alert_tree.column("type", width=140, anchor="center")
        self.alert_tree.column("pid", width=70, anchor="center")
        self.alert_tree.column("process", width=150, anchor="w")
        self.alert_tree.column("message", width=450, anchor="w")

        a_scroll = ttk.Scrollbar(a_frame, orient="vertical", command=self.alert_tree.yview)
        self.alert_tree.configure(yscrollcommand=a_scroll.set)

        self.alert_tree.pack(side="left", fill="both", expand=True)
        a_scroll.pack(side="right", fill="y")

    def build_logs_tab(self):
        l_frame = ctk.CTkFrame(self.tab_logs, fg_color="transparent")
        l_frame.pack(fill="both", expand=True, padx=5, pady=5)

        btn_bar = ctk.CTkFrame(l_frame, fg_color="transparent")
        btn_bar.pack(fill="x", pady=(2, 6))

        ctk.CTkLabel(btn_bar, text="📁 Audit & Action Activity Log", font=ctk.CTkFont(size=13, weight="bold")).pack(side="left")
        ctk.CTkButton(btn_bar, text="🔄 Reload Log", width=110, command=self.reload_logs).pack(side="right")

        self.log_text = tk.Text(l_frame, bg="#111113", fg="#22c55e", font=("Consolas", 10), insertbackground="white", borderwidth=0)
        l_scroll = ttk.Scrollbar(l_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=l_scroll.set)

        self.log_text.pack(side="left", fill="both", expand=True)
        l_scroll.pack(side="right", fill="y")
        self.reload_logs()

    # --- Background Sampling & Periodic UI Updates ---

    def start_background_workers(self):
        self.worker_thread = threading.Thread(target=self._background_loop, daemon=True)
        self.worker_thread.start()
        # Schedule periodic UI update
        self.after(1000, self.update_ui_cycle)

    def _background_loop(self):
        while self.is_running:
            try:
                self.monitor.sample_system_metrics()
            except Exception:
                pass
            time.sleep(1.0)

    def update_ui_cycle(self):
        if not self.is_running:
            return

        try:
            self.refresh_metrics_display()
            self.refresh_process_table()
            self.update_graphs()
            self.refresh_alerts_display()
        except Exception as e:
            print(f"Error in UI cycle: {e}")

        # Schedule next update in 2000 ms
        self.after(2000, self.update_ui_cycle)

    def refresh_metrics_display(self):
        if not self.monitor.cpu_history or not self.monitor.ram_history:
            return

        cpu_val = self.monitor.cpu_history[-1]
        ram_val = self.monitor.ram_history[-1]
        disk_r = self.monitor.disk_read_history[-1] if self.monitor.disk_read_history else 0
        disk_w = self.monitor.disk_write_history[-1] if self.monitor.disk_write_history else 0
        net_s = self.monitor.net_sent_history[-1] if self.monitor.net_sent_history else 0
        net_r = self.monitor.net_recv_history[-1] if self.monitor.net_recv_history else 0

        self.lbl_cpu.configure(text=f"CPU: {cpu_val:.1f}%")
        if self.progress_cpu:
            self.progress_cpu.set(min(cpu_val / 100.0, 1.0))

        self.lbl_ram.configure(text=f"RAM: {ram_val:.1f}%")
        if self.progress_ram:
            self.progress_ram.set(min(ram_val / 100.0, 1.0))

        self.lbl_disk.configure(text=f"Disk I/O: R {disk_r:.1f} KB/s | W {disk_w:.1f} KB/s")
        self.lbl_net.configure(text=f"Network: ↑ {net_s:.1f} KB/s | ↓ {net_r:.1f} KB/s")

    def refresh_process_table(self):
        procs = self.monitor.fetch_all_processes()
        self.lbl_proc_count.configure(text=f"Total Processes: {len(procs)}")

        # Filter
        f = self.filter_text.lower().strip()
        if f:
            procs = [p for p in procs if f in str(p['pid']) or f in p['name'].lower()]

        # Sort
        def sort_key(item):
            val = item.get(self.sort_col, 0)
            if val is None:
                return 0
            if isinstance(val, (int, float)):
                return val
            return str(val).lower()

        procs.sort(key=sort_key, reverse=self.sort_reverse)

        # Remember currently selected PID
        selected_pid = self.selected_pid

        # Re-populate
        for item in self.proc_tree.get_children():
            self.proc_tree.delete(item)

        for p in procs[:250]:  # Cap to top 250 for responsive UI
            row_id = self.proc_tree.insert("", "end", values=(
                p["pid"],
                p["name"],
                f"{p['cpu_percent']:.1f}%",
                f"{p['memory_mb']:.1f}",
                f"{p['memory_percent']:.1f}%",
                p["num_threads"],
                p["status"],
                p["nice"],
                p["user"],
            ))
            if selected_pid and p["pid"] == selected_pid:
                self.proc_tree.selection_set(row_id)

    def refresh_hierarchy_tree(self):
        procs = self.monitor.fetch_all_processes()
        for item in self.hier_tree.get_children():
            self.hier_tree.delete(item)

        proc_map = {p['pid']: p for p in procs}
        children_map = defaultdict(list)
        root_pids = []

        for p in procs:
            ppid = p['ppid']
            if ppid in proc_map and ppid != p['pid']:
                children_map[ppid].append(p['pid'])
            else:
                root_pids.append(p['pid'])

        def insert_node(pid, parent_item=""):
            p = proc_map.get(pid)
            if not p:
                return
            label = f"{p['name']} (PID: {pid})"
            node_id = self.hier_tree.insert(
                parent_item,
                "end",
                text=label,
                values=(pid, f"{p['cpu_percent']:.1f}%", f"{p['memory_mb']:.1f} MB")
            )
            for child_pid in children_map.get(pid, []):
                insert_node(child_pid, node_id)

        for rpid in root_pids[:150]:
            insert_node(rpid)

    def update_graphs(self):
        # Update CPU Graph
        self.ax_cpu.clear()
        self.ax_cpu.set_title("System CPU Usage (%)", color="#93c5fd", fontsize=10, fontweight="bold")
        self.ax_cpu.set_ylim(0, 100)
        self.ax_cpu.plot(list(self.monitor.cpu_history), color="#3b82f6", linewidth=1.8)
        self.ax_cpu.fill_between(range(len(self.monitor.cpu_history)), list(self.monitor.cpu_history), color="#1d4ed8", alpha=0.3)

        # Update RAM Graph
        self.ax_ram.clear()
        self.ax_ram.set_title("System Memory Usage (%)", color="#a7f3d0", fontsize=10, fontweight="bold")
        self.ax_ram.set_ylim(0, 100)
        self.ax_ram.plot(list(self.monitor.ram_history), color="#10b981", linewidth=1.8)
        self.ax_ram.fill_between(range(len(self.monitor.ram_history)), list(self.monitor.ram_history), color="#047857", alpha=0.3)

        # Update Disk Graph
        self.ax_disk.clear()
        self.ax_disk.set_title("Disk I/O Rate (KB/s)", color="#fde047", fontsize=10, fontweight="bold")
        self.ax_disk.plot(list(self.monitor.disk_read_history), label="Read", color="#eab308", linewidth=1.5)
        self.ax_disk.plot(list(self.monitor.disk_write_history), label="Write", color="#f97316", linewidth=1.5)
        self.ax_disk.legend(loc="upper left", facecolor="#222228", edgecolor="#3f3f46", labelcolor="white", fontsize=7)

        # Update Network Graph
        self.ax_net.clear()
        self.ax_net.set_title("Network Throughput (KB/s)", color="#c084fc", fontsize=10, fontweight="bold")
        self.ax_net.plot(list(self.monitor.net_sent_history), label="Sent (Upload)", color="#a855f7", linewidth=1.5)
        self.ax_net.plot(list(self.monitor.net_recv_history), label="Recv (Download)", color="#06b6d4", linewidth=1.5)
        self.ax_net.legend(loc="upper left", facecolor="#222228", edgecolor="#3f3f46", labelcolor="white", fontsize=7)

        for ax in (self.ax_cpu, self.ax_ram, self.ax_disk, self.ax_net):
            ax.set_facecolor("#222228")
            ax.tick_params(colors="#9ca3af", labelsize=7)
            for spine in ax.spines.values():
                spine.set_color("#3f3f46")
            ax.grid(True, color="#2e2e36", linestyle="--", linewidth=0.5)

        self.fig.tight_layout()
        self.canvas.draw_idle()

    def refresh_alerts_display(self):
        current_count = len(self.alert_tree.get_children())
        new_count = len(self.monitor.alerts_list)
        if current_count != new_count:
            for item in self.alert_tree.get_children():
                self.alert_tree.delete(item)
            for alert in reversed(list(self.monitor.alerts_list)):
                self.alert_tree.insert("", "end", values=(
                    alert.get("timestamp", ""),
                    alert.get("type", ""),
                    alert.get("pid", ""),
                    alert.get("name", ""),
                    alert.get("message", "")
                ))

    def reload_logs(self):
        if os.path.exists(LOG_FILE):
            try:
                with open(LOG_FILE, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                self.log_text.delete("1.0", tk.END)
                self.log_text.insert(tk.END, "".join(lines[-300:]))
                self.log_text.see(tk.END)
            except Exception as e:
                self.log_text.delete("1.0", tk.END)
                self.log_text.insert(tk.END, f"Error reading log file: {e}")

    def clear_alerts(self):
        self.monitor.alerts_list.clear()
        for item in self.alert_tree.get_children():
            self.alert_tree.delete(item)

    # --- Event Handlers & Actions ---

    def on_search_change(self, event=None):
        self.filter_text = self.search_entry.get()
        self.refresh_process_table()

    def on_sort_column(self, col):
        col_map = {
            "pid": "pid",
            "name": "name",
            "cpu": "cpu_percent",
            "mem_mb": "memory_mb",
            "mem_pct": "memory_percent",
            "threads": "num_threads",
            "status": "status",
            "nice": "nice",
            "user": "user"
        }
        target = col_map.get(col, col)
        if self.sort_col == target:
            self.sort_reverse = not self.sort_reverse
        else:
            self.sort_col = target
            self.sort_reverse = True
        self.refresh_process_table()

    def on_process_select(self, event):
        selected = self.proc_tree.selection()
        if not selected:
            return
        values = self.proc_tree.item(selected[0], "values")
        if values:
            try:
                pid = int(values[0])
                name = values[1]
                self.selected_pid = pid
                self.lbl_selected_info.configure(text=f"PID: {pid} | {name[:18]}")
                self.update_thread_view(pid, name)
            except ValueError:
                pass

    def on_tree_item_select(self, event):
        selected = self.hier_tree.selection()
        if not selected:
            return
        values = self.hier_tree.item(selected[0], "values")
        if values:
            try:
                pid = int(values[0])
                self.selected_pid = pid
                self.lbl_selected_info.configure(text=f"PID: {pid}")
                self.update_thread_view(pid, f"PID {pid}")
            except ValueError:
                pass

    def on_process_double_click(self, event):
        self.tabview.set("🧵 Thread Monitor")

    def update_thread_view(self, pid: int, name: str):
        self.lbl_thread_target.configure(text=f"Active Threads for PID {pid} ({name}):")
        for item in self.thread_tree.get_children():
            self.thread_tree.delete(item)
        threads = self.monitor.get_process_threads(pid)
        for t in threads:
            if "error" in t:
                self.thread_tree.insert("", "end", values=("Access Denied", "-", "-", "-"))
            else:
                self.thread_tree.insert("", "end", values=(
                    t["thread_id"],
                    t["user_time"],
                    t["system_time"],
                    t["total_time"]
                ))

    def on_cpu_slider(self, val):
        self.monitor.cpu_threshold = float(val)
        self.lbl_thresh_cpu.configure(text=f"CPU Alert: {int(val)}%")

    def on_ram_slider(self, val):
        self.monitor.ram_threshold = float(val)
        self.lbl_thresh_ram.configure(text=f"RAM Alert: {int(val)}%")

    def action_pause(self):
        if not self.selected_pid:
            messagebox.showwarning("No Selection", "Please select a process from the list first.")
            return
        success, msg = ProcessController.pause_process(self.selected_pid)
        if success:
            messagebox.showinfo("Success", msg)
        else:
            messagebox.showerror("Permission / Error", msg)
        self.reload_logs()

    def action_resume(self):
        if not self.selected_pid:
            messagebox.showwarning("No Selection", "Please select a process from the list first.")
            return
        success, msg = ProcessController.resume_process(self.selected_pid)
        if success:
            messagebox.showinfo("Success", msg)
        else:
            messagebox.showerror("Permission / Error", msg)
        self.reload_logs()

    def action_terminate(self):
        if not self.selected_pid:
            messagebox.showwarning("No Selection", "Please select a process from the list first.")
            return
        confirm = messagebox.askyesno("Confirm Terminate", f"Gracefully terminate process PID {self.selected_pid}?")
        if confirm:
            success, msg = ProcessController.terminate_process(self.selected_pid)
            if success:
                messagebox.showinfo("Terminated", msg)
            else:
                messagebox.showerror("Error", msg)
            self.refresh_process_table()
            self.reload_logs()

    def action_kill(self):
        if not self.selected_pid:
            messagebox.showwarning("No Selection", "Please select a process from the list first.")
            return
        confirm = messagebox.askyesno("Confirm Force Kill", f"Force kill process PID {self.selected_pid}? Unsaved data will be lost.")
        if confirm:
            success, msg = ProcessController.kill_process(self.selected_pid)
            if success:
                messagebox.showinfo("Killed", msg)
            else:
                messagebox.showerror("Error", msg)
            self.refresh_process_table()
            self.reload_logs()

    def action_change_priority(self, new_prio):
        if not self.selected_pid:
            messagebox.showwarning("No Selection", "Please select a process first.")
            return
        success, msg = ProcessController.set_priority(self.selected_pid, new_prio)
        if success:
            messagebox.showinfo("Priority Updated", msg)
        else:
            messagebox.showerror("Permission / Error", msg)
        self.refresh_process_table()
        self.reload_logs()

    def on_close(self):
        self.is_running = False
        self.destroy()


def main():
    app = ProcessGuardApp()
    app.mainloop()


if __name__ == "__main__":
    main()
