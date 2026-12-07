"""Fixture coverage of the tracker-only signup provider flag."""
import json
import subprocess
import unittest
from pathlib import Path

from test_digest_subscription import _php


ROOT = Path(__file__).resolve().parents[2]
SUBSCRIBE = ROOT / "wordpress-plugin/ai-layoff-tracker/includes/subscribe.php"
HARNESS = Path(__file__).parent / "fixtures/digest_signup_provider_harness.php"
UUID = "aaaaaaaa-1111-4222-8333-bbbbbbbbbbbb"


class TestDigestSignupProvider(unittest.TestCase):
    def run_form(self, flag="on", uuid=UUID, **case):
        php = _php()
        if not php:
            self.skipTest("PHP CLI required for the signup handler fixture")
        proc = subprocess.run(
            [php, str(HARNESS), str(SUBSCRIBE), "", flag, uuid, json.dumps(case)],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        return json.loads(proc.stdout)

    def test_default_and_explicit_off_use_wordpress_double_opt_in(self):
        for flag in ("default", "off"):
            with self.subTest(flag=flag):
                result = self.run_form(flag)
                self.assertIn('value="alt_digest_subscribe"', result["form"])
                self.assertNotIn('name="alt_digest_listmonk"', result["form"])
                self.assertIn('name="alt_list_talent"', result["form"])
                self.assertIn("Brevo", result["form"])
                self.assertEqual(result["requests"], [])
                self.assertEqual(result["row"]["status"], "pending")
                self.assertEqual(len(result["mail"]), 1)
                self.assertEqual(result["notice"], "check")

    def test_pilot_posts_one_configured_uuid_without_credentials_or_local_email(self):
        result = self.run_form(attempts=2, uuid=UUID.upper())
        self.assertIn('name="alt_digest_listmonk" value="1"', result["form"])
        self.assertIn("Layoffs: verified layoffs, headline totals and the largest cuts.", result["form"])
        self.assertIn('/ai-layoff-tracker/editions/#alt-digest', result["form"])
        self.assertNotIn('name="alt_list_talent"', result["form"])
        self.assertNotIn('name="alt_partners"', result["form"])
        request, = result["requests"]
        self.assertEqual(request["url"], "https://email.dakotta.com/api/public/subscription")
        self.assertEqual(request["args"]["redirection"], 0)
        self.assertNotIn("Authorization", request["args"]["headers"])
        self.assertEqual(json.loads(request["args"]["body"]), {
            "email": "reader@example.test", "list_uuids": [UUID],
        })
        self.assertIsNone(result["row"])
        self.assertEqual(result["mail"], [])
        self.assertEqual(result["notice"], "listmonk-check")
        self.assertNotIn('class="alt-digest-form"', result["terminal"])
        self.assertEqual(result["query"]["utm_source"], "fixture")
        self.assertEqual(result["query"]["utm_campaign"], "signup")

    def test_other_placements_and_cached_pilot_form_on_rollback(self):
        for context in ("talent", "editions", "post"):
            with self.subTest(context=context):
                result = self.run_form(context=context)
                self.assertEqual(result["notice"], "check")
                self.assertEqual(result["requests"], [])
        result = self.run_form("off", post={"alt_digest_listmonk": "1"})
        self.assertEqual(result["notice"], "expired")
        self.assertEqual(result["requests"], [])
        self.assertEqual(result["mail"], [])

    def test_invalid_inputs_do_not_call_either_provider(self):
        for post, notice in (
            ({"alt_digest_nonce": "invalid"}, "expired"),
            ({"alt_digest_nonce": "nonce-alt_digest_subscribe"}, "expired"),
            ({"alt_website": "filled"}, "spam"),
            ({"alt_email": "invalid"}, "email"),
            ({"alt_list_layoff": ""}, "lists"),
            ({"alt_list_talent": "1"}, "lists"),
            ({"alt_partners": "1"}, "lists"),
            ({"alt_freq": "daily"}, "lists"),
            ({"alt_place": "US:San Francisco"}, "places"),
            ({"alt_other_places": "[]"}, "places"),
        ):
            with self.subTest(post=post):
                result = self.run_form(post=post)
                self.assertEqual(result["notice"], notice)
                self.assertEqual(result["requests"], [])
                self.assertEqual(result["mail"], [])
                self.assertIsNone(result["row"])

    def test_missing_or_invalid_uuid_fails_closed(self):
        for uuid in ("", "9", UUID + "\n"):
            with self.subTest(uuid=uuid):
                result = self.run_form(uuid=uuid)
                self.assertEqual(result["notice"], "mail")
                self.assertEqual(result["requests"], [])
                self.assertEqual(result["mail"], [])

    def test_listmonk_response_can_report_double_opt_in(self):
        response = {"code": 200, "body": '{"data":{"has_optin":true}}'}
        self.assertEqual(self.run_form(response=response)["notice"], "listmonk-check")

    def test_failed_calls_can_retry_without_falling_back_to_brevo(self):
        for response in ("transport", {"code": 429, "body": '{"data":true}'},
                         {"code": 200, "body": '{"data":{"has_optin":false}}'},
                         {"code": 200, "body": "<html>unexpected</html>"}):
            with self.subTest(response=response):
                failed = self.run_form(response=response)
                self.assertEqual(failed["notice"], "mail")
                self.assertEqual(failed["mail"], [])
                self.assertIsNone(failed["row"])
                retried = self.run_form(response=response, attempts=2, recover=True)
                self.assertEqual(retried["notice"], "listmonk-check")
                self.assertEqual(len(retried["requests"]), 2)
