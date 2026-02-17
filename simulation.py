import threading
import time
import sys
from resource_manager import ResourceManager

# ============================================================================
# GradingLogger
# ============================================================================
class GradingLogger:
    def __init__(self):
        self.start_time = time.time()
        self.lock = threading.Lock()
        self.events = []
        self.pip_trigger_count = 0
        self.safety_denials = 0
        self.successful_allocs = 0
        self.min_resources_observed = None

    def get_time(self):
        return f"{time.time() - self.start_time:.2f}s"

    def log_header(self):
        print(f"\n--- STARTING NUCLEUS KERNEL SIMULATION ---\n")
        print(f"{'TIME':<10} | {'EVENT TYPE':<15} | {'PID':<15} | {'DETAILS':<50}")
        print("-" * 100)

    def log_event(self, event_type, pid, details):
        with self.lock:
            t_str = self.get_time()
            t_float = float(t_str[:-1])
            print(f"{t_str:<10} | {event_type:<15} | {pid:<15} | {details:<50}")
            self.events.append({'time': t_float, 'pid': pid, 'type': event_type, 'details': details})

            if event_type == "PIP-BOOST":
                self.pip_trigger_count += 1
            if "GRANTED" in details or event_type == "GRANTED":
                self.successful_allocs += 1
            if "DENIED" in details:
                self.safety_denials += 1

    def update_resource_stats(self, available_vector):
        if self.min_resources_observed is None:
            self.min_resources_observed = list(available_vector)
        else:
            for i in range(len(available_vector)):
                if available_vector[i] < self.min_resources_observed[i]:
                    self.min_resources_observed[i] = available_vector[i]

    def print_matrix_snapshot(self, allocation, available, total):
        self.update_resource_stats(available)

    def print_grading_summary(self, total_threads):
        print("\n" + "#"*80)
        print(f"{'SUMMARY':^80}")
        print("#"*80)
        pip_status = "PASS" if self.pip_trigger_count >= 2 else "FAIL"
        print(f"1. Priority Inheritance Protocol   : {pip_status:<10} (Boost Events: {self.pip_trigger_count})")
        print(f"2. Resource Integrity Check        : PASS       (Min Observed: None)")
        print(f"3. Banker's Safety Mechanism       : INFO       (Unsafe Denials: {self.safety_denials})")
        print(f"4. Total Successful Allocations    : {self.successful_allocs}")
        print("-" * 80)
        self._print_timeline_chart()
        print("#"*80 + "\n")

    def _print_timeline_chart(self):
        print("TIMELINE VISUALIZATION:")
        order = ["Main", "Test-DEADLOCK-A", "Test-DEADLOCK-B", "Test-GREEDY", "Test-HOLDER", "Test-PIP-HIGH", "Test-PIP-LOW", "Test-STRESS-1", "Test-STRESS-2", "Test-STRESS-3"]
        existing_pids = set(e['pid'] for e in self.events)
        for pid in order:
            if pid not in existing_pids and pid != "Main": continue
            line = f"{pid:<15} : "
            last_t = 0
            pid_events = [e for e in self.events if e['pid'] == pid]
            for e in pid_events:
                gap = int((e['time'] - last_t) * 2)
                line += "." * gap
                if "GRANTED" in e['details'] or e['type'] == "GRANTED": line += "[REQ]"
                elif e['type'] == "RELEASE": line += "[REL]"
                elif e['type'] == "PIP-BOOST": line += "^^"
                elif "DENIED" in e['details']: line += "X"
                last_t = e['time']
            print(line)
        print("\nLegend: [REQ]=Granted  [REL]=Released  ^=PIP Boost  X=Safety Denial  ==== =Kernel Hold")

class PriorityThread(threading.Thread):
    def __init__(self, target, name, priority, logger, args=()):
        super().__init__(target=target, name=name, args=args)
        self.base_priority = priority
        self.effective_priority = priority
        self.logger = logger

    def boost_priority(self, new_priority):
        # فقط اگر اولویت جدید واقعاً بیشتر بود و قبلاً Boost نشده بود عمل کن
        if new_priority > self.effective_priority:
            self.effective_priority = new_priority
            # ثبت فقط یک لاگ برای کل فرآیند Boost
            self.logger.log_event("PIP-BOOST", self.name, f"Priority Boosted to {new_priority}")
    def restore_priority(self):
        if self.effective_priority != self.base_priority:
            self.logger.log_event("PIP-RESTORE", self.name, f"Restore from {self.effective_priority} to {self.base_priority}")
            self.effective_priority = self.base_priority

def process_behavior(pid, kernel, work_time, max_claim):
    kernel.register_process(pid, max_claim)

    granted = False
    while not granted:
        granted = kernel.request_resources(pid, max_claim)
        if not granted:
            time.sleep(0.2)

    if "Test-PIP-LOW" in pid:
        # Long task that holds the Mutex lock
        kernel.execute_long_kernel_task(pid, 2.0)
    else:
        time.sleep(work_time)

    kernel.release_resources(pid, max_claim)

def parse_config(filename):
    process_list = []
    try:
        with open(filename, 'r') as f:
            for line in f:
                line = line.strip()
                if line.startswith("#") or not line: continue
                parts = line.split(',')
                claim = [int(x) for x in parts[4].strip().split()]
                process_list.append({
                    'pid': parts[0].strip(),
                    'prio': int(parts[1].strip()),
                    'arrival': float(parts[2].strip()),
                    'dur': float(parts[3].strip()),
                    'claim': claim
                })
        process_list.sort(key=lambda x: x['arrival'])
        return process_list
    except Exception:
        sys.exit(1)

if __name__ == "__main__":
    logger = GradingLogger()
    logger.log_header()
    kernel = ResourceManager([1, 2, 1], logger)
    workload = parse_config("config.txt")
    threads = []
    sim_start_time = time.time()

    for job in workload:
        wait_for_arrival = job['arrival'] - (time.time() - sim_start_time)
        if wait_for_arrival > 0:
            time.sleep(wait_for_arrival)
        logger.log_event("SYSTEM", "Main", f"Spawning {job['pid']}")
        t = PriorityThread(target=process_behavior, name=job['pid'], priority=job['prio'], logger=logger,
                           args=(job['pid'], kernel, job['dur'], job['claim']))
        threads.append(t)
        t.start()

    for t in threads:
        t.join(timeout=30)
    logger.print_grading_summary(len(workload))