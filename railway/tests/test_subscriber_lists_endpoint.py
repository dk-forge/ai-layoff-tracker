"""POST /layoffs/v1/subscriber-lists: the app asks which lists a verified email has.

Pinned because each failure is silent: the route must be key gated (it answers
for any address), must be POST (the address is never in a URL), must answer
only for a CONFIRMED row, and must never return a token, id or timestamp.
"""
import os
import re

SRC = open(os.path.join(os.path.dirname(__file__), "..", "..", "wordpress-plugin",
                        "ai-layoff-tracker", "includes", "subscribe.php"), encoding="utf-8").read()
ROUTE = re.search(r"register_rest_route\('layoffs/v1', '/subscriber-lists', array\((.*?)\)\);", SRC, re.S).group(1)
FUNC = re.search(r"function alt_api_subscriber_lists\(\$request\) \{(.*?)\n\}\n", SRC, re.S).group(1)


def test_route_is_post_and_key_gated_and_fails_closed():
    assert "'methods'             => 'POST'" in ROUTE
    assert "alt_api_permission" in ROUTE and "__return_false" in ROUTE


def test_only_a_confirmed_row_answers():
    assert "=== 'confirmed'" in FUNC


def test_answer_carries_lists_and_frequency_only_and_is_never_cached():
    assert "confirm_token" not in FUNC and "unsub_token" not in FUNC
    assert "$row['id']" not in FUNC and "created_at" not in FUNC
    assert "no-store" in FUNC
    assert "array('lists' => $lists)" in FUNC
