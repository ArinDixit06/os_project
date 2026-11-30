"""
Automated Unit and Functional Tests for ProcessGuard
"""

import unittest
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from process_manager import SystemMonitor, AnomalyDetector, ProcessController, LOG_FILE


class TestProcessGuard(unittest.TestCase):

    def setUp(self):
        self.monitor = SystemMonitor(history_len=10)

    def test_system_metrics_sampling(self):
        metrics = self.monitor.sample_system_metrics()
        self.assertIn("cpu_percent", metrics)
        self.assertIn("ram_percent", metrics)
        self.assertIn("disk_read_kb", metrics)
        self.assertIn("disk_write_kb", metrics)
        self.assertIn("net_sent_kb", metrics)
        self.assertIn("net_recv_kb", metrics)
        self.assertGreaterEqual(metrics["ram_total_gb"], 0.1)

    def test_process_enumeration(self):
        procs = self.monitor.fetch_all_processes()
        self.assertGreater(len(procs), 0)
        p = procs[0]
        for key in ["pid", "name", "cpu_percent", "memory_mb", "status", "num_threads"]:
            self.assertIn(key, p)

    def test_thread_details(self):
        current_pid = os.getpid()
        threads = self.monitor.get_process_threads(current_pid)
        self.assertIsInstance(threads, list)
        self.assertGreater(len(threads), 0)
        self.assertIn("thread_id", threads[0])

    def test_anomaly_detection_surge(self):
        detector = AnomalyDetector(window_size=5, multiplier_threshold=3.0, min_baseline_cpu=2.0)
        test_pid = 999999
        # Feed baseline readings
        for _ in range(5):
            alert = detector.check_process(test_pid, "test_proc.exe", 5.0, 50.0)
            self.assertIsNone(alert)

        # Trigger sudden 6x surge (30% vs baseline 5%)
        surge_alert = detector.check_process(test_pid, "test_proc.exe", 30.0, 50.0)
        self.assertIsNotNone(surge_alert)
        self.assertEqual(surge_alert["type"], "CPU_SPIKE")
        self.assertIn("CPU surged", surge_alert["message"])

    def test_audit_logging(self):
        self.assertTrue(os.path.exists(LOG_FILE))
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertGreater(len(content), 0)


if __name__ == "__main__":
    unittest.main()
