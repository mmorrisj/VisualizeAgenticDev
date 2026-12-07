"""Entry point of the process that runs one report's checks: `python -m promptlab.verify.worker`."""

from .runner import worker_main

if __name__ == "__main__":
    worker_main()
