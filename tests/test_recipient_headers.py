"""Tests for reading a mail's recipients from its own headers.

The recipient set must come from the header, not from the envelope:

  * emails.recipient_id is the FIRST LOCAL 'to' recipient and is NULL
    when every recipient is external, so it loses addresses.
  * email_recipients writes a LOCAL recipient's row against that
    recipient's Inbox copy rather than against the sent row, so a
    query for the sent row's recipients loses addresses too.

The header is what the mail actually carried, and it is complete.

The header NAME must be matched exactly: 'In-Reply-To:', 'Reply-To:'
and 'Delivered-To:' all end in 'To:', and a reply carries a
Message-ID there -- which is not an address at all.

No database and no network: these are pure-function tests.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.utils.emails import extract_recipient_addresses


# A reply carrying both a real To: and an In-Reply-To: whose value is
# a Message-ID, as an Exchange server produces.
REPLY_HEADERS = (
    "Subject: Re: A schedule\n"
    "From: sender@example.test\n"
    "To: destination@example.test\n"
    "Cc: second@example.test, third@example.test\n"
    "MIME-Version: 1.0\n"
    "Message-ID: <reply@example.test>\n"
    "In-Reply-To: <SY6PR01MB0000D98ABF838EC43CB196338B542@exchange.example.test>\n"
    "References: <SY6PR01MB0000D98ABF838EC43CB196338B542@exchange.example.test>\n"
)

MESSAGE_ID = "SY6PR01MB0000D98ABF838EC43CB196338B542@exchange.example.test"


class TestExtractRecipientAddresses(unittest.TestCase):

    def test_finds_the_real_to_header(self):
        got = extract_recipient_addresses(REPLY_HEADERS)
        to = [e["email"] for e in got if e["type"] == "to"]
        self.assertEqual(to, ["destination@example.test"])

    def test_finds_cc_recipients(self):
        got = extract_recipient_addresses(REPLY_HEADERS)
        cc = [e["email"] for e in got if e["type"] == "cc"]
        self.assertEqual(cc, ["second@example.test", "third@example.test"])

    def test_in_reply_to_is_not_a_recipient(self):
        got = extract_recipient_addresses(REPLY_HEADERS)
        self.assertNotIn(MESSAGE_ID, [e["email"] for e in got])

    def test_other_headers_ending_in_to_are_not_recipients(self):
        for header in ("In-Reply-To", "Reply-To", "Delivered-To",
                       "Apparently-To"):
            blob = "{h}: <{mid}>\n".format(h=header, mid=MESSAGE_ID)
            self.assertEqual(extract_recipient_addresses(blob), [],
                             "%s: was read as a recipient" % header)

    def test_several_to_addresses(self):
        blob = "To: a@example.test, b@example.test\n"
        got = extract_recipient_addresses(blob)
        self.assertEqual([e["email"] for e in got],
                         ["a@example.test", "b@example.test"])
        self.assertTrue(all(e["type"] == "to" for e in got))

    def test_display_name_is_kept(self):
        blob = 'To: "A Name" <n@example.test>\n'
        got = extract_recipient_addresses(blob)
        self.assertEqual(got[0]["email"], "n@example.test")
        self.assertEqual(got[0]["name"], "A Name")

    def test_angle_bracketed_address(self):
        blob = "To: <bracketed@example.test>\n"
        self.assertEqual(extract_recipient_addresses(blob)[0]["email"],
                         "bracketed@example.test")

    def test_repeated_header_is_listed_once(self):
        """Outbound rows store their headers twice."""
        blob = "To: dup@example.test\nTo: dup@example.test\n"
        got = extract_recipient_addresses(blob)
        self.assertEqual(len(got), 1)

    def test_folded_header_is_joined(self):
        blob = "To: one@example.test,\n\ttwo@example.test\n"
        got = extract_recipient_addresses(blob)
        self.assertEqual([e["email"] for e in got],
                         ["one@example.test", "two@example.test"])

    def test_commas_inside_angle_brackets_do_not_split(self):
        blob = "To: <odd,name@example.test>\n"
        got = extract_recipient_addresses(blob)
        self.assertEqual(got[0]["email"], "odd,name@example.test")

    def test_empty_and_missing_headers(self):
        self.assertEqual(extract_recipient_addresses(None), [])
        self.assertEqual(extract_recipient_addresses(""), [])
        self.assertEqual(extract_recipient_addresses("Subject: x\n"), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
