"""Reads the memory available to new programs on this machine.

Not a stage of answering: run by the doctor command.
"""
import os  # page size and memory page counts
import subprocess  # runs the macOS memory report
import sys  # platform name


def available_memory_gb() -> float:  # default reader passed to the checks
    """Return the memory a model could use right now, in gigabytes."""
    if sys.platform == "darwin":  # macOS reports pages through vm_stat
        report = subprocess.run(["vm_stat"], capture_output=True, text=True, check=True).stdout  # page counts as text
        page_size = int(report.split("page size of ")[1].split(" ")[0])  # bytes per page, from the header line
        pages = 0  # pages that can be reclaimed without swapping
        for line in report.splitlines():  # scan each counter
            if line.startswith(("Pages free", "Pages inactive", "Pages speculative", "Pages purgeable")):  # reclaimable kinds
                pages += int(line.split(":")[1].strip().rstrip("."))  # add the count
        return pages * page_size / 1024 ** 3  # bytes to gigabytes
    return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1024 ** 3  # linux: free pages times page size
