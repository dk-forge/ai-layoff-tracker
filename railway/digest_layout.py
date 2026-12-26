"""How the digest looks when it lands, and when it is passed on.

THE ONE CONSTRAINT EVERYTHING ELSE FOLLOWS FROM.

Gmail, Outlook.com and most webmail delete `<head>` and every `<style>` block
when a message is forwarded or quoted. A digest read by recruiters and
journalists gets forwarded constantly, so a design that lives in a stylesheet
is a design that exists only in the first inbox it reaches. Every rule below
is one inline style attribute on the element that needs it, and this module
emits NO style block at all. There is nothing for a forward to take away.

That is not a preference, it is checkable, and
tests/test_digest_email_layout.py deletes the head and every style block and
asserts the message is byte for byte the same one.

WHY TABLES.

Outlook on Windows renders mail through Word. Word has no flexbox, no grid and
no CSS positioning. So the shell is two nested presentational tables: an outer
one that paints the page, and an inner one that is `width="100%"` with a
`max-width:600px` cap. That is fluid on a phone and capped on a desktop
without a media query. Media queries also die on a forward, so none of them
may be load bearing here, and none are used.

WHAT THIS MODULE MAY NOT DO.

It may not produce a number. Every figure in a digest is composed by the site
through its own public endpoints (includes/subscribe.php), and a second place
that derives one is a second place that can be wrong. This file receives
already rendered section parts and gives them typography, a shell, a
preheader and a subject. Where it needs a word of its own it takes it from the
section's own first line, rather than from a table of names kept here that
could drift from what the site calls things.

The privacy promise is unchanged: no image, no pixel, no CSS url(), no remote
asset of any kind. `digest_transport.assert_message_is_clean` enforces it, and
this module is written to pass it unmodified rather than to be excused from it.
"""
from __future__ import annotations

import datetime
import re
import textwrap
from html import escape

from postal_address import postal_address

# ---------------------------------------------------------------------------
# The palette
#
# Every colour is declared on the element, never inherited. Many clients
# invert a light message, so each pair has to work twice: the test checks
# 4.5:1 against the card AND against the inverted card. That is why the muted
# grey is darker than it first looks. A mid grey that reads well on white is
# still a mid grey once the background turns black.
# ---------------------------------------------------------------------------
# SHARED SPEC (owner decision 2026-10-15): every colour and the font stack come
# from email_theme, which the sibling tracker carries byte for byte.
import email_theme

PAGE_BG = email_theme.PANEL
CARD_BG = email_theme.BACKGROUND
RULE = email_theme.BORDER
INK = email_theme.INK
MUTED = email_theme.MUTED
LINK = email_theme.ACCENT
PILL_BG = email_theme.PILL_BG

FONT = email_theme.FONT

PRODUCT = "AI Layoff Tracker"
# Mirror of ALT_CAREER_INSIGHTS in includes/subscribe.php.
CAREER_INSIGHTS = "Career Insights from Ask The Recruiter"
WIDTH_PX = 600
TEXT_WIDTH = 72
# THE ONE NAME, and it is the same string the sender identity uses. The owner
# saw the masthead read "Ask The Recruiter Trackers" in iCloud while the From
# line read "Ask The Recruiter", which is two names for one brand inside a
# single message. digest_transport.SENDER_NAME is the authority; this reads it
# so the two cannot drift, and the import is local to keep the layout module
# free of a hard dependency on the transport at import time.
def _brand():
    try:
        from digest_transport import SENDER_NAME
        return SENDER_NAME
    except Exception:
        return "Ask The Recruiter"


BRAND = _brand()

MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")

# The longest preheader a client shows. A snippet longer than this is REPLACED
# rather than cut, because cutting one mid figure publishes a wrong number in
# the one line of the message most people ever read.
#
# 140 AND NOT 130, measured rather than assumed. The owner's Gmail DESKTOP
# screenshot showed roughly 140 characters of snippet, against the ~100 this
# was written for, so both truncated rows ran past the end of our preview and
# into the body: "... across 73 companies. Ask The Recruiter.c..." is the
# masthead, scraped because there was nothing left of ours to show.
PREHEADER_MAX = 140

# ---------------------------------------------------------------------------
# THE TYPE SCALE, AND THE ONLY PLACE A FONT SIZE IS CHOSEN (owner, 2026-10-19:
# "still various text sizes and styles"). Before this, the two editions used
# twelve sizes between them (11 to 40px), several of them one pixel apart, so
# the eye read noise rather than hierarchy. Five steps now, and every style in
# this file, digest_design.py and the masthead reads one of them.
# test_digest_type_scale.py renders both editions and fails on any other size,
# so a stray 15px cannot creep back in. The two exempt values are not type:
# 0 on a table-bar cell and 1px in the hidden preheader.
# ---------------------------------------------------------------------------
# EMAIL REDESIGN 2026-10-28 (owner OK, "yes please"): THREE sizes plus the
# big number. Five steps still read as five styles on a phone, so the title
# and the section headings now share the HEADLINE size, every item and body
# line is ITEM size, and notes, pills and captions are SMALL. TYPE_TITLE and
# TYPE_HEADING are kept as names so callers do not change, at one value.
TYPE_HEADLINE = 20  # the edition title and every section heading
TYPE_ITEM = 16      # body text and every item title
TYPE_SMALL = 13     # notes, captions, pills, source/date metadata, footer
TYPE_STAT = 32      # the big number; two still fit side by side at 360px
TYPE_TITLE = TYPE_HEADLINE
TYPE_HEADING = TYPE_HEADLINE
TYPE_BODY = TYPE_ITEM
TYPE_SCALE = (TYPE_HEADLINE, TYPE_ITEM, TYPE_SMALL, TYPE_STAT)

# ---------------------------------------------------------------------------
# Typography for the parts the site composed
#
# The site emits its own small inline margins. These replace them, so the two
# do not have to agree and a change here does not need a plugin deploy. Only
# the presentation is touched: no text, no figure and no href is rewritten.
# ---------------------------------------------------------------------------
TAG_STYLES = {
    "h2": (f"margin:0 0 12px;font-family:{FONT};font-size:{TYPE_TITLE}px;line-height:1.25;"
           f"font-weight:700;letter-spacing:-0.01em;color:{INK};"),
    # A thick brand rule above every content heading (owner, 2026-11-19).
    "h3": (f"margin:26px 0 8px;padding-top:16px;border-top:3px solid {email_theme.DIVIDER};font-family:{FONT};font-size:{TYPE_HEADING}px;line-height:1.3;"
           f"font-weight:700;letter-spacing:0.01em;color:{INK};"),
    # Geography headings under a list (todo#3364): region, then country.
    "h4": (f"margin:18px 0 4px;font-family:{FONT};font-size:{TYPE_ITEM}px;line-height:1.3;"
           f"font-weight:700;letter-spacing:0.02em;color:{INK};"),
    "h5": (f"margin:10px 0 2px;font-family:{FONT};font-size:{TYPE_ITEM}px;line-height:1.3;"
           f"font-weight:600;color:{INK};"),
    "p": (f"margin:0 0 14px;font-family:{FONT};font-size:{TYPE_BODY}px;line-height:1.6;"
          f"color:{INK};"),
    # A LIST ROW LOOKS LIKE A TABLE ROW (owner, 2026-10-19). The talent
    # edition's item lists were bullets while the layoff edition's were ruled
    # table rows, so the two editions read as two designs. Same padding, same
    # rule, same size as the `label` cell below; no bullet.
    # BULLETS AGAIN (owner, 2026-11-19, todo#2763): the tracker editions read
    # as a wall of paragraphs; a bulleted item list is easier to scan.
    "ul": "margin:0 0 14px;padding:0 0 0 20px;list-style:disc outside;",
    "ol": "margin:0 0 14px;padding:0;list-style:none;",
    "li": (f"margin:0;padding:7px 0;font-family:{FONT};font-size:{TYPE_BODY}px;"
           f"line-height:1.4;color:{INK};border-bottom:1px solid {RULE};"),
    "a": f"color:{LINK};text-decoration:underline;",
    # An article cover (todo#2763): fluid to the card, never wider than 600.
    "img": ("display:block;width:100%;max-width:600px;height:auto;border:0;"
            "border-radius:8px;margin:0 0 12px;"),
    "strong": f"font-weight:700;color:{INK};",
    "em": f"font-style:italic;color:{INK};",
    # The ranked lists. A bullet list cannot align a column of figures, and an
    # unaligned column is the thing a reader has to work at. Two cells, the
    # number right aligned by the `align` ATTRIBUTE rather than by CSS, because
    # Word honours the attribute and ignores half the properties.
    "table": ("width:100%;border-collapse:collapse;margin:0 0 14px;"
              "mso-table-lspace:0;mso-table-rspace:0;"),
    "tr": "",
    "td": (f"padding:7px 0;font-family:{FONT};font-size:{TYPE_BODY}px;line-height:1.4;"
           f"color:{INK};border-bottom:1px solid {RULE};vertical-align:top;"),
}

