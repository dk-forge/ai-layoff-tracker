"""Furloughs, idling, hiring freezes and "no layoffs" are not job cuts (todo#3941).

Rows 188475 (ServiceNow 9,500) and 188490 (ArcelorMittal Krivoi Rog 11,000) were
stored as layoffs and trashed on 8 Dec (todo#3938). The sentences below are
MODELLED on the two reports (Calcalist 1 Dec, Kyiv Independent 29 Nov) in the
shape that matters, not copied from them; this suite is offline.
"""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.modules.setdefault("openai", SimpleNamespace())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _requests_stub import install as _install_requests  # noqa: E402
_install_requests()

from extractor import finalize_extraction  # noqa: E402
from idle_guard import count_is_idle, idle_rows  # noqa: E402

SERVICENOW = ("ServiceNow has sent 9,500 employees home on partial pay while it "
              "reviews its Israeli operations, the company said.")
ARCELOR = ("ArcelorMittal Kryvyi Rih idled 11,000 workers, who were sent home on "
           "two-thirds pay after the plant lost power.")
FREEZE = "Acme froze hiring, avoiding 2,000 new hires this year."
NO_LAYOFFS = "Acme said it will not lay off any of its 5,000 employees."
MIXED = "Acme will lay off 1,200 workers and furlough 300 more."
REAL = "Acme will lay off 1,200 workers, citing weak demand."


def _entry(text):
    return {"raw_text": text, "filing_date": "2026-12-01", "source_type": "news",
            "source_name": "Example", "source_url": "https://example.test/a",
            "verification_level": "bronze"}


def _parsed(count, company="Acme"):
    return {"is_layoff_event": True, "company_name": company, "job_count": count,
            "job_count_max": count, "layoff_date": "2026-12-01", "confidence": 50,
            "ai_causation": "unknown", "ai_language": None, "reason_tags": []}


