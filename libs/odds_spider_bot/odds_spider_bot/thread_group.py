from typing import Callable, Iterator
import threading
import contextlib
import logging


LOGGER = logging.getLogger(__name__)


class ThreadGroup:
    def __init__(self, num_threads: int) -> None:
        self.num_threads = num_threads
        self.thread_list = []
        self.work_list = []
        self.work_list_lock = threading.Lock()
        self.thread_list_lock = threading.Lock()
        self._join_threads = False

        for _ in range(self.num_threads):
            thread = threading.Thread(target=self._thread_loop)
            thread.start()
            self.work_list.append(thread)

    def cleanup(self) -> None:
        self._join_threads = True
        self.thread_list_lock.acquire()
        try:
            for thread in self.thread_list:
                thread.join()
        finally:
            self.thread_list_lock.release()

    def add_work(self, work: Callable[[], None]) -> None:
        self.work_list_lock.acquire()
        try:
            self.work_list.append(work)
        finally:
            self.work_list_lock.release()

    def _thread_loop(self) -> None:
        while not self._join_threads:
            try:
                self.work_list_lock.acquire()
                try:
                    if self.work_list:
                        work = self.work_list[0]
                        self.work_list = self.work_list[1:]
                        work()
                finally:
                    self.work_list_lock.release()
            except Exception as e:
                LOGGER.exception('Error on executing work')

    @contextlib.contextmanager
    @staticmethod
    def create_thread_group(num_threads: int) -> Iterator['ThreadGroup']:
        thread_group = None
        try:
            thread_group = ThreadGroup(num_threads)
            yield thread_group
        finally:
            if thread_group:
                thread_group.cleanup()
