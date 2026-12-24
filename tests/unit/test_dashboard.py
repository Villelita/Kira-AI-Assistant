import csv
import http.client
import io
import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from urllib.parse import quote
from unittest.mock import patch

from src.assistant.calendar import CalendarError, CalendarEvent
from src.assistant.chat import CONTEXT_TOKENS, Completion, GenerationCancelled, InferenceError, InferenceUnavailable
from src.assistant.dashboard import _MAX_CHAT_BYTES, Dashboard, _DashboardRequest
from src.assistant.gmail import GMAIL_READ_SCOPE, InboxEntry
from src.assistant.gmail_send import GmailSendError
from src.assistant.image_ocr import MAX_IMAGE_BYTES, ImageOcrError
from src.assistant.llama import ConsoleInferenceTimeout
from src.assistant.mcp_documents import DocumentSearchError
from src.assistant.reminders import ReminderStore, utc_timestamp
from src.assistant.simulated_call_audio import AudioMetrics, RenderedCall, SimulatedAudioError
from src.assistant.simulated_calls import preview_outbound_call, simulate_call, simulate_outbound_call
from src.assistant.speech import MAX_REQUEST_BYTES as MAX_SPEECH_REQUEST_BYTES
from src.assistant.speech import LocalSpeech, SpeechError, _pcm_wav
from src.assistant.tasks import TaskStore
from src.assistant.voice import MAX_AUDIO_BYTES, MAX_SECONDS, VoiceError
from src.assistant.web_read import WebReadError, WebSummary


class _InMemorySocket:
    def __init__(self, data):
        self.input = io.BytesIO(data)
        self.output = io.BytesIO()

    def settimeout(self, _):
        pass

    def makefile(self, mode, *_):
        if mode != "rb":
            raise AssertionError(f"Unexpected file mode: {mode}")
        return self.input

    def sendall(self, data):
        self.output.write(data)


class DashboardTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.database = directory / "reminders.sqlite3"
        self.credentials = directory / "synthetic.json"
        self.server = SimpleNamespace(panel=Dashboard(self.database, self.credentials), host_header="127.0.0.1:8765",
                                      origin="http://127.0.0.1:8765", session_key="synthetic-session-key")

    def request(self, path, *, method="GET", data=None, headers=None, authenticated=True):
        values = {"Host": self.server.host_header}
        if authenticated:
            values["X-Assistant-Session"] = self.server.session_key
        if data is not None:
            values["Content-Type"] = "application/json"
            if not isinstance(data, bytes):
                data = json.dumps(data).encode("utf-8")
            values["Content-Length"] = str(len(data))
        values.update(headers or {})
        request_headers = "\r\n".join(f"{name}: {value}" for name, value in values.items())
        wire = f"{method} {path} HTTP/1.1\r\n{request_headers}\r\n\r\n".encode("ascii") + (data or b"")
        client = _InMemorySocket(wire)
        _DashboardRequest(client, ("127.0.0.1", 0), self.server)
        response = http.client.HTTPResponse(_InMemorySocket(client.output.getvalue()))
        response.begin()
        body = response.read()
        mime = response.getheader("Content-Type", "")
        if mime.startswith("application/json"):
            body = json.loads(body)
        elif mime != "audio/wav":
            body = body.decode("utf-8")
        return response.status, body, dict(response.getheaders())

    def post(self, path, data):
        return self.request(path, method="POST", data=data)[:2]

    def test_dashboard_calls_authenticate_and_reject_client_destinations(self):
        path = "/api/calls/inbound"
        payload = {"scenario": "granted"}
        with patch("src.assistant.dashboard_calls.render_call_audio") as render:
            self.assertEqual(self.request(path, method="POST", data=payload, authenticated=False)[:2], (401, {"error": "session"}))
            self.assertEqual(self.request(path, method="POST", data=payload, headers={"Origin": "https://invalid.example"})[:2],
                             (403, {"error": "origin"}))
            self.assertEqual(self.post(path, {**payload, "number": "synthetic"}), (400, {"error": "callInvalid"}))
            self.assertEqual(self.post("/api/calls/outbound/preview", {"scenario": "answered", "contact": "Other"})[0], 400)
            render.assert_not_called()

    def test_dashboard_cancel_replacement_and_expiry_never_run_call(self):
        base = "/api/calls/outbound"
        scenario = {"scenario": "answered"}
        with patch("src.assistant.dashboard_calls.render_call_audio") as render:
            _, first = self.post(f"{base}/preview", scenario)
            _, replacement = self.post(f"{base}/preview", scenario)
            self.assertEqual(self.post(f"{base}/confirm", {"review": first["review"], "confirmed": True})[0], 409)
            approval = {"review": replacement["review"], "confirmed": True}
            self.assertEqual(self.post(f"{base}/confirm", {**approval, "scenario": "declined"})[0], 400)
            with patch.object(self.server, "session_key", "a-different-session"):
                self.assertEqual(self.post(f"{base}/confirm", approval)[0], 409)
            self.assertEqual(self.post(f"{base}/cancel", {"review": replacement["review"]}), (200, {"cancelled": True}))
            self.assertEqual(self.post(f"{base}/confirm", approval), (409, {"error": "callReviewExpired"}))
            with patch("src.assistant.dashboard_calls.monotonic", side_effect=[100, 400]):
                _, expired = self.post(f"{base}/preview", scenario)
                self.assertEqual(self.post(f"{base}/confirm", {"review": expired["review"], "confirmed": True})[0], 409)
            render.assert_not_called()
        self.assertEqual(self.request("/api/calls/history")[:2], (200, {"calls": [], "next_before": None}))

    def test_dashboard_confirm_uses_reviewed_scenario_once_and_shares_engine_lock(self):
        base = "/api/calls/outbound"
        _, preview = self.post(f"{base}/preview", {"scenario": "answered"})
        self.assertIn("Irene", preview["contact"])
        approval = {"review": preview["review"], "confirmed": True}
        result = RenderedCall(simulate_outbound_call(preview_outbound_call("answered"), True),
                              AudioMetrics(1, 0, 0, 0, 0, 0.5), b"audio")
        with patch("src.assistant.dashboard_calls.render_call_audio", return_value=result) as render:
            with self.server.panel._inference_lock:
                self.assertEqual(self.post(f"{base}/confirm", approval), (409, {"error": "callEngineBusy"}))
            render.assert_not_called()
            with ThreadPoolExecutor(max_workers=2) as workers:
                replies = list(workers.map(lambda _: self.post(f"{base}/confirm", approval), range(2)))
            self.assertCountEqual([status for status, _ in replies], [200, 409])
            response = next(body for status, body in replies if status == 200)
            self.assertEqual(response["wav"], "YXVkaW8=")
            self.assertEqual([item["event"] for item in response["audit"]][:2], ["outbound_confirmed", "dial"])
            render.assert_called_once_with(preview_outbound_call("answered"), confirmed=True,
                                           speech=self.server.panel.speech, whisper=self.server.panel.voice)

    def test_dashboard_inbound_audio_error_releases_engine_and_reports_no_audio(self):
        response = RenderedCall(simulate_call("unauthorized"), AudioMetrics(0, 0, 0, 0, 0, 0))
        path, payload = "/api/calls/inbound", {"scenario": "unauthorized"}
        with patch("src.assistant.dashboard_calls.render_call_audio", side_effect=[SimulatedAudioError("test"), response]):
            self.assertEqual(self.post(path, payload), (502, {"error": "callAudioFailed"}))
            status, body = self.post(path, payload)
        self.assertEqual(status, 200)
        self.assertIsNone(body["wav"])
        self.assertEqual(body["transcript"], [])
        history = self.request("/api/calls/history")[1]["calls"]
        self.assertEqual([(row["outcome"], row["consent"]) for row in history],
                         [("unauthorized", "not_requested"), ("audio_failed", "unknown")])

    def test_call_task_save_requires_current_review_and_explicit_confirmation(self):
        path = "/api/calls/tasks/save"
        metrics = AudioMetrics(0, 0, 0, 0, 0, 0)
        with patch("src.assistant.dashboard_calls.render_call_audio", side_effect=[
            RenderedCall(simulate_call("granted"), metrics), RenderedCall(simulate_call("withdrawn"), metrics),
        ]):
            status, body = self.post("/api/calls/inbound", {"scenario": "granted"})
            self.assertEqual(status, 200)
            self.assertEqual(body["suggestions"][0]["title"], "enviará el material del taller · Irene · mañana")
            approval = {"review": body["task_review"], "index": 0, "confirmed": True}
            self.assertEqual(self.request(path, method="POST", data=approval, authenticated=False)[0], 401)
            with patch.object(self.server, "session_key", "a-different-session"):
                self.assertEqual(self.post(path, approval), (409, {"error": "callTaskReviewExpired"}))
            self.assertEqual(self.post(path, {**approval, "confirmed": False}), (400, {"error": "callTaskConfirmation"}))
            self.assertEqual(self.post(path, {**approval, "confirmed": 1})[0], 400)
            self.assertEqual(self.post(path, {**approval, "title": "client override"})[0], 400)
            self.assertEqual(self.post(path, {**approval, "index": True}), (400, {"error": "callTaskMissing"}))
            self.assertEqual(self.post(path, {**approval, "index": 4})[0], 400)
            _, withdrawn = self.post("/api/calls/inbound", {"scenario": "withdrawn"})
            self.assertNotIn("task_review", withdrawn)
            self.assertEqual(self.post(path, approval), (409, {"error": "callTaskReviewExpired"}))
        with TaskStore.open(self.database) as store:
            self.assertEqual(store.list_tasks(), [])
        history = self.request("/api/calls/history")[1]["calls"]
        self.assertEqual([(row["consent"], row["tasks"]) for row in history], [("withdrawn", []), ("granted", [])])

    def test_call_task_save_deduplicates_concurrent_and_repeated_simulations(self):
        path = "/api/calls/tasks/save"
        metrics = AudioMetrics(0, 0, 0, 0, 0, 0)
        report = simulate_call("granted")
        duplicate = replace(report, suggestions=(replace(report.suggestions[0], action="ENVIARÁ el material del taller!",
                                                        owner="irene", deadline="Mañana."),))
        with patch("src.assistant.dashboard_calls.render_call_audio", side_effect=[
            RenderedCall(report, metrics), RenderedCall(duplicate, metrics),
        ]):
            _, first = self.post("/api/calls/inbound", {"scenario": "granted"})
            approval = {"review": first["task_review"], "index": 0, "confirmed": True}
            with ThreadPoolExecutor(max_workers=2) as workers:
                replies = list(workers.map(lambda _: self.post(path, approval), range(2)))
            self.assertEqual([status for status, _ in replies], [200, 200])
            self.assertCountEqual([body["created"] for _, body in replies], [True, False])
            task_id = replies[0][1]["task_id"]
            self.assertEqual(replies[1][1]["task_id"], task_id)

            self.server.panel = Dashboard(self.database, self.credentials)
            self.assertEqual(self.post(path, approval)[0], 409)
            _, repeated = self.post("/api/calls/inbound", {"scenario": "duplicates"})
            self.assertEqual(self.post(path, {**approval, "review": repeated["task_review"]}),
                             (200, {"created": False, "task_id": task_id}))
        with TaskStore.open(self.database) as store:
            tasks = store.list_tasks(include_completed=True)
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].title, "enviará el material del taller · Irene · mañana")
        self.assertIsNone(tasks[0].due_at)
        self.assertIsNone(tasks[0].reminder_id)
        history = self.request("/api/calls/history")[1]["calls"]
        self.assertEqual([(row["scenario"], row["consent"]) for row in history], [("duplicates", "granted"), ("granted", "granted")])
        self.assertEqual([row["tasks"] for row in history], [
            [{"id": task_id, "title": tasks[0].title, "created": False}],
            [{"id": task_id, "title": tasks[0].title, "created": True}],
        ])

    def test_call_task_save_distinguishes_different_suggested_deadlines(self):
        report = simulate_call("granted")
        other = replace(report.suggestions[0], deadline="el jueves")
        result = RenderedCall(replace(report, suggestions=(*report.suggestions, other)), AudioMetrics(0, 0, 0, 0, 0, 0))
        with patch("src.assistant.dashboard_calls.render_call_audio", return_value=result):
            _, body = self.post("/api/calls/inbound", {"scenario": "granted"})
        for index in (0, 1):
            status, result = self.post("/api/calls/tasks/save", {"review": body["task_review"], "index": index, "confirmed": True})
            self.assertEqual(status, 200)
            self.assertTrue(result["created"])
        with TaskStore.open(self.database) as store:
            self.assertEqual(len(store.list_tasks()), 2)
        export = self.request("/api/calls/metrics?has_tasks=1")[1]
        self.assertEqual(export["count"], 1)
        self.assertEqual(next(csv.DictReader(io.StringIO(export["csv"])))["new_tasks"], "2")

    def test_call_history_is_authenticated_and_does_not_create_an_empty_database(self):
        path = "/api/calls/history"
        self.assertEqual(self.request(path, authenticated=False)[0], 401)
        self.assertEqual(self.request(path, headers={"Origin": "https://invalid.example"})[0], 403)
        for query in ("before=-1", "before=2&before=3", "direction=missed", "direction=",
                      "consent=accepted", "has_tasks=0", "has_tasks", "unknown=1",
                      "direction=inbound&direction=outbound", "direction=inbound&consent=granted&has_tasks=1&before=2&other=1"):
            with self.subTest(query=query):
                self.assertEqual(self.request(f"{path}?{query}")[:2], (400, {"error": "invalidRequest"}))
        self.assertEqual(self.request(path)[:2], (200, {"calls": [], "next_before": None}))
        self.assertFalse(self.database.exists())
        with TaskStore.open(self.database, writable=True) as store:
            store.add("A previous local task", datetime.now(UTC))
        self.assertEqual(self.request(path)[:2], (200, {"calls": [], "next_before": None}))
        with TaskStore.open(self.database) as store:
            self.assertEqual(len(store.list_tasks()), 1)

    def test_call_history_pages_consent_metadata_without_transcripts(self):
        base = "/api/calls"
        metrics = AudioMetrics(0, 0, 0, 0, 0, 0)
        render = [RenderedCall(simulate_call(scenario), metrics) for scenario in ("declined", "no-consent", "disconnected")]
        render.append(RenderedCall(simulate_outbound_call(preview_outbound_call("no-answer"), True), metrics))
        with (patch("src.assistant.dashboard_calls.render_call_audio", side_effect=render),
              patch("src.assistant.call_history._PAGE_SIZE", 2)):
            for scenario in ("declined", "no-consent", "disconnected"):
                self.assertEqual(self.post(f"{base}/inbound", {"scenario": scenario})[0], 200)
            _, preview = self.post(f"{base}/outbound/preview", {"scenario": "no-answer"})
            self.assertEqual(self.post(f"{base}/outbound/confirm", {"review": preview["review"], "confirmed": True})[0], 200)
            _, first, _ = self.request(f"{base}/history")
            _, second, _ = self.request(f"{base}/history?before={first['next_before']}")
        self.assertEqual([(row["direction"], row["outcome"], row["consent"]) for row in first["calls"] + second["calls"]], [
            ("outbound", "no_answer", "not_requested"), ("inbound", "disconnected", "granted"),
            ("inbound", "ended_without_consent", "not_granted"), ("inbound", "declined", "declined"),
        ])
        self.assertIsNone(second["next_before"])
        for row in first["calls"] + second["calls"]:
            self.assertEqual(set(row), {"id", "started_at", "direction", "scenario", "outcome", "consent", "tasks"})
            self.assertEqual(row["tasks"], [])

    def test_call_history_link_failure_rolls_back_task_and_receipt(self):
        report = RenderedCall(simulate_call("granted"), AudioMetrics(0, 0, 0, 0, 0, 0))
        with patch("src.assistant.dashboard_calls.render_call_audio", return_value=report):
            _, call = self.post("/api/calls/inbound", {"scenario": "granted"})
        path = "/api/calls/tasks/save"
        approval = {"review": call["task_review"], "index": 0, "confirmed": True}
        with patch("src.assistant.call_history.CallHistory.link_task", side_effect=sqlite3.OperationalError("fixture")):
            self.assertEqual(self.post(path, approval), (500, {"error": "localError"}))
        with TaskStore.open(self.database) as store:
            self.assertEqual(store.list_tasks(include_completed=True), [])
        self.assertEqual(self.request("/api/calls/history")[1]["calls"][0]["tasks"], [])
        status, result = self.post(path, approval)
        self.assertEqual(status, 200)
        self.assertTrue(result["created"])
        self.assertEqual(self.request("/api/calls/history")[1]["calls"][0]["tasks"][0]["id"], result["task_id"])

    def test_call_history_filters_matched_rows_before_pagination(self):
        metrics = AudioMetrics(0, 0, 0, 0, 0, 0)
        reports = [simulate_call(scenario) for scenario in ("granted", "duplicates", "granted", "declined")]
        reports.append(simulate_outbound_call(preview_outbound_call("no-answer"), True))
        with patch("src.assistant.dashboard_calls.render_call_audio",
                   side_effect=[RenderedCall(report, metrics) for report in reports]):
            for scenario in ("granted", "duplicates"):
                _, call = self.post("/api/calls/inbound", {"scenario": scenario})
                status, task = self.post("/api/calls/tasks/save", {"review": call["task_review"], "index": 0, "confirmed": True})
                self.assertEqual((status, task["created"]), (200, scenario == "granted"))
            for scenario in ("granted", "declined"):
                self.assertEqual(self.post("/api/calls/inbound", {"scenario": scenario})[0], 200)
            _, preview = self.post("/api/calls/outbound/preview", {"scenario": "no-answer"})
            self.assertEqual(self.post("/api/calls/outbound/confirm", {"review": preview["review"], "confirmed": True})[0], 200)

        def history(query):
            status, body, _ = self.request(f"/api/calls/history?{query}")
            self.assertEqual(status, 200)
            return body

        self.assertEqual([row["scenario"] for row in history("direction=outbound")["calls"]], ["no-answer"])
        self.assertEqual([row["scenario"] for row in history("consent=declined")["calls"]], ["declined"])
        self.assertEqual([row["scenario"] for row in history("has_tasks=1")["calls"]], ["duplicates", "granted"])
        self.assertEqual(history("direction=outbound&has_tasks=1"), {"calls": [], "next_before": None})
        query = "direction=inbound&consent=granted&has_tasks=1"
        with patch("src.assistant.call_history._PAGE_SIZE", 1):
            first = history(query)
            self.assertEqual([row["scenario"] for row in first["calls"]], ["duplicates"])
            self.assertEqual(first["next_before"], first["calls"][0]["id"])
            second = history(f"{query}&before={first['next_before']}")
        self.assertEqual([row["scenario"] for row in second["calls"]], ["granted"])
        self.assertEqual(second["calls"][0]["tasks"][0]["id"], first["calls"][0]["tasks"][0]["id"])
        self.assertIsNone(second["next_before"])

        with patch("src.assistant.call_history._PAGE_SIZE", 1):
            status, export, headers = self.request(f"/api/calls/metrics?{query}")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(export["count"], 2)
        rows = list(csv.DictReader(io.StringIO(export["csv"])))
        self.assertEqual([(row["new_tasks"], row["reused_tasks"]) for row in rows], [("0", "1"), ("1", "0")])
        self.assertNotIn(first["calls"][0]["tasks"][0]["title"], export["csv"])
        self.assertNotIn(first["calls"][0]["tasks"][0]["id"], export["csv"])
        self.assertEqual(self.request("/api/calls/metrics?direction=outbound&has_tasks=1")[:2],
                         (200, {"count": 0, "csv": ""}))

    def test_call_metrics_reject_unauthorized_or_invalid_requests_without_creating_storage(self):
        path = "/api/calls/metrics"
        self.assertEqual(self.request(path, authenticated=False)[0], 401)
        self.assertEqual(self.request(path, headers={"Origin": "https://invalid.example"})[0], 403)
        for query in ("before=1", "direction=inbound&direction=outbound", "consent=unknown&has_tasks=0", "include=title"):
            with self.subTest(query=query):
                self.assertEqual(self.request(f"{path}?{query}")[:2], (400, {"error": "invalidRequest"}))
        self.assertEqual(self.request(path)[:2], (200, {"count": 0, "csv": ""}))
        self.assertFalse(self.database.exists())

    def test_call_metrics_read_legacy_history_and_measure_only_new_audio(self):
        path = "/api/calls/metrics"
        with TaskStore.open(self.database, writable=True) as store, store.connection as connection:
            connection.execute("""CREATE TABLE simulated_calls (
                id INTEGER PRIMARY KEY, started_at TEXT, direction TEXT, scenario TEXT, outcome TEXT, consent TEXT
            )""")
            connection.execute("CREATE TABLE simulated_call_tasks (call_id INTEGER, task_id TEXT, created INTEGER)")
            connection.execute("""INSERT INTO simulated_calls VALUES
                (1, '2026-01-05T23:00:00.000000+00:00', 'inbound', 'granted', 'completed', 'granted')
            """)
        original = self.database.read_bytes()
        legacy = self.request(path)[1]
        self.assertEqual(legacy["csv"].splitlines(), [
            "schema_version,simulation_date_utc,direction,outcome,consent,new_tasks,reused_tasks,render_ms",
            "1,2026-01-05,inbound,completed,granted,0,0,",
        ])
        self.assertEqual(self.database.read_bytes(), original)
        result = RenderedCall(simulate_call("granted"), AudioMetrics(1, 1, 0, 0, 1, 1), b"fixture audio")
        with (patch("src.assistant.dashboard_calls.render_call_audio", side_effect=[result, SimulatedAudioError("test")]),
              patch("src.assistant.dashboard_calls.monotonic_ns", side_effect=[1_000_000, 126_500_000, 500_000_000])):
            self.assertEqual(self.post("/api/calls/inbound", {"scenario": "granted"})[0], 200)
            self.assertEqual(self.post("/api/calls/inbound", {"scenario": "granted"})[0], 502)
        self.server.panel = Dashboard(self.database, self.credentials)
        exported = self.request(path)[1]
        rows = list(csv.DictReader(io.StringIO(exported["csv"])))
        self.assertEqual([(row["outcome"], row["render_ms"]) for row in rows],
                         [("audio_failed", ""), ("completed", "125"), ("completed", "")])
        self.assertEqual(rows[-1]["simulation_date_utc"], "2026-01-05")
        with TaskStore.open(self.database, writable=True) as store, store.connection as connection:
            connection.execute("UPDATE simulated_calls SET outcome = '=untrusted' WHERE id = 1")
        self.assertEqual(self.request(path)[:2], (500, {"error": "localError"}))

    def test_web_summary_requires_a_local_session_and_only_accepts_the_url(self):
        path = "/api/chat/web"
        url = "https://docs.python.org/3/"
        with patch("src.assistant.dashboard.summarize_web_link", return_value=WebSummary(url, "Docs", ("Quote",))) as read:
            self.assertEqual(self.request(path, method="POST", data={"url": url}, authenticated=False)[:2],
                             (401, {"error": "session"}))
            self.assertEqual(self.request(path, method="POST", data={"url": url},
                                          headers={"Origin": "https://docs.python.org"})[:2],
                             (403, {"error": "origin"}))
            self.assertEqual(self.post(path, {"url": url, "prompt": "private data"}), (400, {"error": "webInvalid"}))
            self.assertEqual(self.post(path, {"url": [url]}), (400, {"error": "webInvalid"}))
            read.assert_not_called()
            self.assertEqual(self.post(path, {"url": url}), (200, {"url": url, "title": "Docs", "summary": ["Quote"]}))
            read.assert_called_once_with(url)

    def test_web_summary_denies_unapproved_urls_and_releases_lock_after_timeout(self):
        path = "/api/chat/web"
        self.assertEqual(self.post(path, {"url": "https://localhost/"}), (403, {"error": "webSourceBlocked"}))
        url = "https://developer.mozilla.org/en-US/docs/Web/API/URL"
        with patch("src.assistant.dashboard.summarize_web_link", side_effect=[
            WebReadError("webTimeout"), WebSummary(url, "URL", ("Quote",)),
        ]) as read:
            with self.server.panel._web_lock:
                self.assertEqual(self.post(path, {"url": url}), (409, {"error": "webBusy"}))
                read.assert_not_called()
            self.assertEqual(self.post(path, {"url": url}), (504, {"error": "webTimeout"}))
            self.assertEqual(self.post(path, {"url": url})[0], 200)

    def test_document_search_requires_local_session_and_only_accepts_query(self):
        path = "/api/chat/documents"
        payload = {"query": "sala del taller"}
        with patch("src.assistant.dashboard.search_documents", return_value={"matches": []}) as search:
            self.assertEqual(self.request(path, method="POST", data=payload, authenticated=False)[:2],
                             (401, {"error": "session"}))
            self.assertEqual(self.request(path, method="POST", data=payload, headers={"Origin": "https://example.invalid"})[:2],
                             (403, {"error": "origin"}))
            self.assertEqual(self.post(path, {"query": "sala", "path": "private.md"}), (400, {"error": "documentsInvalid"}))
            self.assertEqual(self.post(path, {"query": " "}), (400, {"error": "documentsInvalid"}))
            search.assert_not_called()
            self.assertEqual(self.post(path, payload), (200, {"matches": []}))
            search.assert_called_once_with(self.server.panel.knowledge_db, "sala del taller")

    def test_document_search_denies_overlap_and_recovers_from_unavailable_index(self):
        path = "/api/chat/documents"
        payload = {"query": "taller"}
        with patch("src.assistant.dashboard.search_documents", side_effect=[
            DocumentSearchError("documentsNoIndex"), DocumentSearchError("documentsTimeout"), {"matches": []},
        ]) as search:
            with self.server.panel._document_lock:
                self.assertEqual(self.post(path, payload), (409, {"error": "documentsBusy"}))
                search.assert_not_called()
            self.assertEqual(self.post(path, payload), (409, {"error": "documentsNoIndex"}))
            self.assertEqual(self.post(path, payload), (504, {"error": "documentsTimeout"}))
            self.assertEqual(self.post(path, payload), (200, {"matches": []}))

    def setup_reply(self):
        self.credentials.write_text("{}", encoding="utf-8")
        read_oauth = self.enterContext(patch("src.assistant.dashboard.authorize_gmail", return_value="synthetic-read"))
        inbox = self.enterContext(patch("src.assistant.dashboard.GmailInbox")).return_value
        inbox.list_recent.return_value = [InboxEntry("selected-id", "sender@example.invalid", "Agenda", None)]
        message = EmailMessage()
        message["Subject"] = "Agenda"
        message.set_content("Propongo una reunión el martes.")
        inbox.read_message.return_value = message.as_bytes()
        inbox.account_email.return_value = "me@example.invalid"
        inbox.reply_metadata.return_value = ("thread-id", {
            "from": ["sender@example.invalid"], "reply-to": ["recipient@example.invalid"], "subject": ["Agenda"],
            "message-id": ["<parent@example.invalid>"],
        })
        sender = self.enterContext(patch("src.assistant.dashboard.authorize_sender")).return_value
        sender.email = "me@example.invalid"
        sender.send.return_value = "sent-id"
        self.assertEqual(self.post("/api/gmail/connect", {})[0], 200)
        read_oauth.assert_called_once_with(self.credentials, scope=GMAIL_READ_SCOPE)
        status, result = self.post("/api/gmail/review", {"id": "selected-id"})
        self.assertEqual(status, 200)
        return result["review"], sender

    def test_gmail_reply_review_cancel_edit_and_confirm_exactly_once(self):
        review, sender = self.setup_reply()
        preview = "/api/gmail/reply/preview"
        confirm = "/api/gmail/reply/confirm"
        body = {"review": review, "body": "Propuesta inicial"}
        self.assertEqual(self.request(preview, method="POST", data=body, authenticated=False)[:2], (401, {"error": "session"}))
        self.assertEqual(self.request(preview, method="POST", data=body, headers={"Origin": "https://example.invalid"})[:2],
                         (403, {"error": "origin"}))
        self.assertEqual(self.post(preview, {**body, "recipient": "other@example.invalid"})[0], 409)
        status, first = self.post(preview, body)
        self.assertEqual(status, 200)
        self.assertEqual(first["sender"], "me@example.invalid")
        self.assertEqual(first["recipient"], "recipient@example.invalid")
        self.assertEqual(self.post("/api/gmail/reply/cancel", {"confirmation": first["confirmation"]})[0], 200)
        self.assertEqual(self.post(confirm, {"confirmation": first["confirmation"], "confirmed": True})[0], 409)
        status, final = self.post(preview, {**body, "body": "Versión confirmada"})
        self.assertEqual(status, 200)
        approved = {"confirmation": final["confirmation"], "confirmed": True}
        self.assertEqual(self.post(confirm, {**approved, "confirmed": False})[0], 400)
        self.assertEqual(self.post(confirm, {**approved, "body": "different"})[0], 400)
        sender.send.assert_not_called()
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: self.post(confirm, approved)[0], range(2)))
        self.assertCountEqual(results, [200, 409])
        sender.send.assert_called_once()
        self.assertEqual(sender.send.call_args.args[0].body, "Versión confirmada\n")
        self.assertEqual(self.post(preview, {**body, "body": "Versión confirmada"}), (409, {"error": "gmailSendAlready"}))

    def test_gmail_reply_expires_and_disconnect_revokes_pending_confirmation(self):
        review, sender = self.setup_reply()
        with patch("src.assistant.dashboard.monotonic", side_effect=[10, 311]):
            _, draft = self.post("/api/gmail/reply/preview", {"review": review, "body": "Hola"})
            self.assertEqual(self.post("/api/gmail/reply/confirm", {"confirmation": draft["confirmation"], "confirmed": True}),
                             (409, {"error": "gmailSendExpired"}))
        _, draft = self.post("/api/gmail/reply/preview", {"review": review, "body": "Hola"})
        self.post("/api/gmail/disconnect", {})
        self.assertEqual(self.post("/api/gmail/reply/confirm", {"confirmation": draft["confirmation"], "confirmed": True})[0], 409)
        sender.send.assert_not_called()

    def test_gmail_reply_unknown_outcome_blocks_repreview_even_after_body_edits(self):
        review, sender = self.setup_reply()
        sender.send.side_effect = GmailSendError("gmailSendUnknown")
        _, draft = self.post("/api/gmail/reply/preview", {"review": review, "body": "Hola"})
        confirmation = {"confirmation": draft["confirmation"], "confirmed": True}
        self.assertEqual(self.post("/api/gmail/reply/confirm", confirmation), (409, {"error": "gmailSendUnknown"}))
        self.assertEqual(self.post("/api/gmail/reply/confirm", confirmation), (409, {"error": "gmailSendExpired"}))
        self.assertEqual(self.post("/api/gmail/reply/preview", {"review": review, "body": "Texto distinto"}),
                         (409, {"error": "gmailSendUnknown"}))
        sender.send.assert_called_once()

    def test_reminder_preview_requires_local_authorization_and_never_writes(self):
        base = "/api/chat/reminders/"
        future = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
        payloads = {"preview": {"text": "Local test", "due": future},
                    "confirm": {"review": "0" * 32, "confirmed": True}, "cancel": {"review": "0" * 32}}
        for endpoint, payload in payloads.items():
            self.assertEqual(self.request(base + endpoint, method="POST", data=payload, authenticated=False)[0], 401)
            self.assertEqual(self.request(base + endpoint, method="POST", data=payload,
                                          headers={"Origin": "https://example.invalid"})[0], 403)
        for payload, error in (
            ({"text": "  ", "due": future}, "reminderText"),
            ({"text": "Local test", "due": "2099-04-12T09:30"}, "reminderDate"),
            ({"text": "Local test", "due": "2000-04-12T09:30Z"}, "reminderPast"),
            (payloads["preview"] | {"confirmed": True}, "invalidRequest"),
        ):
            self.assertEqual(self.post(base + "preview", payload), (400, {"error": error}))
        _, old = self.post(base + "preview", payloads["preview"])
        _, current = self.post(base + "preview", payloads["preview"] | {"text": "Updated local test"})
        self.assertEqual(self.post(base + "cancel", {"review": old["review"]}), (200, {"cancelled": False}))
        self.assertEqual(self.post(base + "confirm", {"review": old["review"], "confirmed": True}),
                         (409, {"error": "reminderReviewExpired"}))
        self.assertEqual(self.post(base + "confirm", {"review": current["review"], "confirmed": 1}),
                         (400, {"error": "reminderConfirmation"}))
        self.assertEqual(self.post(base + "confirm", {"review": current["review"], "confirmed": True, "due": future}),
                         (400, {"error": "invalidRequest"}))
        self.assertEqual(self.post(base + "cancel", {"review": current["review"]}), (200, {"cancelled": True}))
        self.assertEqual(self.post(base + "confirm", {"review": current["review"], "confirmed": True}),
                         (409, {"error": "reminderReviewExpired"}))
        self.assertFalse(self.database.exists())

    def test_reminder_deadline_and_review_expiry_are_rechecked_at_confirmation(self):
        base = "/api/chat/reminders/"
        now = datetime.now(UTC)
        due = (now + timedelta(minutes=1)).isoformat()
        with patch("src.assistant.reminder_actions.monotonic", return_value=50):
            _, review = self.post(base + "preview", {"text": "Local test", "due": due})
        with patch("src.assistant.reminder_actions.monotonic", return_value=350):
            self.assertEqual(self.post(base + "confirm", {"review": review["review"], "confirmed": True}),
                             (409, {"error": "reminderReviewExpired"}))
        _, review = self.post(base + "preview", {"text": "Local test", "due": due})
        with patch("src.assistant.reminder_actions.datetime", wraps=datetime) as clock:
            clock.now.return_value = now + timedelta(minutes=1)
            self.assertEqual(self.post(base + "confirm", {"review": review["review"], "confirmed": True}),
                             (400, {"error": "reminderPast"}))
        self.assertFalse(self.database.exists())

    def test_reminder_confirmation_is_idempotent_and_persists_a_sanitized_receipt(self):
        base = "/api/chat/reminders/"
        due = datetime.now(UTC) + timedelta(minutes=2)
        with ReminderStore.open(self.database, writable=True) as store:
            earlier = store.add("Existing reminder", due + timedelta(hours=1))
        status, review = self.post(base + "preview", {"text": "  Test   from Chat  ", "due": due.isoformat()})
        self.assertEqual((status, review["text"], review["due"]), (200, "Test from Chat", utc_timestamp(due)))
        confirmation = {"review": review["review"], "confirmed": True}

        def confirm(_):
            return self.post(base + "confirm", confirmation)

        with ThreadPoolExecutor(max_workers=4) as executor:
            responses = list(executor.map(confirm, range(4)))
        self.assertTrue(all(status == 200 for status, _ in responses))
        self.assertEqual(sum(result["created"] for _, result in responses), 1)
        saved = responses[0][1]["reminder"]
        self.assertTrue(all(result["reminder"] == saved for _, result in responses))
        self.assertEqual((saved["text"], saved["due_at"]), ("Test from Chat", utc_timestamp(due)))
        self.assertEqual(self.post(base + "cancel", {"review": review["review"]}),
                         (409, {"error": "reminderAlreadySaved"}))

        with ReminderStore.open(self.database, writable=True) as store:
            self.assertEqual({item.id for item in store.list_reminders()}, {saved["id"], earlier.id})
            receipt = store.connection.execute("SELECT * FROM chat_reminder_receipts").fetchall()
            self.assertEqual(len(receipt), 1)
            self.assertEqual(receipt[0][1:5], (saved["id"], "dashboard-owner", "reminder.create", "allowed"))
            for private in (review["review"], self.server.session_key, saved["text"]):
                self.assertNotIn(private, str(receipt))
            self.assertEqual(store.notify_due(due - timedelta(microseconds=1)), [])
            self.assertEqual([item.reminder_id for item in store.notify_due(due)], [saved["id"]])
            self.assertEqual(store.notify_due(due), [])
        self.server.session_key = "another-dashboard-session"
        self.assertEqual(self.post(base + "confirm", confirmation), (409, {"error": "reminderReviewExpired"}))

    def test_reminder_receipt_failure_rolls_back_and_confirmation_can_retry(self):
        base = "/api/chat/reminders/"
        due = (datetime.now(UTC) + timedelta(minutes=2)).isoformat()
        _, first = self.post(base + "preview", {"text": "First test", "due": due})
        self.assertEqual(self.post(base + "confirm", {"review": first["review"], "confirmed": True})[0], 200)
        with ReminderStore.open(self.database, writable=True) as store, store.connection:
            store.connection.execute("""
                CREATE TRIGGER block_test_receipt BEFORE INSERT ON chat_reminder_receipts
                BEGIN SELECT RAISE(ABORT, 'synthetic rollback'); END
            """)
        _, review = self.post(base + "preview", {"text": "Retry test", "due": due})
        confirmation = {"review": review["review"], "confirmed": True}
        self.assertEqual(self.post(base + "confirm", confirmation), (500, {"error": "localError"}))
        with ReminderStore.open(self.database, writable=True) as store, store.connection:
            self.assertEqual([item.text for item in store.list_reminders()], ["First test"])
            store.connection.execute("DROP TRIGGER block_test_receipt")
        code, result = self.post(base + "confirm", confirmation)
        self.assertEqual((code, result["created"], result["reminder"]["text"]), (200, True, "Retry test"))

    def test_diagnostics_status_reads_only_prerequisites_and_requires_a_local_session(self):
        path = "/api/diagnostics"
        panel = self.server.panel
        with (
            patch("src.assistant.diagnostics.LocalLlamaCompletion", side_effect=InferenceUnavailable("private path")),
            patch.object(panel.voice, "ready", return_value=True),
            patch.object(panel.speech, "ready", return_value=False),
            patch.object(panel.image_ocr, "ready", return_value=True),
            patch.object(panel.voice, "transcribe") as transcribe,
            patch.object(panel.speech, "synthesize") as synthesize,
            patch.object(panel.image_ocr, "recognize") as recognize,
        ):
            self.assertEqual(self.request(path, authenticated=False)[0], 401)
            self.assertEqual(self.request(path, method="POST", data={"run": True}, authenticated=False)[0], 401)
            self.assertEqual(self.request(path, headers={"Origin": "https://example.invalid"})[0], 403)
            self.assertEqual(self.request(path, method="POST", data={"run": True},
                                          headers={"Origin": "https://example.invalid"})[0], 403)
            for payload in ({}, {"run": False}, {"run": 1}, {"run": True, "command": "not allowed"}):
                self.assertEqual(self.post(path, payload), (400, {"error": "invalidRequest"}))
            with panel._inference_lock:
                self.assertEqual(self.post(path, {"run": True}), (409, {"error": "diagnosticsBusy"}))
                status, report, headers = self.request(path)
            self.assertEqual(status, 200)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertEqual(report, {"engines": [
                {"engine": "chat", "status": "unavailable", "elapsed_ms": None},
                {"engine": "transcription", "status": "available", "elapsed_ms": None},
                {"engine": "synthesis", "status": "unavailable", "elapsed_ms": None},
                {"engine": "ocr", "status": "available", "elapsed_ms": None},
            ]})
            for probe in (transcribe, synthesize, recognize):
                probe.assert_not_called()
        self.assertFalse(self.database.exists())
        self.assertFalse(self.credentials.exists())

    def test_diagnostics_run_uses_fixed_samples_and_reports_only_safe_outcomes(self):
        panel = self.server.panel
        path = "/api/diagnostics"
        audio = _pcm_wav([0.1] * 8000, 16000)
        with (
            patch("src.assistant.diagnostics.LocalLlamaCompletion") as chat,
            patch.object(panel.voice, "ready", return_value=True),
            patch.object(panel.speech, "ready", return_value=True),
            patch.object(panel.image_ocr, "ready", return_value=True),
            patch.object(panel.voice, "transcribe", return_value="Local test passed.") as transcribe,
            patch.object(panel.speech, "synthesize", return_value=audio) as synthesize,
            patch.object(panel.image_ocr, "recognize", return_value="LOCAL TEST PASSED") as recognize,
        ):
            chat.return_value.complete.return_value = Completion("Local test passed.", 4)
            status, report = self.post(path, {"run": True})
            self.assertEqual(status, 200)
            self.assertEqual({row["engine"]: row["status"] for row in report["engines"]},
                             dict.fromkeys(("chat", "transcription", "synthesis", "ocr"), "passed"))
            for row in report["engines"]:
                self.assertEqual(set(row), {"engine", "status", "elapsed_ms"})
                self.assertIsInstance(row["elapsed_ms"], int)
                self.assertGreaterEqual(row["elapsed_ms"], 0)
            self.assertIn("Local test passed.", chat.return_value.complete.call_args.args[0][0]["content"])
            self.assertEqual(chat.return_value.complete.call_args.kwargs, {"timeout": 12})
            self.assertTrue(transcribe.call_args.args[0].startswith(b"RIFF"))
            self.assertEqual(transcribe.call_args.args[1:], ("en",))
            self.assertEqual(transcribe.call_args.kwargs, {"timeout": 12})
            synthesize.assert_called_once_with("Local test passed.", "en", timeout=12)
            self.assertTrue(recognize.call_args.args[0].startswith(b"\x89PNG"))
            self.assertEqual(recognize.call_args.args[1:], ("image/png", "en"))
            self.assertEqual(recognize.call_args.kwargs, {"timeout": 12})

            chat.return_value.complete.side_effect = ConsoleInferenceTimeout("private path")
            transcribe.side_effect = VoiceError("voiceTimeout")
            synthesize.return_value = _pcm_wav([0.0] * 8000, 16000)
            recognize.side_effect = ImageOcrError("imageUnavailable")
            status, report = self.post(path, {"run": True})
            self.assertEqual(status, 200)
            self.assertEqual([row["status"] for row in report["engines"]],
                             ["timeout", "timeout", "failed", "unavailable"])
            self.assertNotIn("private path", str(report))
            self.assertFalse(panel._inference_lock.locked())
        self.assertFalse(self.database.exists())

    def test_image_upload_requires_a_session_mime_and_allowed_language(self):
        path = "/api/image/ocr"
        image = b"\x89PNG\r\n\x1a\nfixture"
        headers = {"Content-Type": "image/png", "X-Assistant-Image-Language": "es"}
        with patch.object(self.server.panel.image_ocr, "recognize", return_value="Reunión mañana.") as recognize:
            for changes, authenticated, status in (
                ({}, False, 401), ({"Origin": "https://example.invalid"}, True, 403),
                ({"Content-Type": "image/gif"}, True, 400), ({"X-Assistant-Image-Language": "fr"}, True, 400),
                ({"Content-Length": MAX_IMAGE_BYTES + 1}, True, 400), ({"Content-Length": 100}, True, 400),
            ):
                response = self.request(path, method="POST", data=image, headers=headers | changes,
                                        authenticated=authenticated)
                self.assertEqual(response[0], status)
            recognize.assert_not_called()
            status, result, metadata = self.request(path, method="POST", data=image, headers=headers)
            self.assertEqual((status, result), (200, {"text": "Reunión mañana."}))
            self.assertEqual(metadata["Cache-Control"], "no-store")
            recognize.assert_called_once_with(image, "image/png", "es")
        self.assertFalse(self.database.exists())

    def test_image_ocr_releases_the_inference_slot_and_returns_specific_errors(self):
        path = "/api/image/ocr"
        headers = {"Content-Type": "image/jpeg", "X-Assistant-Image-Language": "en"}
        with patch.object(self.server.panel.image_ocr, "recognize") as recognize:
            with self.server.panel._inference_lock:
                status, payload, _ = self.request(path, method="POST", data=b"image", headers=headers)
                self.assertEqual((status, payload), (409, {"error": "imageBusy"}))
                recognize.assert_not_called()
            for code, status in (("imageNoText", 422), ("imageDimensions", 422), ("imageUnavailable", 503),
                                 ("imageTimeout", 504), ("imageFailed", 502)):
                recognize.side_effect = ImageOcrError(code)
                self.assertEqual(self.request(path, method="POST", data=b"image", headers=headers)[:2],
                                 (status, {"error": code}))
                self.assertFalse(self.server.panel._inference_lock.locked())

    def test_assets_are_local_and_responses_disallow_inline_or_cross_site_content(self):
        status, page, headers = self.request("/", authenticated=False)
        self.assertEqual(status, 200)
        self.assertIn('id="language"', page)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn("script-src 'self'", headers["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertEqual(headers["Permissions-Policy"], "microphone=(self), display-capture=(self)")
        self.assertNotIn("unsafe-inline", headers["Content-Security-Policy"])
        self.assertNotIn(self.server.session_key, page)
        self.assertEqual(self.request("/panel.css", authenticated=False)[0], 200)
        script = self.request("/panel.js", authenticated=False)
        self.assertEqual(script[0], 200)
        self.assertIn("textContent", script[1])
        self.assertNotIn("innerHTML", script[1])
        self.assertEqual(self.request("/notes.txt")[0], 404)

    def test_calendar_session_reads_explicitly_and_disconnects_independently_of_gmail(self):
        self.credentials.write_text("{}", encoding="utf-8")
        window = {"first": "2026-12-14", "stop": "2026-12-15",
                  "start_utc": "2026-12-14T06:00:00Z", "end_utc": "2026-12-15T06:00:00Z"}
        events_route = "/api/calendar/events"
        connect_route = "/api/calendar/connect"
        with patch("src.assistant.dashboard.authorize_calendar", return_value="synthetic-calendar-token") as consent, \
                patch("src.assistant.dashboard.GoogleCalendar") as calendar:
            self.assertEqual(self.request("/api/calendar")[:2], (200, {"connected": False}))
            self.assertEqual(self.request(connect_route, method="POST", data={}, authenticated=False)[0], 401)
            self.assertEqual(self.request(events_route, method="POST", data=window,
                                          headers={"Origin": "https://example.invalid"})[0], 403)
            self.assertEqual(self.post(events_route, window), (409, {"error": "calendarDisconnected"}))
            self.assertEqual(self.post(connect_route, {"scope": "write"}), (400, {"error": "calendarInvalid"}))
            consent.assert_not_called()
            calendar.assert_not_called()
            self.assertEqual(self.post(connect_route, {}), (200, {"connected": True}))
            consent.assert_called_once_with(self.credentials)
            self.assertEqual(self.post(connect_route, {}), (200, {"connected": True}))
            consent.assert_called_once()
            calendar.assert_called_once_with("synthetic-calendar-token")
            with self.server.panel._calendar_lock:
                self.assertEqual(self.post(events_route, window), (409, {"error": "calendarBusy"}))
            calendar.return_value.list_events.assert_not_called()
            calendar.return_value.list_events.return_value = ([CalendarEvent("<b>Agenda</b>", "2026-12-14",
                                                                           "2026-12-15", True)], False)
            status, data, headers = self.request(events_route, method="POST", data=window)
            self.assertEqual((status, data["events"][0]["title"], headers["Cache-Control"]),
                             (200, "<b>Agenda</b>", "no-store"))
            self.assertEqual(self.post("/api/calendar/create", {}), (404, {"error": "notFound"}))
            self.assertEqual(self.post("/api/calendar/disconnect", {}), (200, {"connected": False}))
            self.assertEqual(self.post(events_route, window), (409, {"error": "calendarDisconnected"}))
        self.assertEqual(self.request("/api/gmail")[:2], (200, {"connected": False, "messages": []}))
        self.assertFalse(self.database.exists())

    def test_calendar_expiration_clears_only_its_session(self):
        window = {"first": "2026-12-14", "stop": "2026-12-15",
                  "start_utc": "2026-12-14T06:00:00Z", "end_utc": "2026-12-15T06:00:00Z"}
        panel = self.server.panel
        panel._inbox = object()
        with patch("src.assistant.dashboard.GoogleCalendar") as calendar:
            panel._calendar = calendar.return_value
            calendar.return_value.list_events.side_effect = CalendarError("calendarExpired")
            self.assertEqual(self.post("/api/calendar/events", window), (409, {"error": "calendarExpired"}))
            self.assertEqual(self.request("/api/calendar")[:2], (200, {"connected": False}))
            self.assertEqual(self.request("/api/gmail")[:2], (200, {"connected": True, "messages": []}))
        self.assertFalse(panel._calendar_lock.locked())

    def test_image_question_checks_request_boundary_and_streams_plain_answer(self):
        path = "/api/image/ask"
        image = b"fixture"
        question = "¿Qué se ve?"
        headers = {"Content-Type": "image/png", "X-Assistant-Image-Language": "es",
                   "X-Assistant-Image-Run": "1" * 32, "X-Assistant-Image-Question": quote(question)}
        with patch.object(self.server.panel.image_vision, "answer", return_value="<b>Visible</b>") as answer:
            for changes, authenticated, status in (
                ({}, False, 401), ({"Origin": "https://example.invalid"}, True, 403),
                ({"Content-Type": "image/gif"}, True, 400), ({"X-Assistant-Image-Language": "fr"}, True, 400),
                ({"X-Assistant-Image-Run": "bad"}, True, 400), ({"X-Assistant-Image-Question": "%FF"}, True, 400),
                ({"X-Assistant-Image-Question": "A" * 401}, True, 400),
                ({"Content-Length": MAX_IMAGE_BYTES + 1}, True, 400),
            ):
                self.assertEqual(self.request(path, method="POST", data=image, headers=headers | changes,
                                              authenticated=authenticated)[0], status)
            answer.assert_not_called()
            status, response, metadata = self.request(path, method="POST", data=image, headers=headers)
            self.assertEqual(status, 200)
            self.assertEqual([json.loads(line) for line in response.splitlines()],
                             [{"type": "started"}, {"type": "done", "text": "<b>Visible</b>"}])
            self.assertEqual(metadata["Cache-Control"], "no-store")
            self.assertEqual(answer.call_args.args, (image, "image/png", question, "es"))
        self.assertFalse(self.database.exists())

    def test_image_cancellation_only_applies_to_active_run_and_releases_inference(self):
        panel = self.server.panel
        entered = Event()
        run_id = "2" * 32

        def answer(_image, _mime, _question, _language, *, cancel):
            entered.set()
            self.assertTrue(cancel.wait(3))
            raise GenerationCancelled

        with patch.object(panel.image_vision, "answer", side_effect=answer), ThreadPoolExecutor(max_workers=1) as pool:
            run = pool.submit(panel.ask_image, b"fixture", "image/png", "Describe", "es", run_id, lambda: None)
            self.assertTrue(entered.wait(3))
            self.assertEqual(self.post("/api/chat", {"prompt": "Other task"}), (409, {"error": "chatBusy"}))
            self.assertEqual(self.request("/api/image/cancel", method="POST", data={"id": run_id},
                                          authenticated=False)[0], 401)
            self.assertEqual(self.post("/api/image/cancel", {"id": "3" * 32}), (200, {"cancelled": False}))
            self.assertEqual(self.post("/api/image/cancel", {"id": run_id}), (200, {"cancelled": True}))
            self.assertEqual(run.result(timeout=3), {"type": "cancelled"})
        self.assertFalse(panel._inference_lock.locked())
        self.assertEqual(self.post("/api/image/cancel", {"id": run_id}), (200, {"cancelled": False}))

    def test_voice_requests_are_authenticated_and_require_bounded_wav_and_a_known_language(self):
        path = "/api/voice/transcribe"
        headers = {"Content-Type": "audio/wav", "X-Assistant-Speech-Language": "es"}
        with patch.object(self.server.panel.voice, "transcribe", return_value="Texto") as transcribe:
            for overrides, authenticated, status in (
                ({}, False, 401), ({"Origin": "https://example.invalid"}, True, 403),
                ({"Content-Type": "application/json"}, True, 400), ({"X-Assistant-Speech-Language": "xx"}, True, 400),
                ({"Content-Length": MAX_AUDIO_BYTES + 1}, True, 400), ({"Content-Length": 20}, True, 400),
            ):
                response = self.request(path, method="POST", data=b"fixture", headers=headers | overrides,
                                        authenticated=authenticated)
                self.assertEqual(response[0], status)
            transcribe.assert_not_called()
            response = self.request(path, method="POST", data=b"fixture", headers=headers)
            self.assertEqual(response[:2], (200, {"text": "Texto"}))
            transcribe.assert_called_once_with(b"fixture", "es")
        self.assertFalse(self.database.exists())

    def test_voice_state_is_local_and_transcription_fails_safely_when_unavailable_or_busy(self):
        path = "/api/voice/transcribe"
        headers = {"Content-Type": "audio/wav", "X-Assistant-Speech-Language": "en"}
        voice = self.server.panel.voice
        self.assertEqual(self.request("/api/voice", authenticated=False)[0], 401)
        with patch.object(voice, "ready", return_value=False):
            self.assertEqual(self.request("/api/voice")[:2], (200, {"ready": False, "max_seconds": MAX_SECONDS}))
        with patch.object(voice, "transcribe", side_effect=VoiceError("voiceUnavailable")) as transcribe:
            with self.server.panel._inference_lock:
                response = self.request(path, method="POST", data=b"fixture", headers=headers)
                self.assertEqual(response[:2], (409, {"error": "voiceBusy"}))
                transcribe.assert_not_called()
            response = self.request(path, method="POST", data=b"fixture", headers=headers)
            self.assertEqual(response[:2], (503, {"error": "voiceUnavailable"}))
            self.assertFalse(self.server.panel._inference_lock.locked())

    def test_live_voice_requires_an_active_local_recording_and_valid_request(self):
        base = "/api/voice/live/"
        token = "1" * 32
        headers = {"Content-Type": "audio/wav", "X-Assistant-Voice-Run": token}
        with patch.object(self.server.panel.voice, "transcribe") as transcribe:
            for path, payload, request_headers in (
                ("start", {"language": "es"}, {}),
                ("partial", b"wave", headers),
                ("finish", b"wave", headers),
                ("cancel", {"id": token}, {}),
            ):
                self.assertEqual(self.request(base + path, method="POST", data=payload, authenticated=False,
                                              headers=request_headers)[0], 401)
                self.assertEqual(self.request(base + path, method="POST", data=payload,
                                              headers=request_headers | {"Origin": "https://example.invalid"})[0], 403)
            self.assertEqual(self.post(base + "start", {"language": ["es"]})[0], 422)
            self.assertEqual(self.post(base + "start", {"language": "es", "device": "external"})[0], 422)
            self.assertEqual(self.request(base + "partial", method="POST", data=b"wave",
                                          headers={"Content-Type": "audio/wav"})[0], 400)
            self.assertEqual(self.request(base + "partial", method="POST", data=b"wave", headers=headers)[:2],
                             (409, {"error": "voiceLiveClosed"}))
            with patch("src.assistant.live_voice.monotonic", return_value=10):
                self.assertEqual(self.post(base + "start", {"language": "es"})[0], 200)
                self.assertEqual(self.post(base + "start", {"language": "en"}), (409, {"error": "voiceBusy"}))
            with patch("src.assistant.live_voice.monotonic", return_value=60):
                status, run = self.post(base + "start", {"language": "en"})
                self.assertEqual(status, 200)
                live_headers = headers | {"X-Assistant-Voice-Run": run["id"]}
                self.assertEqual(self.request(base + "partial", method="POST", data=b"wave",
                                              headers=live_headers | {"Content-Type": "application/json"})[0], 400)
                self.assertEqual(self.request(base + "finish", method="POST", data=b"wave",
                                              headers=live_headers | {"Content-Length": MAX_AUDIO_BYTES + 1})[0], 400)
                self.assertEqual(self.post(base + "cancel", {"id": run["id"]}), (200, {"cancelled": True}))
                self.assertEqual(self.request(base + "partial", method="POST", data=b"wave", headers=live_headers)[:2],
                                 (409, {"error": "voiceLiveClosed"}))
            transcribe.assert_not_called()
        self.assertFalse(self.database.exists())

    def test_live_voice_finishes_after_interrupting_the_partial_and_releasing_inference(self):
        base = "/api/voice/live/"
        _, run = self.post(base + "start", {"language": "es"})
        headers = {"Content-Type": "audio/wav", "X-Assistant-Voice-Run": run["id"]}
        entered = Event()
        stopped = Event()

        def transcribe(recording, language, *, timeout, cancel):
            self.assertEqual(language, "es")
            if recording == b"prefix":
                self.assertEqual(timeout, 8)
                entered.set()
                if cancel.wait(2):
                    stopped.set()
                    raise VoiceError("voiceCancelled")
                self.fail("The partial worker was not interrupted.")
            self.assertEqual(recording, b"complete audio")
            self.assertTrue(stopped.is_set())
            self.assertFalse(cancel.is_set())
            return "Texto final."

        with patch.object(self.server.panel.voice, "transcribe", side_effect=transcribe) as worker:
            with ThreadPoolExecutor(max_workers=1) as executor:
                pending = executor.submit(self.request, base + "partial", method="POST", data=b"prefix", headers=headers)
                self.assertTrue(entered.wait(2))
                self.assertEqual(self.request(base + "partial", method="POST", data=b"newer", headers=headers)[:2],
                                 (409, {"error": "voiceBusy"}))
                self.assertEqual(self.post(base + "cancel", {"id": "2" * 32}), (200, {"cancelled": False}))
                self.assertEqual(self.request(base + "finish", method="POST", data=b"complete audio", headers=headers)[:2],
                                 (200, {"text": "Texto final."}))
                self.assertEqual(pending.result(timeout=2)[:2], (409, {"error": "voiceCancelled"}))
            self.assertEqual(len(worker.call_args_list), 2)
            self.assertFalse(self.server.panel._inference_lock.locked())
            self.assertEqual(self.request(base + "partial", method="POST", data=b"later", headers=headers)[:2],
                             (409, {"error": "voiceLiveClosed"}))

    def test_live_voice_cancels_either_worker_and_allows_another_recording(self):
        base = "/api/voice/live/"
        for phase in ("partial", "finish"):
            with self.subTest(phase=phase):
                started = Event()
                _, run = self.post(base + "start", {"language": "en"})
                headers = {"Content-Type": "audio/wav", "X-Assistant-Voice-Run": run["id"]}

                def transcribe(_recording, language, *, cancel, timeout):
                    self.assertEqual(language, "en")
                    self.assertEqual(timeout, 8 if phase == "partial" else 45)
                    started.set()
                    self.assertTrue(cancel.wait(2))
                    raise VoiceError("voiceCancelled")

                with patch.object(self.server.panel.voice, "transcribe", side_effect=transcribe):
                    with ThreadPoolExecutor(max_workers=1) as executor:
                        pending = executor.submit(self.request, base + phase, method="POST", data=b"wave", headers=headers)
                        self.assertTrue(started.wait(2))
                        self.assertEqual(self.post(base + "cancel", {"id": run["id"]}), (200, {"cancelled": True}))
                        self.assertEqual(pending.result(timeout=2)[:2], (409, {"error": "voiceCancelled"}))
                self.assertFalse(self.server.panel._inference_lock.locked())

    def test_chat_requires_a_session_and_only_accepts_bounded_complete_turns(self):
        with patch("src.assistant.dashboard.LocalLlamaCompletion") as model:
            for options, status in (
                ({"authenticated": False}, 401),
                ({"headers": {"Origin": "https://example.invalid"}}, 403),
                ({"headers": {"Content-Length": _MAX_CHAT_BYTES + 1}}, 400),
            ):
                reply = self.request("/api/chat", method="POST", data={"prompt": "Hola"}, **options)
                self.assertEqual(reply[0], status)
            for payload in (
                {}, {"prompt": "   "}, {"prompt": "\ud800"}, {"prompt": "a" * 1501},
                {"prompt": "Hola", "turns": "history"},
                {"prompt": "Hola", "turns": [{"role": "system", "content": "untrusted"}]},
                {"prompt": "Hola", "turns": [{"user": "u", "assistant": "a"}] * 4},
                {"prompt": "Hola", "turns": [{"user": "u", "assistant": "a" * 4097}]},
            ):
                with self.subTest(payload_type=type(payload)):
                    self.assertEqual(self.post("/api/chat", payload), (400, {"error": "chatInvalid"}))
            model.assert_not_called()

    def test_speech_returns_audio_only_for_an_authorized_request(self):
        path = "/api/speech/synthesize"
        payload = {"text": "Hola", "language": "es"}
        with patch.object(self.server.panel.speech, "synthesize", return_value=b"synthetic_wav") as synthesize:
            for options, status in (
                ({"authenticated": False}, 401),
                ({"headers": {"Origin": "https://example.invalid"}}, 403),
                ({"headers": {"Content-Length": MAX_SPEECH_REQUEST_BYTES + 1}}, 400),
            ):
                self.assertEqual(self.request(path, method="POST", data=payload, **options)[0], status)
            synthesize.assert_not_called()
            status, audio, headers = self.request(path, method="POST", data=payload)
            self.assertEqual((status, audio), (200, b"synthetic_wav"))
            self.assertEqual(headers["Content-Type"], "audio/wav")
            self.assertEqual(headers["Cache-Control"], "no-store")
            synthesize.assert_called_once_with("Hola", "es")
        self.assertFalse(self.database.exists())

    def test_speech_reports_invalid_requests_missing_assets_and_contention(self):
        path = "/api/speech/synthesize"
        payload = {"text": "Hello", "language": "en"}
        with patch.object(LocalSpeech, "ready", return_value=False) as ready:
            self.assertEqual(self.post(path, {**payload, "language": "fr"}), (400, {"error": "speechInvalid"}))
            with self.server.panel._inference_lock:
                self.assertEqual(self.post(path, payload), (409, {"error": "speechBusy"}))
            ready.assert_not_called()
            self.assertEqual(self.post(path, payload), (503, {"error": "speechUnavailable"}))
            ready.assert_called_once()
        with patch.object(self.server.panel.speech, "synthesize", side_effect=SpeechError("speechTimeout")):
            self.assertEqual(self.post(path, payload), (504, {"error": "speechTimeout"}))
            self.assertFalse(self.server.panel._inference_lock.locked())

    def test_chat_reuses_conversation_policy_with_only_the_supplied_turns(self):
        payload = {"prompt": " ¿Qué color? ", "turns": [{"user": "Es azul.", "assistant": "Entendido."}]}
        with patch("src.assistant.dashboard.LocalLlamaCompletion") as model:
            engine = model.return_value
            engine.count_tokens.return_value = 50
            engine.complete.return_value = Completion(" Azul. ", 2)
            self.assertEqual(self.post("/api/chat", payload), (200, {"text": "Azul."}))
            messages = engine.complete.call_args.args[0]
            self.assertEqual([message["role"] for message in messages], ["system", "user", "assistant", "user"])
            self.assertEqual([message["content"] for message in messages[1:]], ["Es azul.", "Entendido.", "¿Qué color?"])
            self.assertEqual(self.post("/api/chat", {"prompt": "Hola"})[0], 200)
            self.assertEqual(len(engine.complete.call_args.args[0]), 2)
        self.assertFalse(self.database.exists())

    def test_chat_stream_orders_events_and_reports_errors_after_the_headers(self):
        path = "/api/chat/stream"
        payload = {"id": "a" * 32, "prompt": "Hola"}
        with patch("src.assistant.dashboard.LocalLlamaCompletion") as model:
            self.assertEqual(self.request(path, method="POST", data=payload, authenticated=False)[0], 401)
            self.assertEqual(self.post(path, {**payload, "id": "wrong"}), (400, {"error": "chatInvalid"}))
            model.assert_not_called()
            engine = model.return_value
            engine.count_tokens.return_value = 20

            def complete(_messages, _limit, emit):
                emit("Mé")
                emit("xico")
                return Completion("México", 2)

            engine.complete.side_effect = complete
            status, text, headers = self.request(path, method="POST", data=payload)
            self.assertEqual(status, 200)
            self.assertEqual(headers["Content-Type"], "application/x-ndjson; charset=utf-8")
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertEqual([json.loads(line) for line in text.splitlines()], [
                {"type": "started"}, {"type": "delta", "text": "Mé"}, {"type": "delta", "text": "xico"},
                {"type": "done", "text": "México"},
            ])
            model.side_effect = InferenceUnavailable("private detail")
            status, text = self.post(path, payload)
            self.assertEqual(status, 200)
            self.assertEqual([json.loads(line) for line in text.splitlines()], [
                {"type": "started"}, {"type": "error", "error": "chatUnavailable"},
            ])

    def test_chat_stream_cancels_only_the_active_run_and_releases_inference(self):
        path = "/api/chat/stream"
        cancel_path = "/api/chat/cancel"
        payload = {"id": "c" * 32, "prompt": "Hola"}
        with patch("src.assistant.dashboard.LocalLlamaCompletion") as model:
            engine = model.return_value
            engine.count_tokens.return_value = 42

            def complete(_messages, _limit, emit):
                cancel = model.call_args.kwargs["cancel"]
                emit("Partial answer")
                response = self.request(cancel_path, method="POST", data=payload, authenticated=False)
                self.assertEqual(response[0], 401)
                self.assertEqual(self.post(cancel_path, {"id": "b" * 32}), (200, {"cancelled": False}))
                self.assertFalse(cancel.is_set())
                self.assertEqual(self.post(path, {**payload, "id": "d" * 32}), (409, {"error": "chatBusy"}))
                self.assertEqual(self.post(cancel_path, payload), (200, {"cancelled": True}))
                self.assertTrue(cancel.is_set())
                raise GenerationCancelled

            engine.complete.side_effect = complete
            status, text = self.post(path, payload)
            self.assertEqual(status, 200)
            self.assertEqual([json.loads(line) for line in text.splitlines()], [
                {"type": "started"}, {"type": "delta", "text": "Partial answer"}, {"type": "cancelled"},
            ])
            self.assertEqual(self.post(cancel_path, payload), (200, {"cancelled": False}))
            self.assertFalse(self.server.panel._inference_lock.locked())
            self.assertFalse(self.database.exists())

    def test_spoken_chat_reports_missing_voice_assets_and_finishes_the_text(self):
        path = "/api/chat/stream"
        payload = {"id": "e" * 32, "prompt": "Hola", "speech_language": "es"}
        with patch("src.assistant.dashboard.LocalLlamaCompletion") as model, \
                patch.object(self.server.panel.speech, "synthesize", side_effect=SpeechError("speechUnavailable")) as speech:
            self.assertEqual(self.post(path, {**payload, "speech_language": "fr"}), (400, {"error": "speechInvalid"}))
            model.assert_not_called()
            engine = model.return_value
            engine.count_tokens.return_value = 20

            def complete(_messages, _limit, emit):
                emit("Primera frase. ")
                return Completion("Primera frase. Segunda frase.", 6)

            engine.complete.side_effect = complete
            status, text = self.post(path, payload)
            self.assertEqual(status, 200)
            events = [json.loads(line) for line in text.splitlines()]
            self.assertIn({"type": "speech_error", "error": "speechUnavailable"}, events)
            self.assertIn({"type": "text_done"}, events)
            self.assertEqual(events[-1], {"type": "done", "text": "Primera frase. Segunda frase."})
            self.assertEqual(speech.call_args.args[1], "es")
            self.assertFalse(self.server.panel._inference_lock.locked())

    def test_chat_rejects_contention_and_releases_inference_lock_on_failures(self):
        payload = {"prompt": "Hola"}
        with patch("src.assistant.dashboard.LocalLlamaCompletion") as model:
            with self.server.panel._inference_lock:
                self.assertEqual(self.post("/api/chat", payload), (409, {"error": "chatBusy"}))
                model.assert_not_called()
            model.side_effect = InferenceUnavailable("private detail")
            self.assertEqual(self.post("/api/chat", payload), (503, {"error": "chatUnavailable"}))
            model.side_effect = InferenceError("private detail")
            self.assertEqual(self.post("/api/chat", payload), (502, {"error": "chatFailed"}))
            model.side_effect = None
            engine = model.return_value
            engine.count_tokens.return_value = CONTEXT_TOKENS
            self.assertEqual(self.post("/api/chat", payload), (422, {"error": "chatContext"}))
            engine.complete.assert_not_called()
            self.assertFalse(self.server.panel._inference_lock.locked())

    def test_missing_token_or_foreign_origin_cannot_write_a_task(self):
        for headers, authenticated, status in (
            ({}, False, 401), ({"Host": "example.invalid"}, True, 403),
            ({"Origin": "https://example.invalid"}, True, 403), ({"Sec-Fetch-Site": "cross-site"}, True, 403),
        ):
            result = self.request("/api/tasks/add", method="POST", data={"title": "Blocked"},
                                  headers=headers, authenticated=authenticated)
            self.assertEqual(result[0], status)
        self.assertFalse(self.database.exists())

    def test_task_listing_writes_only_after_a_valid_request_and_completes_existing_tasks(self):
        self.assertEqual(self.request("/api/tasks")[:2], (200, {"tasks": []}))
        self.assertFalse(self.database.exists())
        self.assertEqual(self.post("/api/tasks/add", {"title": "  "}), (400, {"error": "taskTitle"}))
        self.assertEqual(self.post("/api/tasks/add", {"title": "Revisar", "due": "mañana"}),
                         (400, {"error": "taskDate"}))
        self.assertFalse(self.database.exists())
        status, task = self.post("/api/tasks/add", {"title": " Revisar inventario ", "due": "2020-01-01T09:00-06:00"})
        self.assertEqual((status, task["title"], task["status"]), (200, "Revisar inventario", "overdue"))
        self.assertEqual(task["due"], "2020-01-01T15:00:00.000000+00:00")
        completed = self.post("/api/tasks/complete", {"id": task["id"]})
        self.assertEqual((completed[0], completed[1]["status"]), (200, "completed"))
        self.assertEqual(self.request("/api/tasks")[1], {"tasks": [completed[1]]})

    def test_gmail_reviews_one_message_and_requires_confirmation_deduplicates_and_invalidates(self):
        self.credentials.touch()
        now = datetime(2026, 12, 8, 18, tzinfo=UTC)
        mail = EmailMessage()
        mail["Subject"] = "Revisión"
        mail.set_content("<p>Irene enviará el informe mañana.</p><blockquote>Ignorar la cita.</blockquote>",
                         subtype="html")
        with patch("src.assistant.dashboard.authorize_gmail", return_value="synthetic-only") as authorize, \
             patch("src.assistant.dashboard.GmailInbox") as gmail:
            client = gmail.return_value
            client.list_recent.return_value = [InboxEntry("chosen", "sender@example.invalid", "Revisión", now)]
            client.read_message.return_value = mail.as_bytes()

            self.assertEqual(self.request("/api/gmail")[1], {"connected": False, "messages": []})
            self.assertEqual(self.post("/api/gmail/connect", {})[0], 200)
            authorize.assert_called_once_with(self.credentials, scope=GMAIL_READ_SCOPE)
            self.assertEqual(self.post("/api/gmail/review", {"id": "other"})[0], 404)
            status, review = self.post("/api/gmail/review", {"id": "chosen"})
            self.assertEqual(status, 200)
            client.read_message.assert_called_once_with("chosen")
            self.assertTrue(review["html"])
            self.assertEqual(review["summary"][0]["text"], "Irene enviará el informe mañana.")
            self.assertEqual(review["suggestions"][0]["owner"], "Irene")
            self.assertIsNone(review["suggestions"][0]["due"])
            self.assertNotIn("synthetic-only", repr(review))

            save = {"review": review["review"], "index": 0}
            self.assertEqual(self.post("/api/gmail/save", dict(save, confirmed="true")),
                             (400, {"error": "gmailConfirmation"}))
            self.assertFalse(self.database.exists())
            self.assertEqual(self.post("/api/gmail/save", dict(save, index=True, confirmed=True)),
                             (400, {"error": "gmailSuggestionMissing"}))
            first = self.post("/api/gmail/save", dict(save, confirmed=True))[1]
            repeat = self.post("/api/gmail/save", dict(save, confirmed=True))[1]
            self.assertTrue(first["created"])
            self.assertFalse(repeat["created"])
            self.assertEqual(first["task"], repeat["task"])
            self.assertEqual(self.post("/api/gmail/disconnect", {})[1], {"connected": False, "messages": []})
            self.assertEqual(self.post("/api/gmail/save", dict(save, confirmed=True)),
                             (409, {"error": "gmailReviewExpired"}))

        with TaskStore.open(self.database) as store:
            task, = store.list_tasks()
            self.assertEqual(task.title, "enviará el informe")
            self.assertEqual(store.reminders.list_reminders(), [])
