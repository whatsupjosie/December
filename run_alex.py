#!/usr/bin/env python3
"""Open Alex in the mounted friend layer or start the local friend host."""

from run_pubpartner import main


if __name__ == "__main__":
    raise SystemExit(main(program="Alex", page="/pubpartner?friend=alex"))
