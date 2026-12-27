"""German headline shapes the four German phrases miss (benchmark 2026-12-27)."""
from __future__ import annotations

import unittest

from sources.google_news_prefilter import title_verdict

CUTS = [
    # Headlines the German edition served on 2026-12-27 and the filter dropped.
    "BASF baut laut Gewerkschaft 2000 Stellen in Berlin ab - Tagesspiegel",
    "Gewerkschaft meldet Abbau von 2.000 Stellen in Berlin - AktienCheck.de",
    "BASF Aktie: Mindestens 2.000 Stellen sollen weg - Börse Express",
    "Audi will weitere 12.500 Stellen streichen - FAZ",
    "Konzern streicht 1300 Jobs - Westfalen-Blatt",
    "Christian Klein streicht erneut 10.000 Stellen - FAZ",
    "Fallen 2000 Jobs bei BASF in Berlin weg? - Rhein-Neckar-Zeitung",
]

NOT_CUTS = [
    "Stadt schafft 200 neue Stellen - Tagesschau",
    "1000 offene Stellen ab sofort zu besetzen - Merkur",
    "Bahn will 30 Baustellen abbauen - BR",
    "An diesen Stellen baut die Stadt den Radweg ab Montag - WDR",
    "Aktie baut Verluste ab - Börse Express",
]


class GermanHeadlineShape(unittest.TestCase):
    def test_german_cut_headlines_are_kept(self):
        for title in CUTS:
            with self.subTest(title):
                self.assertEqual(title_verdict(title, "de"), (True, "pattern:de-headcount"))

    def test_german_non_cut_headlines_are_dropped(self):
        for title in NOT_CUTS:
            with self.subTest(title):
                self.assertFalse(title_verdict(title, "de")[0])

    def test_the_shape_applies_to_the_german_edition_only(self):
        self.assertFalse(title_verdict("Konzern streicht 1300 Jobs", "fr")[0])


if __name__ == "__main__":
    unittest.main()
