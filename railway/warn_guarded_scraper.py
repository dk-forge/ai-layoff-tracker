"""Run the pinned GA or AZ scraper with a robots-checked HTTP session."""

import sys

from sources.warn import GUARDED_ACCESS_EXIT, STATE_WARN_URL
from sources.warn_access import WarnAccessError, WarnSession


#: Arizona answered HTTP 429 on every daily run, so it gets one slow request
#: every few seconds, once a week, and the first 429 ends the attempt.
AZ_REQUEST_GAP_SECONDS = 5.0


def run_scraper(state, args, session):
    from warn.cli import main

    # These are the requests call sites in the pinned scrapers. This runs in
    # a one-state child process, so the substitutions stay local to that job.
    if state == "AZ":
        from warn.platforms.job_center import site

        site.requests = session
    else:
        from warn import utils
        from warn.scrapers import ga

        utils.requests = session
        ga.requests = session
    main(args=args, standalone_mode=False)


def main(args):
    state = args[-1]
    slow = AZ_REQUEST_GAP_SECONDS if state == "AZ" else None
    with WarnSession(gap=slow, stop_at_first_429=state == "AZ") as session:
        try:
            session.check_robots(STATE_WARN_URL[state])
            run_scraper(state, args, session)
        except WarnAccessError as exc:
            print(f"WARN {state} (generic) access failure: {exc}")
            return GUARDED_ACCESS_EXIT
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
