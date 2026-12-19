"""Run the pinned GA or AZ scraper with a robots-checked HTTP session."""

import sys

from sources.warn import GUARDED_ACCESS_EXIT, STATE_WARN_URL
from sources.warn_access import WarnAccessError, WarnSession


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
    with WarnSession() as session:
        try:
            session.check_robots(STATE_WARN_URL[state])
            run_scraper(state, args, session)
        except WarnAccessError as exc:
            print(f"WARN {state} (generic) access failure: {exc}")
            return GUARDED_ACCESS_EXIT
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
