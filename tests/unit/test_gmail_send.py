import base64
import http.client
import json
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.assistant import gmail_send
from src.assistant.gmail import GmailInbox


ACCOUNT = "owner@example.invalid"
HEADERS = {"from": ["sender@example.invalid"], "reply-to": ["Respuesta <reply@example.invalid>"],
           "subject": ["Agenda"], "message-id": ["<original@example.invalid>"],
           "references": ["<first@example.invalid>"]}


def draft(body="Hola, confirmo la reunión."):
    return gmail_send.GmailReply.prepare("message-id", "thread-id", HEADERS, ACCOUNT, gmail_send.reply_body(body))


class GmailSendTests(unittest.TestCase):
    def test_account_and_reply_metadata_gets_are_read_only_and_exact(self):
        inbox = GmailInbox("read-token")
        response = {"id": "message-id", "threadId": "thread-id",
                    "payload": {"headers": [{"name": "Reply-To", "value": "reply@example.invalid"}]}}
        with patch.object(inbox, "_get", side_effect=[{"emailAddress": ACCOUNT}, response]) as get:
            self.assertEqual(inbox.account_email(), ACCOUNT)
            self.assertEqual(inbox.reply_metadata("message-id"), ("thread-id", {"reply-to": ["reply@example.invalid"]}))
        self.assertEqual([call.args[0] for call in get.call_args_list],
                         ["/gmail/v1/users/me/profile", "/gmail/v1/users/me/messages/message-id"])
        self.assertEqual(get.call_args.args[1]["format"], "metadata")

    def test_send_scope_identity_and_exact_single_recipient_mime(self):
        with (patch.object(gmail_send, "authorize_google", return_value="write-only-token") as oauth,
              patch.object(gmail_send, "_request", side_effect=[
                  (200, json.dumps({"email": ACCOUNT, "email_verified": True}).encode()),
                  (200, b'{"id":"accepted-id","threadId":"thread-id"}'),
              ]) as request):
            sender = gmail_send.authorize_sender(Path("synthetic.json"), ACCOUNT)
            self.assertEqual(sender.send(draft("Línea 1\nHola, confirmo la reunión.")), "accepted-id")
        self.assertEqual(oauth.call_args.args[1], ("https://www.googleapis.com/auth/gmail.send", "openid",
                                                   "https://www.googleapis.com/auth/userinfo.email"))
        self.assertEqual(request.call_args_list[0].args, ("openidconnect.googleapis.com", "/v1/userinfo", "write-only-token"))
        self.assertEqual(request.call_args.args, ("gmail.googleapis.com", "/gmail/v1/users/me/messages/send", "write-only-token"))
        payload = json.loads(request.call_args.kwargs["body"])
        self.assertEqual(payload["threadId"], "thread-id")
        message = BytesParser(policy=policy.default).parsebytes(base64.urlsafe_b64decode(payload["raw"]))
        self.assertEqual(str(message["From"]), ACCOUNT)
        self.assertEqual(str(message["To"]), "reply@example.invalid")
        self.assertEqual(str(message["Subject"]), "Re: Agenda")
        self.assertEqual(message["In-Reply-To"], "<original@example.invalid>")
        self.assertEqual(message["References"], "<first@example.invalid> <original@example.invalid>")
        self.assertIsNone(message["Cc"])
        self.assertIsNone(message["Bcc"])
        self.assertEqual(message.get_content_type(), "text/plain")
        self.assertEqual(message.get_content().replace("\r\n", "\n"), "Línea 1\nHola, confirmo la reunión.\n")

    def test_send_rechecks_the_authorized_identity_and_denies_unverified_or_different_accounts(self):
        for email, verified in (("another@example.invalid", True), (ACCOUNT, False)):
            with (self.subTest(email=email, verified=verified), patch.object(gmail_send, "authorize_google", return_value="synthetic"),
                  patch.object(gmail_send, "_request", return_value=(200, json.dumps({"email": email, "email_verified": verified}).encode())),
                  self.assertRaisesRegex(gmail_send.GmailSendError, "^gmailSendAccount$")):
                gmail_send.authorize_sender(Path("synthetic.json"), ACCOUNT)
        with patch.object(gmail_send, "_request") as request:
            with self.assertRaisesRegex(gmail_send.GmailSendError, "^gmailSendAccount$"):
                gmail_send.GmailSender("synthetic", "another@example.invalid").send(draft())
            request.assert_not_called()

    def test_reply_denies_lists_automatic_or_ambiguous_addresses_and_bad_headers(self):
        for fields in ({"list-id": ["some list"]}, {"auto-submitted": ["auto-replied"]},
                       {"reply-to": ["first@example.invalid, second@example.invalid"]},
                       {"reply-to": ["no-reply@example.invalid"]},
                       {"subject": ["Original\r\nBcc: person@example.invalid"]},
                       {"message-id": ["disallowed"]}):
            with self.subTest(fields=fields), self.assertRaisesRegex(gmail_send.GmailSendError, "^gmailSendIneligible$"):
                gmail_send.GmailReply.prepare("message-id", "thread-id", {**HEADERS, **fields}, ACCOUNT, "Hello\n")

    def test_unknown_and_rejected_results_get_no_automatic_retry(self):
        sender = gmail_send.GmailSender("synthetic", ACCOUNT)
        for result, expected in ((TimeoutError(), "gmailSendUnknown"), (http.client.RemoteDisconnected(), "gmailSendUnknown"),
                                 ((503, b"{}"), "gmailSendUnknown"), ((200, b"bad-json"), "gmailSendUnknown"),
                                 ((200, b'{"id":"valid-id","threadId":"different"}'), "gmailSendUnknown"),
                                 ((401, b"{}"), "gmailSendPermission"), ((429, b"{}"), "gmailSendRejected")):
            options = {"side_effect": result} if isinstance(result, Exception) else {"return_value": result}
            with self.subTest(result=result), patch.object(gmail_send, "_request", **options) as request:
                with self.assertRaisesRegex(gmail_send.GmailSendError, f"^{expected}$"):
                    sender.send(draft())
                request.assert_called_once()

    def test_transport_uses_one_https_post_and_never_follows_redirects(self):
        with patch.object(gmail_send.http.client, "HTTPSConnection") as connect:
            connection = connect.return_value
            response = connection.getresponse.return_value.__enter__.return_value
            response.status = 307
            response.read.return_value = b'{"error":"synthetic redirect"}'
            with self.assertRaisesRegex(gmail_send.GmailSendError, "^gmailSendUnknown$"):
                gmail_send.GmailSender("simulated", ACCOUNT).send(draft())
            connect.assert_called_once_with("gmail.googleapis.com", timeout=15)
            self.assertEqual(connection.request.call_args.args, ("POST", "/gmail/v1/users/me/messages/send"))
            self.assertEqual(connection.request.call_args.kwargs["headers"], {
                "Authorization": "Bearer simulated", "Accept": "application/json", "Content-Type": "application/json",
            })
            connection.request.assert_called_once()
            connection.close.assert_called_once()

    def test_durable_reservation_blocks_parallel_duplicates_and_survives_reopening(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        database = directory / "receipts.sqlite3"
        receipts = gmail_send.GmailSendReceipts(database)

        def reserve(attempt):
            try:
                receipts.reserve(attempt, draft())
            except gmail_send.GmailSendError as error:
                return str(error)
            return attempt

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(reserve, ("first", "second")))
        self.assertEqual(outcomes.count("gmailSendUnknown"), 1)
        active = next(item for item in outcomes if item != "gmailSendUnknown")
        reopened = gmail_send.GmailSendReceipts(database)
        with self.assertRaisesRegex(gmail_send.GmailSendError, "^gmailSendUnknown$"):
            reopened.check(draft("changed body"))
        receipts.finish(active, "sent", "provider-id")
        with self.assertRaisesRegex(gmail_send.GmailSendError, "^gmailSendAlready$"):
            reopened.check(draft())
        reopened.reserve("new-version", draft("changed body"))
        reopened.finish("new-version", "unknown")
        with self.assertRaisesRegex(gmail_send.GmailSendError, "^gmailSendUnknown$"):
            gmail_send.GmailSendReceipts(database).check(draft("another changed body"))
        self.assertNotIn(b"Hola, confirmo la", database.read_bytes())
        self.assertNotIn(b"reply@example.invalid", database.read_bytes())
        with closing(sqlite3.connect(database)) as connection:
            self.assertEqual(connection.execute("SELECT state FROM gmail_send_receipts ORDER BY started_utc").fetchall(),
                             [("sent",), ("unknown",)])
