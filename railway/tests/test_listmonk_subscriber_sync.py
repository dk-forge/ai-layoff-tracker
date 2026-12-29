"""The Listmonk contact mirror of digest subscribers (owner decision 2026-12-03).

wp_alt_subscribers stays the source of truth and runs its own double opt-in;
Listmonk is a copy. These tests RUN the real subscribe / confirm / unsubscribe
handlers plus includes/listmonk-sync.php through
tests/fixtures/listmonk_sync_harness.php with Listmonk replaced by a recording
fake. Held here: a pending row never reaches Listmonk; a confirmed row is
created already confirmed (no second opt-in email) on exactly the lists it
took (layoff 9, talent 16, ATR Blog 4); daily and partner offers are tags; an
existing contact keeps its attributes; unsubscribe leaves the lists and never
creates a contact; any API failure leaves the flow untouched and never logs an
address; credentials come only from wp-config constants.
"""
import json
import os
import subprocess
import unittest
from shutil import which

HERE = os.path.dirname(__file__)
INC = os.path.abspath(os.path.join(
    HERE, "..", "..", "wordpress-plugin", "ai-layoff-tracker", "includes"))
HARNESS = os.path.join(HERE, "fixtures", "listmonk_sync_harness.php")
PHP = which("php")
LAYOFF, TALENT, BLOG = 9, 16, 4


def _writes(calls):
    return [c for c in calls if c["method"] != "GET"]


