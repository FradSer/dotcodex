"""Run a read-only polling command within the remaining watch deadline."""

from __future__ import annotations

import os
import signal
import subprocess
import sys


def main() -> int:
    timeout = float(sys.argv[1])
    process = subprocess.Popen(sys.argv[2:], stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        # All descendants belong to this invocation, including helpers holding pipes.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.communicate()
        print("review-loop.sh: GitHub command reached the watch deadline", file=sys.stderr)
        return 124
    sys.stdout.buffer.write(stdout)
    sys.stderr.buffer.write(stderr)
    return process.returncode


if __name__ == "__main__":
    raise SystemExit(main())