class IdlingIsNotACut(unittest.TestCase):
    def test_the_two_trashed_shapes_are_refused(self):
        for count, text, name in ((9500, SERVICENOW, "ServiceNow"),
                                  (11000, ARCELOR, "ArcelorMittal")):
            self.assertTrue(count_is_idle(count, text), name)
            self.assertIsNone(finalize_extraction(_parsed(count, name), _entry(text)), name)

    def test_hiring_freeze_and_no_layoff_statements_are_refused(self):
        self.assertTrue(count_is_idle(2000, FREEZE))
        self.assertTrue(count_is_idle(5000, NO_LAYOFFS))

    def test_a_temporary_suspension_scheme_is_refused(self):
        # todo#4115: Ford Spain, 4,205 workers in an ERTE for 2027 (RTVE, 9 Dec).
        es = ("Ford negocia un expediente de regulacion temporal de empleo (ERTE) "
              "que afectaria a 4.205 trabajadores de Almussafes durante 2027.")
        en = "Ford will put 4,205 workers on a temporary suspension scheme (ERTE) next year."
        self.assertTrue(count_is_idle(4205, es))
        self.assertTrue(count_is_idle(4205, en))
        self.assertTrue(count_is_idle(4205, "Ford announced temporary layoffs for 4,205 workers under an ERTE."))
        self.assertFalse(count_is_idle(1200, "Ford announced temporary layoffs for 300 workers and will lay off 1,200 workers permanently."))
        self.assertFalse(count_is_idle(900, "VW streicht 900 Stellen und meldet Kurzarbeit fuer 300 an, ein ERTE-aehnliches Modell."))
        # A real Spanish or French dismissal plan beside an ERTE still counts (review of #872).
        self.assertFalse(count_is_idle(1200, "Ford presenta un ERE de extincion para 1.200 trabajadores y un ERTE para 300."))
        self.assertFalse(count_is_idle(1200, "Ford anuncia el despido de 1.200 trabajadores y un ERTE para 300."))
        self.assertFalse(count_is_idle(1200, "Ford annonce un PSE avec 1 200 licenciements et un ERTE pour 300."))
        # cassa integrazione / chomage partiel are NOT idling words: often a step before dismissal (Seli Overseas, 188163).
        self.assertFalse(count_is_idle(300, "Terzo valico: l'Inps non paghera la cassa integrazione ai 300 lavoratori"))
        # A real dismissal plan beside an ERTE still counts.
        self.assertFalse(count_is_idle(1200, "The firm will lay off 1,200 workers and run an ERTE for 300."))

    def test_a_scheme_named_in_the_headline_covers_a_later_count_sentence(self):
        # Ford Spain row 189039 (todo#4112 line 4115): ERTE in the headline, the
        # count in a later sentence that names no scheme.
        es = ("Nuevo ERTE en Ford Almussafes: prevé un máximo de 70 días de parón en 2027. "
              "La medida afectará a los 4.200 trabajadores de la planta. El pacto establece "
              "que percibirán el 90% del salario.")
        self.assertTrue(count_is_idle(4200, es))
        # A real cut ANYWHERE in the text keeps the count.
        self.assertFalse(count_is_idle(4200, es + " Además, la empresa presenta un ERE de extinción."))
        self.assertFalse(count_is_idle(4200, "Ford plans an ERTE for 300. Ford will lay off 4,200 workers."))
        # Real cuts worded with verbs the _REAL list lacks keep the count (review of #877).
        for cut in ("Ford will shed 4,200 jobs.", "Ford will axe 4,200 positions.",
                    "Ford will slash 4,200 jobs.", "Ford will cut its workforce by 4,200.",
                    "Ford will reduce headcount by 4,200.", "Ford reducirá la plantilla en 4.200 trabajadores.",
                    "Ford prevé un ajuste de plantilla de 4.200 personas.",
                    "Ford anuncia el cierre de la planta con 4.200 trabajadores.",
                    "Ford ofrece bajas incentivadas a 4.200 trabajadores."):
            self.assertFalse(count_is_idle(4200, "Ford negocia un ERTE para otra planta. " + cut), cut)
        for cut in ("Eliminará 4.200 puestos.", "Ford will trim 4,200 roles.", "Ford will downsize by 4,200 roles.",
                    "Ford will scrap 4,200 roles.", "Ford will drop 4,200 roles.",
                    "Ford is shrinking its staff by 4,200.", "La reestructuración afectará a 4.200 trabajadores.",
                    "The restructuring affects 4,200 workers.", "Saldrán 4.200 trabajadores.",
                    "Ford suprimirá 4.200 empleos.", "Ford has 4,200 workers at the plant."):
            self.assertFalse(count_is_idle(4200, "Ford negocia un ERTE para otra planta. " + cut), cut)
        # A scheme buried far from the lead does not cover the count.
        self.assertFalse(count_is_idle(4200, "Ford informa de resultados. " + "x " * 120 + "Hay un ERTE. Afectará a 4.200 trabajadores."))
        # No scheme word at all: untouched.
        self.assertFalse(count_is_idle(4200, "Ford anuncia cambios. La medida afectará a los 4.200 trabajadores."))

    def test_a_real_cut_beside_a_furlough_still_counts(self):
        self.assertFalse(count_is_idle(1200, MIXED))
        row = finalize_extraction(_parsed(1200), _entry(MIXED))
        self.assertIsNotNone(row)
        self.assertEqual(row["job_count"], 1200)

    def test_an_ordinary_layoff_is_untouched(self):
        self.assertFalse(count_is_idle(1200, REAL))
        self.assertIsNotNone(finalize_extraction(_parsed(1200), _entry(REAL)))

    def test_an_explicit_cut_after_a_freeze_still_counts(self):
        self.assertFalse(count_is_idle(1200, "Acme will cut 1,200 jobs following a hiring freeze."))

    def test_a_layoff_in_a_neighbouring_sentence_does_not_rescue_a_furlough(self):
        self.assertTrue(count_is_idle(1200, "Acme furloughed 1,200 employees. It announced layoffs last year."))

    def test_a_decimal_is_not_a_sentence_end(self):
        self.assertTrue(count_is_idle(1200, "Revenue fell 1.5% and Acme furloughed 1,200 employees on partial pay."))

    def test_a_count_absent_from_the_text_is_not_idle(self):
        self.assertFalse(count_is_idle(777, SERVICENOW))
        self.assertFalse(count_is_idle(0, SERVICENOW))


class StoredRowSweep(unittest.TestCase):
    def test_rows_whose_receipt_reads_as_idling_are_listed(self):
        rows = [{"id": 1, "job_count": 9500, "excerpt": SERVICENOW},
                {"id": 2, "job_count": 1200, "excerpt": REAL},
                {"id": 3, "job_count": 1200, "excerpt": MIXED},
                {"id": 4, "job_count": "x", "excerpt": SERVICENOW},
                {"id": 5, "job_count": 50, "excerpt": ""}]
        self.assertEqual([r["id"] for r in idle_rows(rows)], [1])


if __name__ == "__main__":
    unittest.main()


import data_integrity as di  # noqa: E402


class TheInvariant(unittest.TestCase):
    def _run(self, body):
        import json
        from datetime import date

        def fetch(url, timeout):
            if isinstance(body, Exception):
                raise body
            return json.dumps(body).encode()
        return di.IdleCountInvariant().run(di.Ctx(fetch, 5, "cb", today=date(2026, 12, 12)))

    def test_fails_on_a_stored_furlough_and_names_the_row(self):
        res = self._run({"data": [{"id": 188475, "job_count": 9500, "excerpt": SERVICENOW}], "total": 1})
        self.assertEqual(res.state, di.FAIL)
        self.assertIn("188475", res.detail)

    def test_passes_on_ordinary_rows(self):
        res = self._run({"data": [{"id": 1, "job_count": 1200, "excerpt": REAL}], "total": 1})
        self.assertEqual(res.state, di.PASS)

    def test_unknown_when_unreadable_or_empty(self):
        self.assertEqual(self._run(OSError("refused")).state, di.UNKNOWN)
        self.assertEqual(self._run({"data": [], "total": 0}).state, di.UNKNOWN)