@unittest.skipUnless(PHP, "php not installed")
class ListmonkMirror(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        proc = subprocess.run(
            [PHP, HARNESS, os.path.join(INC, "subscribe.php"),
             os.path.join(INC, "digest-api.php"), os.path.join(INC, "listmonk-sync.php")],
            capture_output=True, text=True, timeout=60)
        assert proc.returncode == 0, proc.stderr or proc.stdout
        cls.o = json.loads(proc.stdout)

    def test_pending_is_never_sent(self):
        self.assertEqual(self.o["pending_signup"], "check")
        self.assertEqual(self.o["pending_calls"], [])

    def test_confirmed_new_contact_is_created_preconfirmed_on_its_list(self):
        w = _writes(self.o["confirm_calls"])
        self.assertEqual(len(w), 1)
        self.assertEqual(w[0]["method"], "POST")
        self.assertEqual(w[0]["path"], "/api/subscribers")
        b = w[0]["body"]
        self.assertTrue(b["preconfirm_subscriptions"])
        self.assertEqual(b["lists"], [LAYOFF])
        self.assertEqual(b["attribs"]["brand"], "layoff-tracker")
        self.assertEqual(b["attribs"]["source"], "tracker-form")
        self.assertIn("daily-preference", b["attribs"]["tags"])
        self.assertNotIn("partner-offers", b["attribs"]["tags"])
        self.assertTrue(all(c["timeout"] <= 5 for c in self.o["confirm_calls"]))

    def test_auth_header_and_browser_user_agent(self):
        h = self.o["confirm_calls"][0]["headers"]
        self.assertEqual(h["Authorization"], "token trackers-signup-test:secret-token")
        self.assertTrue(h["User-Agent"].startswith("Mozilla/5.0"))

    def test_talent_articles_and_partner_tag(self):
        b = _writes(self.o["b_calls"])[0]["body"]
        self.assertEqual(sorted(b["lists"]), sorted([TALENT, BLOG]))
        self.assertIn("partner-offers", b["attribs"]["tags"])

    def test_existing_contact_gets_list_membership_only(self):
        w = _writes(self.o["existing_calls"])
        self.assertTrue(w)
        self.assertTrue(all(c["method"] == "PUT" and c["path"] == "/api/subscribers/lists" for c in w))
        add = w[0]["body"]
        self.assertEqual((add["action"], add["ids"], add["target_list_ids"], add["status"]),
                         ("add", [77], [LAYOFF], "confirmed"))
        self.assertTrue(all("attribs" not in (c["body"] or {}) for c in w))

    def test_lookup_uses_search_never_the_sql_query_parameter(self):
        gets = [c for c in self.o["existing_calls"] if c["method"] == "GET"]
        self.assertTrue(gets)
        for c in gets:
            self.assertIn("search=", c["query"])
            self.assertNotIn("query=", c["query"].replace("search=", ""))

    def test_a_near_match_is_never_taken_for_the_address(self):
        add = [c for c in self.o["existing_calls"] if c["method"] == "PUT"][0]["body"]
        self.assertNotIn(999999, add["ids"])

    def test_plus_addressed_contact_is_found_despite_regex_search(self):
        self.assertEqual(self.o["find_plus+tag@example.com"], [301, 200])

    def test_contact_beyond_the_first_page_of_matches_is_found(self):
        self.assertEqual(self.o["find_pagemany@example.com"], [302, 200])

    def test_absent_contact_is_not_found(self):
        self.assertEqual(self.o["find_absent"], [0, 200])

    def test_confirmed_preferences_segment_countries_without_exporting_suggestions(self):
        expected = {"place": "DE", "city": "", "metro": "", "state": "", "country": "DE", "region": "europe",
                    "other_places": ["US-CA"], "industry": "agriculture", "role": "other"}
        self.assertEqual(self.o["new_segments"][0]["body"]["attribs"]["tracker_signup"], expected)
        patch = self.o["existing_segments"][-1]
        self.assertEqual(patch["method"], "PATCH")
        self.assertEqual(patch["path"], "/api/subscribers/88")
        self.assertEqual(patch["body"], {"attribs": {"tracker_signup": expected}})
        self.assertNotIn("Fixture role", json.dumps(self.o["existing_segments"]))

    def test_unsubscribe_leaves_every_list_and_creates_nothing(self):
        w = _writes(self.o["unsub_calls"])
        self.assertEqual(len(w), 1)
        self.assertEqual(w[0]["body"]["action"], "unsubscribe")
        self.assertEqual(sorted(w[0]["body"]["target_list_ids"]), sorted([LAYOFF, TALENT, BLOG]))
        self.assertEqual(w[0]["body"]["ids"], [66])

    def test_api_failures_never_break_the_flow_or_log_an_address(self):
        for k in ("fail_http", "fail_transport", "fail_throw"):
            self.assertEqual(self.o[k][1], "confirmed", k)
        self.assertGreaterEqual(self.o["status_option"]["counts"]["failed"], 3)
        self.assertFalse(self.o["logs_have_address"])

    def test_failed_opt_out_is_retried_until_the_mirror_confirms(self):
        out = self.o
        self.assertEqual(out["retry_queue_after_failure"], [out["retry_row_id"]])
        self.assertEqual(out["retry_while_down"]["retried"], 1)
        self.assertEqual(out["retry_while_down"]["cleared"], 0)
        self.assertEqual(out["retry_when_up"]["cleared"], 1)
        unlinks = [c for c in out["retry_when_up_writes"] if c["body"] and c["body"].get("action") == "unsubscribe"]
        self.assertEqual(len(unlinks), 1)
        self.assertEqual(out["retry_queue_after_success"], [])
        self.assertFalse(out["retry_queue_has_address"])

    def test_queued_opt_out_survives_a_resignup_and_concurrent_failures(self):
        out = self.o
        self.assertEqual(out["resign_status"], "pending")
        unlinks = [c for c in out["resign_writes"] if c["body"] and c["body"].get("action") == "unsubscribe"]
        self.assertEqual(len(unlinks), 1)
        self.assertEqual(out["resign_queue"], [])
        self.assertEqual(out["two_queued"], 2)
        self.assertTrue(out["lock_released"])

    def test_backfill_only_walks_confirmed_rows(self):
        b = self.o["backfill"]
        self.assertGreaterEqual(b["processed"], 1)
        self.assertIsNone(b["next_after_id"])


@unittest.skipUnless(PHP, "php not installed")
class NoConfig(unittest.TestCase):
    def test_unconfigured_is_a_silent_noop(self):
        code = ("define('ABSPATH','/x');function add_action(){}function get_option($k,$d=false){return $d;}"
                "function update_option($k,$v,$a=false){$GLOBALS['o']=$v;}"
                "require '%s';echo alt_listmonk_sync_row(array('email'=>'a@b.co','status'=>'confirmed','consent_layoff'=>1));"
                "echo $GLOBALS['o']['last_result'];" % os.path.join(INC, "listmonk-sync.php"))
        out = subprocess.run([PHP, "-r", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.stdout, "unconfiguredunconfigured", out.stderr)


@unittest.skipUnless(PHP, "php not installed")
class ConfigRoute(unittest.TestCase):
    def _run(self, body):
        code = ("define('ABSPATH','/x');function add_action(){}"
                "$GLOBALS['o']=array();"
                "function get_option($k,$d=false){return $GLOBALS['o'][$k]??$d;}"
                "function update_option($k,$v,$a=false){$GLOBALS['o'][$k]=$v;}"
                "class WP_REST_Response{public $data;public $status;function __construct($d,$s){$this->data=$d;$this->status=$s;}}"
                "class Req{function get_method(){return 'POST';}function get_body(){return %s;}}"
                "require '%s';$r=alt_api_listmonk_config(new Req());"
                "echo json_encode(array($r->status,$r->data,alt_listmonk_config()!==null));"
                % (json.dumps(body), os.path.join(INC, "listmonk-sync.php")))
        out = subprocess.run([PHP, "-r", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout, json.loads(out.stdout)

    def test_valid_credentials_are_stored_and_never_echoed(self):
        raw, (status, data, configured) = self._run(
            json.dumps({"url": "https://email.example.test/", "user": "u", "token": "tok-123"}))
        self.assertEqual((status, data["ok"], data["configured"], configured), (200, True, True, True))
        self.assertNotIn("tok-123", raw)

    def test_http_url_or_missing_token_is_refused(self):
        for body in ({"url": "http://email.example.test", "user": "u", "token": "t"},
                     {"url": "https://email.example.test", "user": "u", "token": ""}):
            _, (status, data, configured) = self._run(json.dumps(body))
            self.assertEqual((status, data["ok"], configured), (400, False, False))


if __name__ == "__main__":
    unittest.main()