# ---------------------------------------------------------------------------
# Variants: the site says WHAT a line is, this file says how it looks
#
# The composer marks a line with `data-alt="stat"` and never with a colour or
# a size. So the one place that decides what a headline figure looks like is
# this file, and the one place that decides which figure is a headline is the
# site. The attribute is REMOVED once it has been read: it has no meaning in a
# mail client, and an attribute nobody consumes is a loose end a reader's
# client gets to interpret.
#
# `tabular-nums` is a hint, not a mechanism. Word ignores it and the columns
# still line up, because the alignment is done by the table.
# ---------------------------------------------------------------------------
VARIANT_STYLES = {
    ("a", "match-cta"): (f"display:inline-block;max-width:100%;box-sizing:border-box;min-height:44px;"
                         f"background-color:{email_theme.ACCENT};color:{email_theme.BUTTON_TEXT};"
                         f"font-family:{FONT};font-size:16px;font-weight:700;line-height:1.25;"
                         f"text-decoration:none;padding:12px 22px;border-radius:{email_theme.RADIUS_PX}px;"),
    # ------------------------------------------------------------------
    # The edition furniture, added 2026-08-19 when the weekly digest was
    # rebuilt as an edition. The owner read a live send and said the whole
    # thing was confusing, and the fault was that it had no editorial spine:
    # it opened on a figure, not on a story, and nothing told a reader what had
    # happened before it started qualifying it.
    #
    # DATELINE, LEAD, WHY. A newspaper's grammar, and each has a different job,
    # so each gets a different weight. The dateline is small print that says
    # which edition this is. The lead is the biggest body text in the message,
    # because it is the two lines a reader is allowed to stop after. The "why
    # it matters" line is Axios's, and it is set in ink rather than grey with a
    # rule above it so a skimmer's eye stops on it.
    # ------------------------------------------------------------------
    ("p", "dateline"): (f"margin:0 0 14px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                        f"line-height:1.5;letter-spacing:0.04em;"
                        f"text-transform:uppercase;color:{MUTED};"),
    ("p", "lead"): (f"margin:0 0 10px;font-family:{FONT};font-size:{TYPE_ITEM}px;"
                    f"line-height:1.5;font-weight:600;color:{INK};"),
    # A section's own opening line, below the lead's weight. It frames a block
    # rather than opening the edition.
    ("p", "standfirst"): (f"margin:0 0 10px;font-family:{FONT};font-size:{TYPE_BODY}px;"
                          f"line-height:1.5;color:{INK};"),
    ("p", "why"): (f"margin:0 0 20px;padding:10px 0 0;font-family:{FONT};"
                   f"font-size:{TYPE_BODY}px;line-height:1.55;color:{INK};"
                   f"border-top:1px solid {RULE};"),
    # A single derived observation that earns its own line rather than a clause
    # at the end of another sentence. "Technology is ninth, at 1%" was set as
    # grey small print inside the composition note; the owner picked it out of
    # the delivered email as the most striking thing in it.
    ("p", "finding"): (f"margin:0 0 14px;font-family:{FONT};font-size:{TYPE_BODY}px;"
                       f"line-height:1.5;font-weight:700;color:{INK};"),
    # ------------------------------------------------------------------
    # TWO HEADLINE FIGURES SIDE BY SIDE. The owner asked for the United States
    # and worldwide together rather than one of them, so they are two cells of
    # one presentational table at 50% each: equals, not a total and a subtotal.
    #
    # 28px AND NOT THE 34px OF A LONE STAT. At 375px the card is about 295px
    # wide inside its padding, so each cell is roughly 147px, and a seven
    # character figure at 34px does not fit that. This is measured against the
    # widest figure the tracker has ever published rather than against the
    # current week.
    # ------------------------------------------------------------------
    ("td", "pair-left"): (f"padding:6px 12px 10px 0;font-family:{FONT};"
                          f"vertical-align:top;width:50%;"),
    ("td", "pair-right"): (f"padding:6px 0 10px 12px;font-family:{FONT};"
                           f"vertical-align:top;width:50%;"),
    ("p", "stat-pair"): (f"margin:0 0 4px;font-family:{FONT};font-size:{TYPE_STAT}px;"
                         f"line-height:1.1;font-weight:700;"
                         f"letter-spacing:-0.02em;color:{INK};"
                         f"font-variant-numeric:tabular-nums;"),
    # The change on the previous week. The glyph is U+25B2 or U+25BC, geometric
    # characters every client draws as text; an emoji here would be a coloured
    # picture in half of them and a box in the other half. The DIRECTION IS ALSO
    # IN THE WORD beside it, so nothing is lost when the glyph does not render
    # and a screen reader still says which way it went.
    # What the paired figure COUNTS, on the cell, under the number. The scope
    # sentence below the pair says it too, at length; this is the half that
    # survives a screenshot of the block.
    # THE SIGNATURE METRIC. One line, always present, always the same shape:
    # the period's value and the cumulative one, adjacent. It is set at 20px
    # rather than the 28px of a headline figure because it is deliberately NOT
    # a headline: half the complete weeks of 2026 recorded zero, so a series
    # that is mostly zero cannot carry the top of an edition. Big enough to be
    # unmissable, small enough not to claim the week.
    ("p", "signature"): (f"margin:0 0 8px;font-family:{FONT};font-size:{TYPE_HEADING}px;"
                         f"line-height:1.3;font-weight:700;"
                         f"letter-spacing:-0.01em;color:{INK};"
                         f"font-variant-numeric:tabular-nums;"),
    ("p", "unit"): (f"margin:0 0 6px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                    f"line-height:1.4;color:{MUTED};"),
    # ------------------------------------------------------------------
    # A WHOLE RANKED DIMENSION ON ONE LINE, added 2026-08-19 when the layoff
    # edition's geography and industry blocks stopped being tables. The owner's
    # reading was that the email answers "what happened" and the site answers
    # "show me everything behind it", and that it was doing both and neither
    # cleanly. Those two dimensions are skimmed rather than studied, so they
    # became one sentence each: a caption naming the window and the unit, then
    # the items separated by middle dots.
    #
    # SET AS BODY TEXT AND NOT AS SMALL PRINT. It carries figures a reader is
    # meant to read, so it is the size of a standfirst rather than the size of
    # a note, which is what the caption used to be. The links inside it are the
    # same per-item destinations the table rows carried, so the line has to be
    # comfortable to tap: 1.6 line-height gives the anchors vertical room on a
    # 375px screen where a six-item series wraps to three lines.
    # ------------------------------------------------------------------
    ("p", "series"): (f"margin:0 0 14px;font-family:{FONT};font-size:{TYPE_BODY}px;"
                      f"line-height:1.6;color:{INK};"),
    # Owner feedback 2026-10-12: one short comparison line per hero number,
    # coloured by direction (up = red, down = green) with a glyph and words.
    ("p", "change-up"): (f"margin:0;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                         f"line-height:1.4;font-weight:700;color:#b42a18;"),
    ("p", "change-down"): (f"margin:0;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                           f"line-height:1.4;font-weight:700;color:#067647;"),
    ("p", "more"): (f"margin:4px 0 0;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                    f"line-height:1.4;color:{MUTED};"),
    ("p", "weeks"): (f"margin:0 0 14px;font-family:{FONT};font-size:{TYPE_BODY}px;"
                     f"line-height:1.6;color:{INK};"),
    ("p", "footnote"): (f"margin:0 0 10px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                        f"line-height:1.55;color:{MUTED};"),
    ("p", "change"): (f"margin:0;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                      f"line-height:1.4;font-weight:700;color:{MUTED};"),
    # The eyebrow over a headline figure. Uppercase and letterspaced is how a
    # newspaper marks a label without a rule, a weight change or an image.
    ("p", "kicker"): (f"margin:0 0 4px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                      f"line-height:1.3;font-weight:700;letter-spacing:0.09em;"
                      f"text-transform:uppercase;color:{MUTED};"),
    # The number itself. Nothing else in the message is this size.
    ("p", "stat"): (f"margin:0 0 5px;font-family:{FONT};font-size:{TYPE_STAT}px;"
                    f"line-height:1.1;font-weight:700;letter-spacing:-0.02em;"
                    f"color:{INK};font-variant-numeric:tabular-nums;"),
    # What that number covers. Never optional, because a figure whose scope
    # sits somewhere else stops being true the moment somebody quotes it.
    ("p", "scope"): (f"margin:0 0 16px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                     f"line-height:1.5;color:{MUTED};"),
    # A caption directly under a block heading, same job at list scale.
    ("p", "caption"): (f"margin:0 0 10px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                       f"line-height:1.5;color:{MUTED};"),
    # WHERE THE ROWS BEHIND A FIGURE CAME FROM. Deliberately the same size and
    # the same grey as `scope`, because it is the same kind of fact: it
    # qualifies the figure rather than adding one. Under a headline the two
    # stack as a pair, which is how a newspaper or a Statista chart carries a
    # Note line and a Source line, and it is why this has a name of its own
    # instead of borrowing `scope`: a future session can restyle the sourcing
    # without touching what a figure covers, and the composer still chooses
    # neither.
    ("p", "source"): (f"margin:0 0 16px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                      f"line-height:1.5;color:{MUTED};"),
    # The small print a block earns: a reconciliation, a definition, a basis.
    #
    # `overflow-wrap` IS NOT COSMETIC HERE, because this variant is where the
    # citation URL is printed as PLAIN TEXT - deliberately, a citation is meant
    # to be pasted, so it is not a link. The tracker's own URL is a 61-
    # character token with no space and no hyphen in it, at 13px inside a
    # content box about 240px wide on a 320px viewport, and an unbreakable
    # token that does not fit is not wrapped by a mail client: it is clipped,
    # or it widens the card and takes the whole section sideways with it. Both
    # the layoff and the talent citation sit in this variant, so one
    # declaration covers both. `break-word` rather than `anywhere`: the former
    # has the wider client support and only breaks a token that has no other
    # way to fit, which leaves every ordinary sentence in this variant
    # wrapping exactly as it did.
    ("p", "note"): (f"margin:0 0 14px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                    f"line-height:1.55;color:{MUTED};"
                    f"overflow-wrap:break-word;word-break:break-word;"),
    # ------------------------------------------------------------------
    # The article item. THE SECTION THIS EMAIL WAS WEAKEST AT, and the one a
    # general reader most wants: it printed a title and a severed first
    # sentence in a bullet list, which is a list of links with extra words.
    #
    # The separation is a `border-top` on the item's own `td`, not an `<hr>`
    # and not an empty spacer row. That is measured rather than preferred:
    # caniemail puts `<table>` at 100% support and `<hr>` at 72.97%, and Email
    # on Acid's spacing survey says outright that empty table cells do not
    # reliably retain their height, while `padding` is reliable ON A CELL (not
    # on a table, which desktop Outlook ignores). So every gap in this block is
    # cell padding and every rule is a cell border.
    #
    # Three sizes, so the block has a shape a skimmer can enter at any point:
    # the title is the biggest thing in the section after its heading, the
    # standfirst is body size, and the meta line is the same grey small print
    # every other qualifier in this email uses. Nothing is below 14px: iOS
    # enlarges smaller text by itself, which would break the hierarchy on the
    # device most of these are read on.
    # ------------------------------------------------------------------
    ("td", "item"): (f"padding:14px 0 0;font-family:{FONT};"
                     f"border-top:1px solid {RULE};vertical-align:top;"),
    ("td", "item-first"): (f"padding:2px 0 0;font-family:{FONT};"
                           f"vertical-align:top;"),
    # ITEM CARDS (redesign 2026-10-28): one bordered cell per item, a bold
    # linked headline, then a row of small pills (place, source, date, jobs).
    # A table and not a div, because Outlook's Word engine draws a table
    # cell's border and padding and ignores both on a div. The pills are
    # inline spans: Outlook drops their rounded corners and keeps the tint.
    ("table", "card"): ("width:100%;border-collapse:separate;margin:0 0 10px;"
                        f"border:1px solid {RULE};border-radius:8px;"
                        "mso-table-lspace:0;mso-table-rspace:0;"),
    ("td", "card"): (f"padding:12px 14px;font-family:{FONT};font-size:{TYPE_ITEM}px;"
                     f"line-height:1.4;color:{INK};background-color:{CARD_BG};"),
    ("p", "card-title"): (f"margin:0;font-family:{FONT};font-size:{TYPE_ITEM}px;"
                          f"line-height:1.35;font-weight:700;color:{INK};"),
    ("p", "pills"): (f"margin:6px 0 0;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                     f"line-height:1.9;color:{MUTED};"),
    ("span", "pill"): (f"display:inline-block;margin:0 4px 2px 0;padding:1px 8px;"
                       f"border-radius:999px;background-color:{PILL_BG};"
                       f"font-family:{FONT};font-size:{TYPE_SMALL}px;line-height:1.6;"
                       f"color:{INK};"),
    ("a", "pill"): (f"display:inline-block;margin:0 4px 2px 0;padding:1px 8px;"
                    f"border-radius:999px;background-color:{PILL_BG};"
                    f"font-family:{FONT};font-size:{TYPE_SMALL}px;line-height:1.6;"
                    f"color:{LINK};text-decoration:none;"),
    # The row's Source link, drawn as a pill wherever it appears.
    ("a", "source-link"): (f"display:inline-block;margin:0 4px 2px 0;padding:1px 8px;"
                           f"border-radius:999px;background-color:{PILL_BG};"
                           f"font-family:{FONT};font-size:{TYPE_SMALL}px;line-height:1.6;"
                           f"color:{LINK};text-decoration:none;"),
    ("span", "pill-muted"): (f"display:inline-block;margin:0 4px 2px 0;padding:1px 8px;"
                             f"border-radius:999px;border:1px dashed {RULE};"
                             f"font-family:{FONT};font-size:{TYPE_SMALL}px;"
                             f"line-height:1.6;font-style:italic;color:{MUTED};"),
    ("span", "card-figure"): (f"font-family:{FONT};font-size:{TYPE_ITEM}px;"
                              f"font-weight:700;color:{INK};white-space:nowrap;"
                              f"font-variant-numeric:tabular-nums;"),
    # BIGGEST CUTS BY REGION (owner 2026-11-02): a section title, a region
    # heading, the country as a pill (flag + name), then the US state and
    # the city as small labels above their cards.
    ("p", "world-title"): (f"margin:4px 0 6px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                           f"line-height:1.4;font-weight:700;letter-spacing:0.06em;"
                           f"text-transform:uppercase;color:{MUTED};"),
    ("p", "world-region"): (f"margin:14px 0 6px;padding:0 0 4px;font-family:{FONT};"
                            f"font-size:{TYPE_ITEM}px;line-height:1.3;font-weight:700;"
                            f"color:{INK};border-bottom:1px solid {RULE};"),
    ("p", "world-country"): (f"margin:8px 0 4px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                             f"line-height:1.6;color:{INK};"),
    ("p", "world-state"): (f"margin:6px 0 4px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                           f"line-height:1.4;font-weight:700;color:{INK};"),
    ("p", "world-city"): (f"margin:4px 0 4px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                          f"line-height:1.4;color:{MUTED};"),
    ("span", "gist"): (f"display:block;margin:6px 0 0;font-family:{FONT};"
                       f"font-size:{TYPE_SMALL}px;line-height:1.5;color:{MUTED};"),
    ("p", "item-title"): (f"margin:0 0 5px;font-family:{FONT};font-size:{TYPE_BODY}px;"
                          f"line-height:1.35;font-weight:700;"
                          f"letter-spacing:-0.01em;color:{INK};"),
    ("p", "item-blurb"): (f"margin:0 0 5px;font-family:{FONT};font-size:{TYPE_BODY}px;"
                          f"line-height:1.5;color:{INK};"),
    ("p", "item-meta"): (f"margin:0 0 14px;font-family:{FONT};font-size:{TYPE_SMALL}px;"
                         f"line-height:1.5;color:{MUTED};"),
    # The row label and the row figure. Same cell style, different weight and
    # a narrower measure, so a long company name wraps and the number does not.
    ("td", "label"): (f"padding:7px 10px 7px 0;font-family:{FONT};font-size:{TYPE_BODY}px;"
                      f"line-height:1.4;color:{INK};border-bottom:1px solid "
                      f"{RULE};vertical-align:top;"),
    ("td", "figure"): (f"padding:7px 0;font-family:{FONT};font-size:{TYPE_BODY}px;"
                       f"line-height:1.4;font-weight:700;color:{INK};"
                       f"border-bottom:1px solid {RULE};vertical-align:top;"
                       f"white-space:nowrap;font-variant-numeric:tabular-nums;"),
    # THE AT-A-GLANCE ROWS (DK 2026-12-01: "like open roles but a different
    # colour"): a tinted green band, the figure large and green, so the
    # headline numbers read apart from the blue top-five lists below them.
    ("td", "glance-label"): (f"padding:9px 10px;font-family:{FONT};font-size:{TYPE_BODY}px;"
                             f"line-height:1.35;font-weight:700;color:{INK};"
                             f"background-color:#ecfdf3;border-bottom:2px solid #ffffff;"
                             f"vertical-align:middle;"),
    ("td", "glance-figure"): (f"padding:9px 10px;font-family:{FONT};font-size:20px;"
                              f"line-height:1.2;font-weight:800;color:#067647;"
                              f"background-color:#ecfdf3;border-bottom:2px solid #ffffff;"
                              f"vertical-align:middle;text-align:right;"
                              f"font-variant-numeric:tabular-nums;"),
    ("td", "glance-note"): (f"padding:9px 10px;font-family:{FONT};font-size:{TYPE_BODY}px;"
                            f"line-height:1.45;color:{INK};background-color:#ecfdf3;"
                            f"border-bottom:2px solid #ffffff;vertical-align:top;"),
    # The last row of a table drops its rule, so the block does not end on a
    # line that looks like the start of another one.
    ("td", "label-last"): (f"padding:7px 10px 7px 0;font-family:{FONT};"
                           f"font-size:{TYPE_BODY}px;line-height:1.4;color:{INK};"
                           f"vertical-align:top;"),
    ("td", "figure-last"): (f"padding:7px 0;font-family:{FONT};font-size:{TYPE_BODY}px;"
                            f"line-height:1.4;font-weight:700;color:{INK};"
                            f"vertical-align:top;white-space:nowrap;"
                            f"font-variant-numeric:tabular-nums;"),
}

_OPEN_TAG = re.compile(r"<\s*([a-zA-Z][a-zA-Z0-9]*)\b([^>]*)>")
_STYLE_ATTR = re.compile(r"\s*style\s*=\s*(\"[^\"]*\"|'[^']*')", re.I)
_DEAD_ATTR = re.compile(r"\s*(class|id)\s*=\s*(\"[^\"]*\"|'[^']*')", re.I)
_VARIANT_ATTR = re.compile(r"\s*data-alt\s*=\s*\"([^\"]*)\"", re.I)

EM_DASH = "\u2014"


def plain_dashes(text) -> str:
    """No em-dash reaches a reader, whatever a quoted headline carried.

    The house rule is zero em-dashes in anything a reader sees, and every
    string this repo types already obeys it. A section's text is not all
    ours: the talent block quotes headlines as their outlets wrote them, and
    an outlet may write an em-dash. This is the last hand the message passes
    through before the relay, so it is where the rule is made true of the
    whole message rather than of our part of it. A spaced hyphen is the
    replacement the rest of the copy already uses for the same job. It
    produces no number and changes no figure, which is this module's standing
    rule.
    """
    return re.sub(r"\s*\u2014\s*", " - ", str(text or ""))


_ANY_TAG = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)\b([^>]*)>")
_STYLE_DQ = re.compile(r'style="([^"]*)"')
_VOID_TAGS = frozenset(("br", "img", "meta", "hr", "input", "link", "col", "wbr"))
# Cells keep their own font: classic Outlook does not reliably carry a font
# from an outer cell into a nested table, which is the one place the stack
# has to be restated.
_FONT_ANCHORS = frozenset(("td", "body", "th"))


def drop_inherited_fonts(html: str) -> str:
    """Remove a `font-family` an element inherits anyway. Pure presentation.

    Gmail clips a message past ~102 KB and hides everything after the cut,
    the footer and the unsubscribe link included. The 2026-11-13 monthly test
    send arrived at 183,793 bytes and was clipped; ~37 KB of it was the same
    58-character font stack restated on every paragraph, span and link inside
    a cell that already declared it.

    A declaration is dropped only when it is IDENTICAL to the nearest
    enclosing element's own font-family, so what renders is unchanged in
    every client that inherits fonts, which is all of them for text inside a
    cell. Cells (and body) always keep theirs: see _FONT_ANCHORS. No text, no
    figure and no href is touched.
    """
    out = []
    pos = 0
    stack = []          # (tag, own font-family declaration or None)
    for match in _ANY_TAG.finditer(html or ""):
        out.append(html[pos:match.start()])
        pos = match.end()
        closing, tag, attrs = match.group(1), match.group(2).lower(), match.group(3)
        if closing:
            while stack:
                if stack.pop()[0] == tag:
                    break
            out.append(match.group(0))
            continue
        inherited = next((f for _, f in reversed(stack) if f), None)
        own = None
        found = _STYLE_DQ.search(attrs)
        if found:
            decls = [d.strip() for d in found.group(1).split(";") if d.strip()]
            fam = [d for d in decls if d.lower().startswith("font-family:")]
            own = fam[0] if fam else None
            if own and own == inherited and tag not in _FONT_ANCHORS:
                decls = [d for d in decls if d != own]
                style = ";".join(decls) + (";" if decls else "")
                attrs = (attrs[:found.start()] + (f'style="{style}"' if style else "")
                         + attrs[found.end():])
                attrs = attrs.rstrip() if not style else attrs
        out.append(f"<{match.group(2)}{attrs}>")
        if tag not in _VOID_TAGS and not attrs.rstrip().endswith("/"):
            stack.append((tag, own))
    out.append((html or "")[pos:])
    return "".join(out)


def restyle(fragment: str, accent: str = "") -> str:
    """Put every rule this fragment relies on onto the element itself.

    Also drops `class` and `id`: in an email neither can be styled except from
    a block a forward deletes, so carrying one is carrying the promise of a
    design that will not arrive. `data-alt` is read for its variant and then
    dropped for the same reason.

    An UNKNOWN variant falls back to the plain style for the tag rather than to
    no style at all. A typo in the site's markup should cost a design detail,
    never the readability of a paragraph in a forwarded copy.

    `accent` is the section's tracker colour (digest_design.accent_for). With
    one, the design overrides in digest_design.accent_styles win over the
    plain styles below; without one the plain styles apply unchanged.
    """
    overrides = {}
    if accent:
        import digest_design
        overrides = digest_design.accent_styles(accent, FONT, INK, MUTED)

    def rewrite(match):
        tag = match.group(1).lower()
        raw = match.group(2)
        variant = ""
        found = _VARIANT_ATTR.search(raw)
        if found:
            variant = found.group(1).strip().lower()
            raw = _VARIANT_ATTR.sub("", raw)
        attrs = _DEAD_ATTR.sub("", _STYLE_ATTR.sub("", raw)).strip()
        style = (overrides.get((tag, variant))
                 or VARIANT_STYLES.get((tag, variant))
                 or overrides.get((tag, ""))
                 or TAG_STYLES.get(tag))
        if tag == "a" and variant == "match-cta":
            attrs = (attrs + ' class="et-btn"').strip()
        head = f"<{tag}" + (f" {attrs}" if attrs else "")
        return head + (f' style="{style}">' if style else ">")

    return _OPEN_TAG.sub(rewrite, fragment or "")


# ---------------------------------------------------------------------------
# The words this module is allowed to choose
# ---------------------------------------------------------------------------

def section_heading(text_part: str) -> str:
    """What the SITE calls this section. Its own first line, nothing else."""
    for line in (text_part or "").splitlines():
        line = line.strip()
        if line:
            return line
    return ""


def section_lead(text_part: str) -> str:
    """The section's own summary sentence: the line under its heading.

    A list item is NOT a summary, and neither is the continuation line under
    one. The blog section is a heading followed straight by bullets, and
    reading into that list put one article title, and then one article's
    blurb, into the inbox snippet as though it were the digest's headline. So
    this takes only an UNINDENTED prose line, which is the shape a summary
    has in every section that writes one. A section without one has no lead,
    and that is a real answer.
    """
    lines = (text_part or "").splitlines()
    seen_heading = False
    for line in lines:
        if not line.strip():
            continue
        if not seen_heading:
            seen_heading = True
            continue
        if line[:1].isspace() or line.lstrip().startswith(("-", "*", "\u2022")):
            continue
        return line.strip()
    return ""


def part_text(part) -> str:
    """The plain-text half of a section, whatever arity the tuple has.

    Parts gained a fourth member (the section's own preheader) on 2026-08-17.
    Everything here reads by INDEX rather than by unpacking, so a caller
    holding the old three-member shape still works and an older plugin build
    that sends no preheader is a missing member rather than a crash.
    """
    return part[2] if len(part) > 2 else ""


def part_metric(part):
    """The figure-and-unit fragment the SITE composed for the subject line.

    Returns (metric, minor). Empty when the plugin predates it, which is a real
    state and not an error: subject_line falls back to the edition label.

    NO FIGURE IS PRODUCED HERE, which is this module's standing rule. The site
    computes the number and wears the unit on it; this joins strings.
    """
    if len(part) > 4 and isinstance(part[4], (tuple, list)):
        metric, minor = (list(part[4]) + ["", False])[:2]
        return (str(metric or "").strip(), bool(minor))
    return (str(part[4]).strip() if len(part) > 4 and part[4] else "", False)


def week_id(day: datetime.date) -> str:
    """"2026 Week 33". The week identified without its dates, for a subject.

    THE ISO YEAR, not the calendar year: the week of 28 December 2026 is 2026
    Week 53 and the week of 31 December 2029 is 2030 Week 1. Year first, so a
    mailbox sorted by subject sorts by edition.
    """
    iso = day.isocalendar()
    return f"{iso[0]} Week {iso[1]}"


# ONE EMOJI LEADS THE SUBJECT (owner approval 2026-11-02, "Use these
# emojis"). Chosen by the first section in the message, so a reader can tell
# the trackers apart in the inbox list. Exactly one, never repeated. Added
# after subject_line so the PHP port it is checked against stays unchanged.
SUBJECT_EMOJI = {
    "layoff": "\U0001F4C9",    # chart decreasing
    "talent": "\U0001F680",    # rocket, Who's hiring
    "articles": "\U0001F3AF",  # direct hit, Ask The Recruiter blog newsletter
}


def subject_emoji(parts) -> str:
    for part in (parts or []):
        name = part[0] if part else ""
        if name in SUBJECT_EMOJI:
            return SUBJECT_EMOJI[name]
    return ""


def with_subject_emoji(subject: str, parts) -> str:
    emoji = subject_emoji(parts)
    if not emoji or any(str(subject).startswith(e) for e in SUBJECT_EMOJI.values()):
        return subject
    return f"{emoji} {subject}"


def part_preheader(part) -> str:
    """The one-line inbox snippet the SITE composed for this section.

    Empty when the plugin predates it, which is a real state and not an error:
    preheader_text falls back deliberately.
    """
    return (part[3] if len(part) > 3 else "") or ""


def leading_part(parts):
    """The section the subject names first.

    THIS EXISTS SO TWO THINGS CANNOT DISAGREE. The subject line names sections
    in order and skips any that cannot name themselves; the preheader has to
    describe the section the subject leads with, or the inbox shows a heading
    about one tracker beside a figure from another. Both callers now ask this
    function, so the property is structural rather than a coincidence that
    holds until somebody edits one of them.
    """
    for part in (parts or []):
        if section_heading(part_text(part)):
            return part
    return None


def _stamp(day: datetime.date) -> str:
    return f"{MONTHS[day.month - 1]} {day.day}, {day.year}"


def date_range(start: datetime.date, end: datetime.date) -> str:
    """The site's alt_digest_date_range, ported. One date shape in one email.

    MONTH FIRST. The owner read a live send and said "10 to 16 August 2026" is
    hard to read. Month first fixes the unit before the numerals arrive, which
    is why it is the US convention and why every US statistical release uses
    it. Four shapes, each the shortest form that stays unambiguous:

        one day               August 16, 2026
        inside one month      August 10-16, 2026
        across two months     August 31 - September 6, 2026
        across two years      December 28, 2026 - January 3, 2027

    The hyphen is tight between two numerals and spaced between two multi-word
    dates. It is a plain hyphen and never an em-dash, which is banned in copy
    here, and never an en-dash, which is one more character to be mangled.
    """
    if start == end:
        return _stamp(end)
    if start.year != end.year:
        return f"{_stamp(start)} - {_stamp(end)}"
    if start.month != end.month:
        return (f"{MONTHS[start.month - 1]} {start.day} - "
                f"{MONTHS[end.month - 1]} {end.day}, {end.year}")
    return f"{MONTHS[start.month - 1]} {start.day}-{end.day}, {end.year}"


def week_label(day: datetime.date) -> str:
    """"Week 33", on ISO-8601, which is the only numbering that checks out.

    THE ISO YEAR IS NOT THE CALENDAR YEAR and that is the whole trap. ISO week
    1 holds the first Thursday of January, so 1 January 2027 is week 53 of ISO
    year 2026 and 31 December 2029 is week 1 of ISO year 2030.
    `date.isocalendar()` returns (iso_year, iso_week, iso_weekday) and this
    reads member 1, never `day.year`. The site computes the same number with
    PHP's `W`, and tests/test_digest_week_numbering.py drives both over real
    boundary dates and fails on any disagreement.
    """
    return f"Week {day.isocalendar()[1]}"


def edition_label(start: datetime.date, end: datetime.date) -> str:
    """"2026 Week 33 · August 10-16". The site's alt_digest_edition_label.

    THE SUBJECT'S PERIOD TOKEN IS A LITERAL PREFIX OF THIS, which is the point
    of the shape: a subject reads "2026 Week 33: 16,842 verified job cuts" and
    the archived edition is titled "2026 Week 33 · August 10-16", so a reader
    moving from the inbox to the archive meets the same words in the same
    order.

    The trailing year is dropped when the ISO year already leads and they
    agree, because "2026 Week 33 · August 10-16, 2026" says 2026 twice. It is
    kept whenever they can disagree, which is the only time a reader needs
    both: 28 December 2026 is 2026 Week 53 and 31 December 2029 is 2030 Week 1.
    """
    iso_year = start.isocalendar()[0]
    text = date_range(start, end)
    if iso_year == start.year == end.year:
        trimmed = re.sub(r",\s*\d{4}$", "", text)
        if trimmed:
            text = trimmed
    return f"{week_id(start)} \u00b7 {text}"


def month_edition_label(start: datetime.date, end: datetime.date) -> str:
    """"August 2026 · August 1-24". The site's alt_digest_month_edition_label.

    The monthly edition's masthead shape, mirrored here because period_phrase's
    monthly branch returns it and the two senders must agree
    (tests/test_digest_monthly_edition.py pins both sides to one string). Same
    convention as edition_label: the label never travels without its dates -
    "August 2026" alone would not say which slice of the month - and the
    trailing ", YYYY" is trimmed off the range when it repeats the year the
    month label already carries.
    """
    text = date_range(start, end)
    if start.year == end.year:
        trimmed = re.sub(r",\s*\d{4}$", "", text)
        if trimmed:
            text = trimmed
    return f"{MONTHS[start.month - 1]} {start.year} \u00b7 {text}"


SHORT_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def short_range(start: datetime.date, end: datetime.date) -> str:
    """"Aug 10-16", "Aug 31 - Sep 6", "Aug 19". A window as an inbox reads it.

    WHY THE ISO WEEK CAME OUT OF THE SUBJECT. The owner read "2026 Week 33:
    16,842 verified job cuts" and said "normal people dont care about week 33."
    The week number is not wrong and is not deleted: it is PRECISE FOR CITATION
    and OPAQUE FOR SKIMMING. 2026-W33 is still the archive URL, the edition's
    own dateline and the cite-this block. A subject is the one place a reader
    is skimming rather than quoting, so it names days.

    THE YEAR IS DROPPED because the inbox already stamps every message and six
    characters buy more as part of the metric. Abbreviated months for the same
    reason: this is the one string in the product written for a 45-character
    truncation. Everywhere else spells the month in full.

    Tight hyphen between two numerals, spaced between two month-and-day pairs,
    which is the only way "Aug 31 - Sep 6" does not read as one date.
    """
    if start == end:
        return f"{SHORT_MONTHS[end.month - 1]} {end.day}"
    if start.month == end.month and start.year == end.year:
        return f"{SHORT_MONTHS[start.month - 1]} {start.day}-{end.day}"
    return (f"{SHORT_MONTHS[start.month - 1]} {start.day} - "
            f"{SHORT_MONTHS[end.month - 1]} {end.day}")


def subject_period(payload: dict) -> str:
    """The period token a subject carries, and which window a tier names.

    A WEEKLY NAMES ITS WINDOW: "Aug 10-16" for an edition that sends on the
    19th, because the figures are from the 10th to the 16th and a single date
    would claim otherwise. A DAILY NAMES ITS DAY: "Aug 19", not the two-day
    collection window, which is the masthead convention.

    A MONTHLY NAMES ITS WINDOW, for the weekly's reason and not the daily's:
    the edition covers the month TO DATE, so "Aug 1-24", never a single date
    stamped over a 24-day sum. Mirrors alt_digest_subject_period's monthly
    branch, in the same commit.

    DO NOT FLATTEN THESE INTO ONE RULE in a later consistency pass. They look
    like an inconsistency and they are the point.
    """
    raw_to = str((payload or {}).get("to") or "").strip()[:10]
    try:
        end = datetime.date.fromisoformat(raw_to)
    except ValueError:
        return ""
    freq = str((payload or {}).get("freq") or "").strip().lower()
    if freq not in ("weekly", "monthly"):
        return short_range(end, end)
    try:
        start = datetime.date.fromisoformat(
            str((payload or {}).get("from") or "").strip()[:10])
    except ValueError:
        return ""
    return short_range(start, end)


def period_phrase(payload: dict) -> str:
    """A reader facing date for the window the site already chose.

    Weekly is an EDITION LABEL: the ISO week number and the dates it covers,
    together, always. A bare "Week 33" is a label a reader has to look up, and
    two readers on two conventions look it up differently; the dates make it
    self-checking. Daily is the send date, because a day is not a week.

    Returns an empty string when the payload carries a date this cannot read,
    and every caller treats that as "fall back", never as "guess".
    """
    raw_to = str((payload or {}).get("to") or "").strip()[:10]
    raw_from = str((payload or {}).get("from") or "").strip()[:10]
    try:
        end = datetime.date.fromisoformat(raw_to)
    except ValueError:
        return ""
    freq = str((payload or {}).get("freq") or "").strip().lower()
    if freq not in ("weekly", "monthly"):
        return _stamp(end)
    try:
        start = datetime.date.fromisoformat(raw_from)
    except ValueError:
        return ""
    if freq == "monthly":
        # "August 2026 · August 1-24": the masthead's own label, because a
        # month-to-date window is a window and one date on it would put a
        # day's name on a month's figures. Mirrors alt_digest_period_phrase.
        return month_edition_label(start, end)
    # A MIDDLE DOT AND NOT A COMMA: an ISO week is identified, not described by
    # an endpoint, and the date already carries a comma of its own.
    return edition_label(start, end)


def body_dateline(payload: dict) -> str:
    """The weekly dateline for the MASTHEAD, which leads with when it ended.

    WHY THIS IS NOT period_phrase. That function also feeds the subject line's
    fallback, and the subject was settled with the owner after several rounds:
    "1,387 hiring signals · Aug 10-16" is approved and stays byte for byte.
    Changing the shared function to fix the body would have quietly rewritten
    the subject too, which is the sort of edit that gets found in an inbox.

    WHAT THE BODY SAID AND WHY IT WAS NOT ENOUGH. "Weekly edition, 2026 Week 33
    · August 10-16", received on Thursday 20 August. Every character of that is
    correct: week 33 is the most recent COMPLETE ISO week, and week 34 had not
    closed. But a bare range makes the reader do the arithmetic to work out how
    current it is, and the first thing they have to decode is a week NUMBER,
    which is the most precise part and the least readable one.

    Leading with the end date answers "how current is this" immediately. The
    ISO week keeps its place, second, because it is what a citation needs and
    it is the only part that is unambiguous across conventions.

    This is a product a journalist may cite. An edition that looks stale on
    arrival is trusted less than one that explains its own window, even when
    both carry identical figures.

    Returns "" for anything but a readable weekly window; the caller falls back
    to period_phrase, and never guesses.
    """
    if str((payload or {}).get("freq") or "").strip().lower() != "weekly":
        return ""
    try:
        start = datetime.date.fromisoformat(
            str((payload or {}).get("from") or "").strip()[:10])
        end = datetime.date.fromisoformat(
            str((payload or {}).get("to") or "").strip()[:10])
    except ValueError:
        return ""
    # A MIDDLE DOT AND NOT A COMMA, the same separator the edition label uses,
    # so the two surfaces read as one publication.
    return f"week ending {_weekday_stamp(end)} \u00b7 {week_id(start)}"


def _weekday_stamp(day: datetime.date) -> str:
    """"Sunday, August 16". The day name earns its place here and nowhere else.

    Every other date in this email is `_stamp`, and one date shape is a rule
    this file has been corrected for twice. This is the deliberate exception,
    in one line, because the fact the line exists to carry IS the day: an ISO
    week ends on a Sunday, and naming it is what tells a reader the window is
    closed rather than running.
    """
    # The shared formatter with its trailing year trimmed, the same way
    # edition_label trims it, so there is still exactly one place in this file
    # that spells a month. The year is not lost: the ISO week id beside this
    # carries it, and it is the ISO year, which is the one that can differ.
    return f"{WEEKDAYS[day.weekday()]}, {_drop_year(_stamp(day))}"


def _drop_year(text: str) -> str:
    trimmed = re.sub(r",\s*\d{4}$", "", text)
    return trimmed or text


#: Monday first, matching `date.weekday()`.
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
            "Saturday", "Sunday")

#: How late a weekly send has to be before the edition explains its own window.
#:
#: PICKED FROM THE SCHEDULE, NOT GUESSED. The weekly fires Monday 07:30 Eastern
#: over the ISO week that closed the previous day, so the ORDINARY gap between
#: the window closing and the message arriving is one day. A send that slips to
#: Tuesday is two days out and still obviously current. Three days is where a
#: reader starts doing arithmetic, and it is the first gap that cannot happen
#: on the normal schedule at all.
#:
#: SO THE LINE MUST NOT APPEAR ON A NORMAL MONDAY. A caveat that prints every
#: week is furniture, readers stop seeing it, and it stops working on the one
#: week it was written for. This file has learned that lesson twice already,
#: in the country block and in the undated-signals note: fixed prose around
#: variable data is correct on average and wrong in the particular case a
#: reader happens to check.
STALE_AFTER_DAYS = 2


def staleness_note(payload: dict, today: datetime.date | None = None) -> str:
    """One line explaining the window, and ONLY when the send is late.

    WHAT WENT WRONG. A weekly edition headed "2026 Week 33 · August 10-16"
    arrived on Thursday 20 August. The content was right: week 33 is the most
    recent COMPLETE ISO week, and week 34 had not closed. But the email did
    not explain itself, so it read as stale on arrival, and an edition that
    looks stale gets trusted less than one that says why it covers what it
    covers. The number was never wrong. The framing was.

    Returns "" for a daily edition, for an unreadable window, and for any
    weekly send inside `STALE_AFTER_DAYS` of its window closing, which is
    every send on the normal schedule.
    """
    if str((payload or {}).get("freq") or "").strip().lower() != "weekly":
        return ""
    try:
        end = datetime.date.fromisoformat(
            str((payload or {}).get("to") or "").strip()[:10])
    except ValueError:
        return ""
    today = datetime.date.today() if today is None else today
    if (today - end).days <= STALE_AFTER_DAYS:
        return ""
    # The week AFTER the one being reported: the one a reader is currently
    # living in and wondering why they are not reading about.
    nxt_start = end + datetime.timedelta(days=1)
    nxt_end = nxt_start + datetime.timedelta(days=6)
    # The body's date shape, not the subject's short one, and without the
    # year for the same reason the dateline drops it: the line already sits
    # under an edition label naming the ISO year.
    return (f"This covers the last complete week. "
            f"{week_label(nxt_start)}, {_drop_year(date_range(nxt_start, nxt_end))}, "
            f"closes {WEEKDAYS[nxt_end.weekday()]}.")


def subject_line(payload: dict, parts) -> str:
    """One pattern for all three streams, chosen by the owner.

        <period>: <figure> <unit>

        16,842 verified job cuts · Aug 10-16
        1,376 hiring signals · Aug 10-16
        2 new posts · Aug 10-16
        16,842 verified job cuts · 1,376 hiring signals · Aug 10-16
        1,101 verified job cuts · Aug 19
        150 hiring signals · Aug 19

    THE BRAND WAS IN FRONT OF THIS AND THE OWNER TOOK IT OUT AFTER TESTING IT
    IN A REAL INBOX: "on gmail mobile all you see is asktherecruiter.com." The
    prefix cost about twenty characters and Gmail truncates near 45, so the
    part a phone showed was the sender's name, which the From line already
    carries, and the figure fell off the end. The brand is not lost; it moved
    to the slot that was always carrying it.

    Every subject now opens on its period and its figure, which is exactly the
    part a phone shows.

    THE ISO WEEK CAME OUT OF THIS LINE TOO: "normal people dont care about week
    33." It is precise for citation and opaque for skimming, so 2026-W33 stays
    in the archive URL, the edition's dateline and the cite-this block, and the
    subject names days. The year went with it, because the inbox stamps every
    message already.

    THE METRIC LEADS BECAUSE THE PERIOD DID NOT WORK. The owner sent an inbox
    screenshot showing four editions all beginning "Aug 10-16:", which made
    every subject honest and the SET unusable: the word that told them apart
    arrived after the part that was identical on every one. With the metric
    first the first word differs on every edition, and truncation eats the DATE
    rather than the news, which is the correct thing to lose.

    THE PERIOD IS THE SAME STRING THE ARCHIVE OPENS WITH. It is a suffix here
    and a prefix there, so a reader following the link meets the same words.
    The archive adds the year because that page is cited.

    AND THE ACCURACY PROPERTY SURVIVED THE CHANGE, which is why it is a
    property and not a string. 2.20.103 shipped "AI Layoff Tracker: 16,842
    verified cuts this week" on a week whose AI figure was ZERO, so a reader
    who never opened it took away sixteen thousand AI-attributed cuts. No
    tracker brand appears in this line at all now, so nothing juxtaposes a
    brand with a raw count. Enforced by
    tests/test_digest_subject_never_inflates_ai.py:

        A READER WHO SEES ONLY THE SUBJECT MUST NOT COME AWAY WITH A LARGER AI
        FIGURE THAN THE EMAIL REPORTS.

    THE TWO UNITS READ DIFFERENTLY BECAUSE THEY ARE DIFFERENT. Verified job
    cuts each have a filing or a named report behind them; hiring signals are
    deliberately weaker, a published indication that is mostly unverified. A
    consistency pass must not flatten one into the other.

    NO FIGURE IS COMPOSED HERE. Every fragment is a string the site built from
    the same query as the body.

    THIS IS A LINE FOR LINE PORT of alt_digest_subject_line in
    includes/subscribe.php, and tests/test_digest_subject_agreement.py drives
    both over the same inputs and fails on any difference.
    """
    fallback = str((payload or {}).get("subject") or "Tracker digest").strip()

    major, minor = [], []
    for part in (parts or []):
        metric, is_minor = part_metric(part)
        if not metric:
            continue
        (minor if is_minor else major).append(metric)
    metrics = major or minor

    period = subject_period(payload)

    if metrics and period:
        # Two at most. A third runs past any client's display width and buys
        # nothing a reader can see.
        line = " · ".join(metrics[:2]) + f" · {period}"
        # THE CEILING IS 100 AND NOT 78. The combined line runs to about 62 now
        # that the brand prefix is gone, and it is meant to be read from the
        # left and completed by the preheader rather than read whole.
        if len(line) <= 100:
            return line
        # One metric rather than a truncated two: a subject cut mid-figure
        # publishes a wrong number in the line most people only ever see.
        line = f"{metrics[0]} · {period}"
        if len(line) <= 100:
            return line

    names = [section_heading(part_text(part)) for part in (parts or [])]
    names = [name for name in names if name]
    phrase = period_phrase(payload)
    if not names or not phrase:
        return fallback
    subject = f"{names[0]}, {phrase}"
    if len(subject) > 100:
        subject = phrase
    return subject if len(subject) <= 100 else fallback


def preheader_text(parts) -> str:
    """The snippet the inbox shows beside the subject.

    WHY THIS NO LONGER BORROWS A SENTENCE FROM THE BODY. It used to walk every
    section and take the first summary sentence that fitted 130 characters.
    That was always a compromise: it borrows a line written for a different
    job, in a different place, under no length budget at all. On 2026-08-17 it
    failed exactly the way a compromise does. The layoff lede grew a measured
    geography clause and reached 143 characters, so this walked past it and
    took the TALENT section's sentence, and the live digest went out with the
    subject leading "AI Layoff Tracker" beside a snippet reading "1,332 new
    hiring signals". The subject and the snippet are the two things every
    recipient sees before deciding whether to open, and they described
    different trackers.

    Nothing was wrong with the fallback: it did what it says. The mechanism
    was wrong. A preheader has one purpose and one hard ceiling, so the SITE
    now composes one for that ceiling out of the same figures the lede uses,
    and the body clause is free to be as long as it needs to be where there is
    room for it.

    THE SECTION IS NOT A CHOICE. It is leading_part(), the same function the
    subject line uses, so the snippet cannot describe a different tracker than
    the subject names first.

    NO FIGURE IS COMPOSED HERE, which is this module's standing rule. Every
    rung of the ladder below is either a string the site handed us or a
    sentence with no number in it at all.

    The ladder, in order, and each rung is deliberate:
      1. the section's own purpose-built preheader;
      2. its summary sentence, when that fits, which is what an older plugin
         build gives us and is still a good line;
      3. its heading plus a plain clause, which carries no figure but does
         name the right tracker.
    A snippet is never truncated: cutting one mid figure publishes a wrong
    number in the one line of the message most people ever read.
    """
    part = leading_part(parts)
    if part is None:
        return "What changed on the trackers this period."

    composed = part_preheader(part).strip()

    # ------------------------------------------------------------------
    # WHAT THE TRUNCATED SUBJECT LEAVES HANGING, and never a restatement.
    #
    # The subject leads with the brand, which costs about twenty characters the
    # From name already supplies, and Gmail on mobile truncates near 45. So on
    # a phone the reader sees roughly "Ask The Recruiter · 2026 Week 33: 16,8"
    # and the SECOND metric is what falls off the end. The preheader is the one
    # slot left to recover it, so on a combined edition it leads with that
    # second metric and then continues into the leading section's own snippet.
    #
    # It is a JOIN of strings the site composed, never a figure produced here.
    # A line that will not fit is dropped whole rather than cut: a snippet
    # truncated mid-figure publishes a wrong number in the one line of the
    # message most people ever read.
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # THE PREVIEW ADDS, IT NEVER REPEATS, and this is where that rule moved.
    #
    # It used to prepend the SECOND metric, because the subject led with the
    # period and truncated before reaching it. The subject now leads with the
    # metrics and trails the date, so both figures are in the subject and
    # prepending one here would restate it. The owner's inbox screenshot caught
    # exactly that failure on two of three streams.
    #
    # So the snippet is the leading section's own, which every composer now
    # writes to carry the facts its subject cannot: the AI figure and the
    # United States split for the layoff tracker, the verified split for the
    # talent tracker, the newest post's title for the blog.
    #
    # A line that will not fit is dropped whole rather than cut: a snippet
    # truncated mid-figure publishes a wrong number in the one line of the
    # message most people ever read.
    # ------------------------------------------------------------------
    if composed and len(composed) <= PREHEADER_MAX:
        return composed

    text = part_text(part)
    lead = section_lead(text)
    if lead and len(lead) <= PREHEADER_MAX:
        return lead

    return f"{section_heading(text)}: what changed this period."


# ---------------------------------------------------------------------------
# The HTML message
# ---------------------------------------------------------------------------

def _cell(inner: str, *, padding: str, top_rule: bool = False) -> str:
    # A THICK DIVIDER between sections (owner, 2026-11-19, todo#2763): the
    # tracker editions read as one wall of paragraphs with a hairline.
    border = (f"border-top:{email_theme.DIVIDER_PX}px solid {email_theme.DIVIDER};"
              if top_rule else "")
    klass = "et-card et-rule" if top_rule else "et-card"
    return (f'<tr><td class="{klass}" style="padding:{padding};'
            f'background-color:{CARD_BG};{border}">{inner}</td></tr>')


def product_name(parts=()) -> str:
    """The product line under the wordmark: the tracker this edition is from.

    A reader who takes only the talent list is not sent a layoff masthead.
    """
    keys = {str(p[0]).strip().lower() for p in (parts or ()) if p}
    keys.discard("near_you")
    if keys and not (keys & {"layoff", "follows"}) and "talent" in keys:
        return "Talent Intelligence Tracker"
    # The blog digest alone is not a layoff tracker (owner, 2026-11-03).
    if keys == {"articles"}:
        return CAREER_INSIGHTS
    return PRODUCT


def _masthead(kicker: str, notice: str = "", product: str = "") -> str:
    # The shared brand header: the wordmark in small caps, then the product.
    name = product or PRODUCT
    out = email_theme.brand_header(name, kicker, logo=(name == CAREER_INSIGHTS))
    if notice:
        # SENTENCE CASE AND NOT THE KICKER'S UPPERCASE. This is a sentence a
        # reader reads, not a label they scan past, and uppercasing it would
        # file it with the furniture it exists to be an exception to. It sits
        # under the kicker because that is the line it explains.
        out += (f'<p class="et-muted" style="margin:8px 0 0;font-family:{FONT};'
                f'font-size:{TYPE_SMALL}px;line-height:1.5;color:{MUTED};">'
                f'{escape(notice)}</p>')
    return out


# ---------------------------------------------------------------------------
# What we tell a reader about measurement
#
# THE SENTENCE THAT WAS FALSE. Until 2026-08-16 the footer said "We send no
# images and no tracking pixels, so we cannot tell whether you opened this."
# That was true of the message this file builds, and untrue of the message the
# reader received. The owner turned open and click tracking ON in Brevo, and
# Brevo injects its pixel and rewrites the links AT THE RELAY, after we have
# handed the message over. So the digest carried a promise its own delivery
# broke, in the footer, under our name.
#
# The answer is not to delete the sentence. A reader who was told we could not
# measure them is owed the correction, and a service that measures opens and
# clicks should say so in the email doing the measuring. Deleting it would
# leave us tracking people and volunteering nothing, which is worse than
# either honest position.
#
# WHY assert_message_is_clean IS UNCHANGED AND MUST STAY UNCHANGED. Our own
# message still embeds no image, no pixel, no url() and no remote fetch of any
# kind, and that check still refuses to send one that does. The distinction is
# worth keeping: because the tracking is entirely the provider's, switching
# provider removes it, rather than sending us back through our own templates
# unpicking pixels we baked in.
#
# THIS COPY IS COUPLED TO A SETTING NOBODY IN THIS REPO CAN READ, SO IT IS
# DRIVEN BY ONE CONSTANT INSTEAD OF BEING TYPED IN FOUR PLACES. Until
# 2.20.107 the variants were prose, retyped wherever they appeared, and a
# dashboard change meant hand-editing every copy of them in step. That is the
# shape of drift: the 2026-08-16 flip left /subscriber-stats reporting
# open_tracking=none for three days while the relay measured every send,
# because a human had to remember every site and did not. Now
# RELAY_TRACKING_ON is the single mirror, every reader-facing string is
# derived from it, and changing the state is one line here plus its PHP twin.
#
# WHY ONE CONSTANT COVERS OPENS AND CLICKS TOGETHER, WHICH LOOKS WRONG AND IS
# NOT. Brevo cannot separate them. Researched against Brevo's own help centre,
# its OpenAPI spec and the WordPress plugin source on 2026-08-19: there is no
# setting, no plan and no SMTP header that disables the open pixel while
# leaving click tracking on. The spec contains no trackOpens, no
# openTracking and no clickTracking field at all; the single tracking control
# in the whole API is `contactPixelTrackingConsent`, documented as consent
# "for open (pixel) and click tracking". So the relay measures both or
# neither, and a constant per mechanism would model a state that cannot exist.
#
# THE MIRROR IS STILL A STATED BELIEF AND NOT A PASSING CHECK. Nothing here
# can read the Brevo dashboard, so this constant can be wrong. What it buys is
# that it can only be wrong in ONE place, and that changing it moves every
# surface together. docs/RUNBOOK.md "Open and click tracking" holds the
# procedure; test_digest_subscription.test_the_two_tracking_constants_agree
# fails if the two mirrors disagree.
#
# WHY THE RELAY IS BEING TURNED OFF, AND WHY NO CLICK DATA IS LOST WITH IT
# (owner's decision, 2026-08-19). The legal position moved in 2026: France's
# CNIL recommendation (adopted 2026-03-12, transition ended 2026-07-14) and
# Italy's Garante provvedimento 284 (2026-04-17) both treat an open pixel as
# consent-gated access to a reader's device, following EDPB Guidelines 2/2023,
# and the UK ICO's April 2026 guidance routes it the same way. Disclosure is
# not consent. The number was also mostly fiction: Apple Mail Privacy
# Protection pre-fetches remote images on delivery, so the pixel fires whether
# or not a person read anything.
#
# Turning the relay's measuring off costs the product NOTHING, and that was
# checked rather than assumed. Nothing here has ever consumed a Brevo open or
# click event: `alt_digest_brevo_action` maps opened, unique_opened,
# proxy_open, unique_proxy_open and click to no action at all, deliberately
# and with a comment saying so. Every click figure the product reports comes
# from our OWN first-party counter, applied at composition time by
# `alt_digest_track_link` in includes/subscribe.php, which stores one integer
# per (send_id, link) with no subscriber id, no IP and no user agent. That
# counter is unaffected by any provider setting. So "opens off, clicks kept"
# is reachable after all. It is just reached by turning the RELAY off and
# leaving our own counter alone, not by a split that Brevo does not offer.
# ---------------------------------------------------------------------------

# The mirror. True while the relay is believed to be measuring opens and
# clicks. Its PHP twin is ALT_RELAY_TRACKING in includes/subscribe.php, and a
# test fails if the two disagree.
RELAY_TRACKING_ON = True


def tracking_sentences(relay_tracking_on: bool = None) -> tuple:
    """What the footer tells a reader we measure, for one relay state.

    Link counting is described in BOTH states, because our own counter runs in
    both and a footer that went quiet about it would be false by omission. The
    difference is who does the counting and what it can attribute: the relay
    ties both to an address, our counter ties nothing to anybody.

    The off variant says out loud that opens are not recorded. A reader told
    the opposite in an earlier edition is owed the correction, and a promise
    that is never restated is the one that quietly stops being true.
    """
    if relay_tracking_on is None:
        relay_tracking_on = RELAY_TRACKING_ON
    if relay_tracking_on:
        # SHORTER AND CALMER (owner, 2026-11-19, todo#2763), never removed.
        # "How we use this" links the privacy page; "Unsubscribe" is the
        # one-click link. TRACKING_LINKS names both anchors.
        return (
            "We count opens and clicks to learn which articles help most.",
            "How we use this.",
            "Unsubscribe stops both.",
        )
    return (
        "Our mail provider records nothing about how you read this email, and "
        "it adds no invisible image.",
        "Links in it pass through a counter on our own site, which adds 1 to "
        "a total for that link.",
        "It stores no identifier, so it can never say who followed one.",
        "Unsubscribing stops the email and the counting together.",
    )


TRACKING_SENTENCES = tracking_sentences()
# Where "How we use this" goes: the privacy page's email-measurement section.
PRIVACY_TRACKING_URL = "https://asktherecruiter.com/privacy#email-opens-and-clicks"

# The sign-up button after the lead story (owner, 2026-11-19, todo#2763).
CTA_LABEL = "Check my match score"
CTA_BASE = "https://asktherecruiter.com/"


# The line above the button, per email (owner, 2026-11-19, todo#2763 item 11).
CTA_LEADS = {
    "layoff": "Affected by a layoff? Check how your resume fits a new role, free.",
    "talent": "Interested in companies that are hiring? Check how your resume fits their roles, free.",
    "articles": "Applying somewhere? Check how your resume fits the role, free.",
}


def cta_lead(parts) -> str:
    # The personal "near you" block never decides the call to action (todo#3738).
    parts = [p for p in (parts or ()) if p and p[0] != "near_you"]
    key = str(parts[0][0]) if parts else ""
    return CTA_LEADS.get(key, CTA_LEADS["articles"])


def cta_box(parts, url: str) -> str:
    """The tinted box before the footer: the lead line, then the button."""
    return (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            f'border="0" style="width:100%;border-collapse:separate;">'
            f'<tr><td data-cta-box bgcolor="{email_theme.PANEL_TINT}" '
            f'style="padding:18px 20px 6px;background-color:{email_theme.PANEL_TINT};'
            f'border-radius:{email_theme.RADIUS_PX}px;">'
            f'<p style="margin:0 0 4px;font-family:{FONT};font-size:{TYPE_BODY}px;'
            f'line-height:1.5;font-weight:600;color:{INK};">{escape(cta_lead(parts))}</p>'
            + email_theme.button(CTA_LABEL, url) + '</td></tr></table>')


def cta_url(day: str, freq: str = "daily", section: str = "articles") -> str:
    """The free match check, tagged so a sign-up is credited to this edition."""
    stamp = re.sub(r"[^0-9]", "", str(day or ""))[:8]
    tier = re.sub(r"[^a-z]", "", str(freq or "daily").lower()) or "daily"
    campaign = f"{tier}-{stamp}" if len(stamp) == 8 else tier
    # Per email (item 11): the tracker emails name themselves in the campaign.
    if section in ("layoff", "talent"):
        campaign = f"{section}-{campaign}"
    return (f"{CTA_BASE}?utm_source=newsletter&utm_medium=email"
            f"&utm_campaign={campaign}&utm_content=cta")


def add_cta(section_html: str, url: str) -> str:
    """The button goes after the lead story: the first item table's end."""
    button = email_theme.button(CTA_LABEL, url)
    at = section_html.find("</table>")
    if at < 0:
        return section_html + button
    at += len("</table>")
    return section_html[:at] + button + section_html[at:]


# HOW A WEEK IS NUMBERED, SAID ONCE, IN THE EDITION THAT USES ONE.
#
# The point of putting a number on a week is that a reader can tell which week
# they are holding, and that only works if they can tell which convention it
# is. Two exist in common use and they disagree for part of every week. ISO is
# the international standard, the number is correct by definition rather than
# by convention, and this is a worldwide tracker whose readers are mostly not
# on the US calendar.
#
# It is not composed from data and carries no figure, which is why this module
# is allowed to hold it. It is passed in as a note rather than written into the
# footer unconditionally, because a DAILY edition has no week number and a
# sentence explaining one it never printed is noise.
WEEK_CONVENTION = ("Weeks are ISO-8601: Monday to Sunday, numbered from the "
                   "week holding the year's first Thursday.")


# ---------------------------------------------------------------------------
# THE FOOTER'S PROMISES, IN ONE DEFINITION, BECAUSE THERE ARE THREE RENDERERS
#
# The digest footer is composed three times: the HTML part below, the plain
# text part in render_text(), and a THIRD time in a different language, by the
# in-WordPress wp_mail fallback (alt_digest_send() in includes/subscribe.php).
# Which one a reader gets depends on whether an external relay has claimed the
# tier, which is infrastructure state a reader cannot see. So the sentences
# have to be identical, and until 2026-08-19 nothing made them so.
#
# They drifted the first time they were edited. "Manage your subscriptions"
# was withdrawn because it named a preference centre that does not exist, the
# relay copy was corrected, and the fallback went on making the withdrawn
# promise until a grep found it. Its test asserted the fallback "offers it
# too", which is a presence check, so it stayed green while the two senders
# told readers different things.
#
# The same reasoning as ALT_RELAY_TRACKING and alt_digest_window(): a claim
# that exists once can only be wrong once. The authority is the PLUGIN, which
# is where the manage URL and the signup form it points at live, and this is
# its mirror. tests/test_digest_sender.py extracts both sets and fails on any
# difference, so adding a sentence to one is red without anyone remembering to
# update an assertion.
#
# A block is (link_key, sentences, anchor). The anchor is the substring the
# HTML part turns into a link and the text part follows with a bare URL, so
# the wording is written once and the two renderings cannot describe different
# destinations.
# ---------------------------------------------------------------------------
FOOTER_BLOCKS = (
    # SHORTENED 2026-11-03 (owner: "shorten the footer"). Every required
    # promise keeps its meaning: why you get this, one-click unsubscribe, the
    # preferences link and its confirm-by-email rule, the postal country, and
    # (below, TRACKING_SENTENCES) the tracking disclosure. The "forward this"
    # sentence is dropped and the resume promo is one short line.
    # CONDENSED AGAIN 2026-11-04 (owner): fewer words, one paragraph; the
    # unsubscribe link, the preferences link and the tracking disclosure stay.
    ("", ("You get this because you subscribed at asktherecruiter.com.",), ""),
    # ONE unsubscribe link (owner, 2026-11-19, todo#2763): it lives in the
    # tracking line below ("Unsubscribe stops both."), which is one click.
    # The reader's OWN signed preferences page (plugin
    # includes/subscriber-prefs.php), carried per recipient. Less mail applies
    # at once; anything that adds mail is confirmed by email.
    ("manage", ("Manage subscriptions for places, lists and frequency.",
                "Adding mail needs an email confirmation."),
     "Manage subscriptions"),
    # The resume call to action (owner decision 2026-09-24), one short line.
    ("resume", ("Job hunting? Tailor your resume here.",),
     "Tailor your resume"),
    # CAN-SPAM 15 U.S.C. 7704(a)(5): the sender's valid PHYSICAL postal
    # address. LAST because it is small print, and UNCONDITIONAL because
    # unlike the manage block it is not ours to omit.
    ("", (postal_address(),), ""),
)


# The signup form a forwarded reader lands on (home_url('/ai-layoff-tracker/')
# . '#alt-digest' in the plugin's footer block).
SIGNUP_URL = "https://asktherecruiter.com/blog/ai-layoff-tracker/#alt-digest"

# Mirror of ALT_RESUME_CTA_DEFAULT_BASE in ai-layoff-tracker.php; the plugin
# is the authority and tests/test_resume_cta.py fails on a difference.
RESUME_CTA_DEFAULT_BASE = "https://asktherecruiter.com"
RESUME_CTA_DEFAULT_URL = (RESUME_CTA_DEFAULT_BASE + "/?utm_source=ai-layoff-tracker"
                          "&utm_medium=referral&utm_campaign=digest")


def resume_cta_url(candidate: str = "") -> str:
    """The footer's resume link: the payload's URL when it is https, else ours."""
    url = (candidate or "").strip()
    if url.startswith("https://") and " " not in url and '"' not in url:
        return url
    return RESUME_CTA_DEFAULT_URL


def footer_blocks(manage: bool = True) -> tuple:
    """The footer's blocks for one message, in reading order.

    `manage` is False when the payload carried no manage URL, which an older
    plugin build does not send. The block is OMITTED rather than rendered
    without a link: a promise with nowhere to go is worse than silence.
    """
    return tuple(b for b in FOOTER_BLOCKS if manage or b[0] != "manage")


def footer_sentences(manage: bool = True) -> tuple:
    """Every reader-facing sentence in the footer, flat, for comparison."""
    return tuple(s for _, sentences, _ in footer_blocks(manage)
                 for s in sentences)


def _link_anchor(text: str, anchor: str, url: str, style: str) -> str:
    """Escape a sentence, then turn its anchor substring into a link.

    The anchor is escaped the same way before it is looked for, so a sentence
    is never linked against a string the reader will not see.
    """
    body = escape(text)
    if not (anchor and url):
        return body
    needle = escape(anchor)
    if needle not in body:
        # The wording moved and the anchor did not. Ship the sentence rather
        # than a half rendered link, and let the test say so.
        return body
    # The URL goes in RAW, which is what shipped before this was factored out
    # and is what the unsubscribe guard reads. digest_send validates every URL
    # against our own site before it gets here, and an `&` rewritten to `&amp;`
    # here would leave the one-click unsubscribe link failing its own check.
    return body.replace(
        needle, f'<a href="{url}" style="{style}">{needle}</a>', 1)


def _footer(unsub_url: str, manage_url: str, edition_note: str = "",
            resume_url: str = "") -> str:
    """The two things a reader may need, then the small print, in that order.

    EVERY SENTENCE COMES FROM FOOTER_BLOCKS. Nothing reader-facing is typed
    here, because this is one of three footers and the other two are elsewhere
    (render_text below, and alt_digest_send() in the plugin). See the block's
    own comment for the drift this prevents.

    THE MEASUREMENT DISCLOSURE SITS A LEVEL DOWN, and that was the previous
    change here. It is honest, it is required, and it was set at the same size
    and the same weight as the sentence telling a reader how to leave, which
    put a paragraph about analytics at the same rank as the content of the
    email. It is now under its own rule, at 11px, which is where small print
    belongs. NOTHING IS DELETED and nothing is softened: a reader who was told
    we could not measure them is owed the correction, and every word of
    TRACKING_SENTENCES still ships.
    """
    small = (f'margin:0 0 8px;font-family:{FONT};font-size:{TYPE_SMALL}px;'
             f'line-height:1.6;color:{MUTED};')
    fine = (f'margin:0 0 6px;font-family:{FONT};font-size:{TYPE_SMALL}px;'
            f'line-height:1.6;color:{MUTED};')
    link = f'color:{LINK};text-decoration:underline;'
    urls = {"unsub": unsub_url, "manage": manage_url,
            "resume": resume_cta_url(resume_url), "forward": SIGNUP_URL}
    rendered = []
    for key, sentences, anchor in footer_blocks(bool(manage_url)):
        # The anchor belongs to the block's FIRST sentence, which is the one
        # that names the destination. A later sentence qualifies it.
        rendered.append(" ".join(
            _link_anchor(s, anchor if i == 0 else "", urls.get(key, ""), link)
            for i, s in enumerate(sentences)))
    # One paragraph (condensed footer, owner 2026-11-04).
    paragraphs = [rendered]
    body = "".join(f'<p style="{small}">{" ".join(group)}</p>'
                   for group in paragraphs if group)
    note = f'<p style="{fine}">{escape(edition_note)}</p>' if edition_note else ""
    return (body +
            f'<table role="presentation" width="100%" cellpadding="0" '
            f'cellspacing="0" border="0" style="width:100%;'
            f'border-collapse:collapse;margin:14px 0 0;">'
            f'<tr><td class="et-card et-rule" style="padding:12px 0 0;'
            f'border-top:1px solid {RULE};'
            f'background-color:{CARD_BG};color:{MUTED};">'
            f'{note}'
            f'<p style="margin:0;font-family:{FONT};font-size:{TYPE_SMALL}px;'
            f'line-height:1.6;color:{MUTED};">'
            + _tracking_html(unsub_url, link) +
            '</p></td></tr></table>')


def _tracking_html(unsub_url: str, style: str) -> str:
    out = escape(" ".join(TRACKING_SENTENCES))
    for anchor, url in (("How we use this", PRIVACY_TRACKING_URL),
                        ("Unsubscribe", unsub_url)):
        if url and escape(anchor) in out:
            out = out.replace(escape(anchor),
                              f'<a href="{url}" style="{style}">{escape(anchor)}</a>', 1)
    return out


# ---------------------------------------------------------------------------
# NEWS FIRST (email redesign, owner OK 2026-10-28)
#
# A reader opening the edition met the title twice (masthead, then the
# section's own <h2>) and then several paragraphs of method before the first
# item. The HTML body is now arranged: the section's opening (the big number),
# then the item lists, then everything else in the site's order, and the
# method blocks last under one "How we count" heading. NOTHING IS DROPPED OR
# REWORDED: every method paragraph is still in the message, only later, and
# the plain-text part keeps the site's order untouched.
# ---------------------------------------------------------------------------
ITEM_HEADINGS = ("Biggest cuts", "Top hiring today", "Biggest hiring signals",
                 "Biggest signals and job-board increases",
                 "Largest observed job-board increases",
                 # The talent daily's two rankings (owner, 2026-11-03): an
                 # announced plan and an open-listing count are different
                 # measurements and each is ranked only against its own type.
                 "Announced hiring plans", "Open listings")
METHOD_HEADINGS = ("Source quality", "Data notes", "Notes", "About this snapshot")
HOW_WE_COUNT = "How we count"
_H2 = re.compile(r"<h2\b[^>]*>(.*?)</h2>", re.S)
_H3_SPLIT = re.compile(r"(?=<h3\b)")
_H3_TEXT = re.compile(r"^<h3\b[^>]*>(.*?)</h3>", re.S)


def _plain(fragment: str) -> str:
    return re.sub(r"<[^>]+>", "", fragment or "").replace("&amp;", "&").strip()


_OPEN_ROLES_BLOCK = re.compile(r"<!--alt:open-roles-start-->(.*?)<!--alt:open-roles-end-->", re.S)


def arrange_section(fragment: str, product: str = "") -> str:
    """Title once, open roles and news first, method last. See the block comment above."""
    fragment = fragment or ""
    if product:
        fragment = _H2.sub(lambda m: "" if _plain(m.group(1)) == product
                           else m.group(0), fragment, count=1)
    # "Open roles now" sits right after the section's opening (todo#3364). Its
    # own country headings must not be sorted among the section's blocks, so it
    # is lifted out whole and put back after the head.
    roles = "".join(_OPEN_ROLES_BLOCK.findall(fragment))
    fragment = _OPEN_ROLES_BLOCK.sub("", fragment)
    pieces = _H3_SPLIT.split(fragment)
    head, blocks = pieces[0] + roles, []
    for piece in pieces[1:]:
        found = _H3_TEXT.match(piece)
        title = _plain(found.group(1)) if found else ""
        if title == "More" and blocks:
            blocks[-1] = (blocks[-1][0], blocks[-1][1] + piece)
            continue
        blocks.append((title, piece))
    items = [b for t, b in blocks if t in ITEM_HEADINGS]
    method = [(t, b) for t, b in blocks if t in METHOD_HEADINGS or t == HOW_WE_COUNT]
    rest = [b for t, b in blocks if t not in ITEM_HEADINGS and t not in METHOD_HEADINGS
            and t != HOW_WE_COUNT]
    tail = ""
    if method:
        # A block that already carries the "How we count" heading keeps it and
        # leads; the others follow as kickers under it. Otherwise the heading
        # is written once above them all.
        own = [b for t, b in method if t == HOW_WE_COUNT]
        others = [b for t, b in method if t != HOW_WE_COUNT]
        tail = ("".join(own) if own else f"<h3>{HOW_WE_COUNT}</h3>") + "".join(
            _H3_TEXT.sub(lambda m: f'<p data-alt="kicker">{m.group(1)}</p>', b, count=1)
            for b in others)
    return head + "".join(items) + "".join(rest) + tail


def render_html(parts, *, subject: str, preheader: str, kicker: str,
                unsub_url: str, manage_url: str,
                edition_note: str = "", notice: str = "",
                resume_url: str = "", images: list | None = None,
                dark_mode: bool = False, cta: str = "") -> str:
    """The whole message. Tables, inline styles for every light-mode rule.

    `images`: pass a list to turn up to three chart blocks into inline PNG
    charts (owner decision 2026-10-15); the list is filled with the image
    parts the transport must attach. None keeps the table bars only.
    `dark_mode`: add the one optional prefers-color-scheme block from
    email_theme. Deleting it (a forward, Gmail) changes nothing in light mode.
    """
    import digest_design
    rows = []
    for index, part in enumerate(parts):
        section_html = plain_dashes(part[1])
        padding = "22px 28px 8px" if index else "24px 28px 8px"
        # The approved design (TRACKER-EMAIL-QUALITY, 2026-10-05): each
        # tracker's section wears its own colour and gains small table-bar
        # charts. See digest_design for why a chart is never an image.
        section = str(part[0]) if part else ""
        accent = digest_design.accent_for(section)
        if images is not None:
            section_html = digest_design.add_image_charts(section_html, section,
                                                          images)
        section_html = arrange_section(section_html, product_name(parts))
        section_html = digest_design.add_charts(section_html, accent)
        styled = restyle(section_html, accent)
        cell = _cell(styled, padding=padding,
                     top_rule=bool(index))
        if images:
            cell = digest_design.place_image_charts(cell, images)
        rows.append(cell)
    if cta:
        rows.append(_cell(cta_box(parts, cta), padding="8px 28px 18px"))
    rows.append(_cell(f'<p class="{email_theme.CLASSES["ink"]}" style="margin:0;font-family:{FONT};font-size:{TYPE_BODY}px;'
                      f'line-height:1.5;color:{INK};">{escape(email_theme.SIGN_OFF)}</p>',
                      padding="8px 28px 4px"))
    rows.append(_cell(_footer(unsub_url, manage_url, edition_note, resume_url),
                      padding="18px 28px 26px", top_rule=True))

    # Hidden, and first, so it is the snippet the client picks up. The colour
    # matches the page for the clients that ignore display:none.
    # THE SNIPPET, AND THEN PADDING SO NOTHING ELSE CAN GET IN.
    #
    # A client shows a fixed number of characters and takes them from wherever
    # it can: our hidden div first, then the body. The owner's Gmail desktop
    # screenshot caught the handover, with the masthead appearing behind a
    # preview that had run out. Lengthening the preview shrinks the gap and
    # cannot close it, because every client draws a different number.
    #
    # So the div is padded to well past any client's window with an invisible
    # run. `&zwnj;` is a zero-width non-joiner and `&nbsp;` a non-breaking
    # space: the pair is the standard preheader padding, it renders as nothing
    # in every client, and it occupies the snippet slots a client would
    # otherwise fill from the body. It carries no text, so a screen reader
    # announces the snippet and then silence rather than the masthead.
    #
    # It is inside the SAME hidden div, so a client that ignores display:none
    # hides it for the same reason it hides the snippet, and nothing new
    # becomes visible.
    padding = "&zwnj;&nbsp;" * 60
    hidden = (f'<div style="display:none;max-height:0;max-width:0;'
              f'overflow:hidden;opacity:0;font-size:1px;line-height:1px;'
              f'color:{PAGE_BG};mso-hide:all;">'
              f'{escape(plain_dashes(preheader))}{padding}</div>')

    return drop_inherited_fonts(
        "<!doctype html>"
        '<html lang="en">'
        "<head>"
        '<meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        + email_theme.head_meta()
        + f"<title>{escape(plain_dashes(subject))}</title>"
        + (email_theme.dark_style_block() if dark_mode else "")
        + "</head>"
        f'<body class="et-page" style="margin:0;padding:0;'
        f'background-color:{PAGE_BG};color:{INK};font-family:{FONT};">'
        + hidden
        + f'<table class="et-page" role="presentation" width="100%" '
          f'cellpadding="0" cellspacing="0" border="0" style="width:100%;'
          f'border-collapse:collapse;background-color:{PAGE_BG};">'
          f'<tr><td class="et-page" align="center" style="padding:24px 12px;'
          f'background-color:{PAGE_BG};">'
          f'<table class="et-card" role="presentation" width="{WIDTH_PX}" '
          f'cellpadding="0" cellspacing="0" border="0" align="center" '
          f'style="width:100%;max-width:{WIDTH_PX}px;border-collapse:separate;'
          f'background-color:{CARD_BG};border:1px solid {RULE};'
          f'border-radius:{email_theme.RADIUS_PX}px;overflow:hidden;">'
        + _cell(_masthead(plain_dashes(kicker), plain_dashes(notice),
                          product_name(parts)),
                padding="24px 28px 18px")
        + "".join(rows)
        + "</table></td></tr></table></body></html>")


# ---------------------------------------------------------------------------
# The plain text message
# ---------------------------------------------------------------------------

def _wrap(line: str) -> list:
    """Wrap one line to a terminal width without ever splitting a token.

    A URL is left whole however long it is: a broken link is worse than a
    long line, and a figure must never be split across two lines either.
    """
    stripped = line.strip()
    if not stripped:
        return [""]
    if " " not in stripped:
        return [line.rstrip()]
    indent = len(line) - len(line.lstrip())
    lead = line[:indent]
    hanging = lead
    if stripped.startswith("- "):
        hanging = lead + "  "
    return textwrap.wrap(stripped, width=TEXT_WIDTH, initial_indent=lead,
                         subsequent_indent=hanging, break_long_words=False,
                         break_on_hyphens=False) or [""]


def _reflow(block: str) -> str:
    out = []
    for line in (block or "").rstrip().splitlines():
        out.extend(_wrap(line))
    return "\n".join(out)


def render_text(parts, *, kicker: str, unsub_url: str, manage_url: str,
                edition_note: str = "", notice: str = "",
                resume_url: str = "", cta: str = "") -> str:
    """A real alternative, not a stripped tag byproduct.

    Every figure, every entry and both ways out are here, because for a text
    only client and for every screen reader fallback this IS the message.
    """
    rule = "=" * TEXT_WIDTH
    thin = "-" * TEXT_WIDTH
    head = [BRAND.upper()]
    if kicker:
        head.append(plain_dashes(kicker))
    # THE SAME SENTENCE AS THE HTML PART, FROM THE SAME PLACE. A text reader is
    # owed the explanation for exactly the same reason.
    if notice:
        head.append(plain_dashes(notice))
    body = []
    for index, part in enumerate(parts):
        if index:
            body.append(thin)
        body.append(_reflow(plain_dashes(part_text(part))))
    # THE SAME SENTENCES AS THE HTML PART, FROM THE SAME PLACE. For a text
    # only client and for every screen reader fallback this IS the message, so
    # it may not be a shorter or older version of what everyone else was told.
    # A block that carries a link ends on a colon and the bare URL follows,
    # which is what a link looks like when there is no anchor to put it in.
    urls = {"unsub": unsub_url, "manage": manage_url,
            "resume": resume_cta_url(resume_url), "forward": SIGNUP_URL}
    if cta:
        body.append("")
        body.append(_reflow(cta_lead(parts)))
        body.append(f"{CTA_LABEL}:\n{cta}")
    footer = [email_theme.SIGN_OFF, "", rule]
    for index, (key, sentences, _anchor) in enumerate(
            footer_blocks(bool(manage_url))):
        if index:
            footer.append("")
        url = urls.get(key, "")
        text = " ".join(sentences)
        if url:
            text = text.rstrip(".") + ":"
        footer.append(_reflow(text))
        if url:
            footer.append(url)
    footer.append("")
    if edition_note:
        footer.append(_reflow(edition_note))
        footer.append("")
    footer.append(_reflow(" ".join(TRACKING_SENTENCES)))
    footer.append(f"How we use this: {PRIVACY_TRACKING_URL}")
    footer.append("Unsubscribe:")
    footer.append(unsub_url)
    return "\n".join(head + [rule, ""] + body + [""] + footer) + "\n"
