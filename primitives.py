import threading


class MySemaphore:
    def __init__(self, initial):
        self.value = initial
        self.condition = threading.Condition(threading.Lock())

    def acquire(self):
        with self.condition:
            while self.value == 0:
                self.condition.wait()
            self.value -= 1

    def release(self):
        with self.condition:
            self.value += 1
            self.condition.notify()


class MyBarrier:
    def __init__(self, count, logger=None):
        self.threshold = count
        self.arrived = 0
        self.generation = 0
        self.logger = logger
        self.condition = threading.Condition(threading.Lock())

    def wait(self):
        current = threading.current_thread()
        with self.condition:
            local_gen = self.generation
            self.arrived += 1

            if self.logger:
                self.logger.info(
                    f"Barrier: {current.name} reached ({self.arrived}/{self.threshold})"
                )

            if self.arrived == self.threshold:
                self.arrived = 0
                self.generation += 1
                self.condition.notify_all()
            else:
                while local_gen == self.generation:
                    self.condition.wait()

        return local_gen


class MyPriorityMutex:
    def __init__(self, logger=None):
        self.owner = None
        self.logger = logger
        self.condition = threading.Condition(threading.Lock())
        self.waiting_threads = []

    def acquire(self):
        current = threading.current_thread()
        with self.condition:
            if self.owner is None:
                self.owner = current
                return

            current_prio = getattr(current, "effective_priority", 0)
            owner_prio = getattr(self.owner, "effective_priority", 0)

            if current_prio > owner_prio:
                if hasattr(self.owner, "boost_priority"):
                    self.owner.boost_priority(current_prio)

            self.waiting_threads.append(current)

            while self.owner != current:
                self.condition.wait()

    def release(self):
        current = threading.current_thread()
        with self.condition:
            if self.owner != current:
                raise RuntimeError("Mutex release by non-owner thread")

            if hasattr(current, "restore_priority"):
                current.restore_priority()

            self.owner = None

            if self.waiting_threads:
                self.waiting_threads.sort(
                    key=lambda t: getattr(t, "effective_priority", 0),
                    reverse=True
                )
                self.owner = self.waiting_threads.pop(0)

            self.condition.notify_all()
