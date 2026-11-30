"""
ProcessGuard - CLI & Entry Point
Enables running either the desktop GUI dashboard or the automated headless CLI monitor.
"""

import sys
import time
import argparse
from process_manager import SystemMonitor, ProcessController, log_activity


def run_cli_mode():
    print("=" * 70)
    print("🛡️  ProcessGuard — Terminal Monitoring & Anomaly Detection Mode")
    print("=" * 70)
    print("Press Ctrl+C to exit.\n")

    monitor = SystemMonitor(history_len=30)
    try:
        while True:
            metrics = monitor.sample_system_metrics()
            procs = monitor.fetch_all_processes()

            # Clear screen or print block
            print(f"[{time.strftime('%X')}] "
                  f"CPU: {metrics['cpu_percent']:5.1f}% | "
                  f"RAM: {metrics['ram_percent']:5.1f}% ({metrics['ram_used_gb']:.1f}/{metrics['ram_total_gb']:.1f} GB) | "
                  f"Disk R: {metrics['disk_read_kb']:6.1f} KB/s W: {metrics['disk_write_kb']:6.1f} KB/s | "
                  f"Active Procs: {len(procs)}")

            # Show top 5 CPU processes
            top_cpu = sorted(procs, key=lambda x: x['cpu_percent'], reverse=True)[:5]
            print("  Top CPU Consumers:")
            for p in top_cpu:
                print(f"    - PID {p['pid']:<6} | {p['name']:<24} | CPU: {p['cpu_percent']:4.1f}% | Mem: {p['memory_mb']:6.1f} MB | Threads: {p['num_threads']}")

            # Show recent alerts if any
            if monitor.alerts_list:
                latest = monitor.alerts_list[-1]
                print(f"  🚨 Latest Alert: [{latest['type']}] {latest['message']}")

            print("-" * 70)
            time.sleep(2.0)
    except KeyboardInterrupt:
        print("\n[+] ProcessGuard stopped.")


def main():
    parser = argparse.ArgumentParser(description="ProcessGuard — Intelligent Process & Resource Manager")
    parser.add_argument("--cli", action="store_true", help="Launch in terminal CLI monitoring mode instead of GUI")
    parser.add_argument("--terminate", type=int, help="Terminate a process by PID")
    parser.add_argument("--kill", type=int, help="Force kill a process by PID")
    parser.add_argument("--pause", type=int, help="Suspend / pause a process by PID")
    parser.add_argument("--resume", type=int, help="Resume a paused process by PID")
    parser.add_argument("--priority", nargs=2, metavar=("PID", "PRIORITY"), help="Set priority (e.g. --priority 1234 High)")

    args = parser.parse_args()

    if args.terminate:
        ok, msg = ProcessController.terminate_process(args.terminate)
        print(("[SUCCESS] " if ok else "[ERROR] ") + msg)
        return

    if args.kill:
        ok, msg = ProcessController.kill_process(args.kill)
        print(("[SUCCESS] " if ok else "[ERROR] ") + msg)
        return

    if args.pause:
        ok, msg = ProcessController.pause_process(args.pause)
        print(("[SUCCESS] " if ok else "[ERROR] ") + msg)
        return

    if args.resume:
        ok, msg = ProcessController.resume_process(args.resume)
        print(("[SUCCESS] " if ok else "[ERROR] ") + msg)
        return

    if args.priority:
        pid, prio = int(args.priority[0]), args.priority[1]
        ok, msg = ProcessController.set_priority(pid, prio)
        print(("[SUCCESS] " if ok else "[ERROR] ") + msg)
        return

    if args.cli:
        run_cli_mode()
    else:
        try:
            from gui import ProcessGuardApp
            app = ProcessGuardApp()
            app.mainloop()
        except Exception as e:
            print(f"[!] Unable to launch GUI ({e}). Falling back to CLI mode...")
            run_cli_mode()


if __name__ == "__main__":
    main()
