import os
import psutil
import logging

def mp_stats():
    try:
        cpus = len(os.sched_getaffinity(0))
    except AttributeError:
        # os.sched_getaffinity is for Linux; fall back to a
        # platform-appropriate core count on macOS/Windows.
        cpus = os.cpu_count() or 1


    # Allocate half of available memory for the bounter
    memory = int(psutil.virtual_memory().available)

    if memory < 1024:
        logging.warning("Not much memory to work with--vocab may be inexact")

    return (cpus, memory)

def running_processes(workerlist):
    running = False
    for worker in workerlist:
        if worker.is_alive():
            running = True
        else:
            code = worker.exitcode
            if code is not None and code > 0:
                raise RuntimeError("Process died with code {}".format(code))
    return running
