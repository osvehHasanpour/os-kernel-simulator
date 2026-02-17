import threading
import time
import copy
from primitives import MyPriorityMutex

class ResourceManager:
    def __init__(self, total_resources, logger):
        self.total = list(total_resources)
        self.available = list(total_resources)
        self.logger = logger
        self.max_claim = {}
        self.allocation = {}
        self.lock = MyPriorityMutex(logger)
        self.successful_allocations = 0
        self.unsafe_denials = 0

    def register_process(self, pid, max_claim_vector):
        self.lock.acquire()
        try:
            self.max_claim[pid] = list(max_claim_vector)
            self.allocation[pid] = [0] * len(self.total)
            if self.logger:
                self.logger.log_event("REGISTER", pid, f"REGISTER pid={pid}")
        finally:
            self.lock.release()

    def request_resources(self, pid, request_vector):
        self.lock.acquire()
        try:
            need = [self.max_claim[pid][i] - self.allocation[pid][i] for i in range(len(self.total))]
            if any(request_vector[i] > need[i] for i in range(len(request_vector))):
                return False
            if any(request_vector[i] > self.available[i] for i in range(len(request_vector))):
                return False

            if self._can_allocate_safely(pid, request_vector):
                for i in range(len(request_vector)):
                    self.available[i] -= request_vector[i]
                    self.allocation[pid][i] += request_vector[i]
                self.successful_allocations += 1
                if self.logger:
                    self.logger.log_event("GRANTED", pid, f"GRANTED pid={pid}")
                return True
            else:
                self.unsafe_denials += 1
                return False
        finally:
            self.lock.release()

    def release_resources(self, pid, release_vector):
        self.lock.acquire()
        try:
            for i in range(len(release_vector)):
                self.available[i] += release_vector[i]
                self.allocation[pid][i] -= release_vector[i]
            if self.logger:
                self.logger.log_event("RELEASE", pid, f"RELEASE pid={pid}")
        finally:
            self.lock.release()

    def execute_long_kernel_task(self, pid, duration):
        # HOLDING THE LOCK HERE IS KEY TO TRIGGERING PIP-BOOST
        self.lock.acquire()
        try:
            if self.logger:
                self.logger.log_event("ELKT", pid, "Kernel holding lock")
            time.sleep(duration)
        finally:
            self.lock.release()

    def _can_allocate_safely(self, pid, request_vector):
        work = list(self.available)
        for i in range(len(request_vector)):
            work[i] -= request_vector[i]
        temp_alloc = copy.deepcopy(self.allocation)
        for i in range(len(request_vector)):
            temp_alloc[pid][i] += request_vector[i]
        finish = {p: False for p in self.allocation.keys()}
        while True:
            found_process = False
            for p in finish:
                if not finish[p]:
                    need_p = [self.max_claim[p][i] - temp_alloc[p][i] for i in range(len(work))]
                    if all(need_p[i] <= work[i] for i in range(len(work))):
                        for i in range(len(work)):
                            work[i] += temp_alloc[p][i]
                        finish[p] = True
                        found_process = True
            if not found_process: break
        return all(finish.values())