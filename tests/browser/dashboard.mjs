import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { existsSync } from "node:fs";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import test from "node:test";
import { setTimeout as delay } from "node:timers/promises";

const dashboardFixture = `
from datetime import UTC, datetime
from email.message import EmailMessage
from os import environ
from unittest.mock import patch

from src.assistant.chat import Completion, InferenceError
from src.assistant.dashboard import main
from src.assistant.gmail import InboxEntry
from src.assistant.llama import LocalLlamaCompletion
from src.assistant.voice import LocalWhisper, _audio_frames

subject = "<b>Informe de prueba</b>"
message = EmailMessage()
message["Subject"] = subject
message.set_content("Irene enviará el informe mañana.")
def transcribe(recording, language):
    _audio_frames(recording)
    return f"<b>Microphone fixture ({language})</b>"

def complete(messages, max_tokens, emit):
    prompt = messages[-1]["content"]
    if prompt == "Simulate a failed reply":
        raise InferenceError("synthetic failure")
    if "clave del taller?" in prompt:
        assert "faro azul" in messages[1]["content"]
        return Completion("<b>faro azul</b>", 3)
    return Completion("Entendido.", 3)

with patch("src.assistant.dashboard.authorize_gmail", return_value="synthetic"), \\
     patch("src.assistant.dashboard.GmailInbox") as inbox, \\
     patch("src.assistant.dashboard.LocalWhisper") as voice, \\
     patch("src.assistant.dashboard.LocalLlamaCompletion") as chat:
    inbox.return_value.list_recent.return_value = [
        InboxEntry("test-message", "sender@example.invalid", subject, datetime(2026, 12, 8, tzinfo=UTC)),
    ]
    inbox.return_value.read_message.return_value = message.as_bytes()
    voice.return_value.ready.return_value = True
    voice.return_value.transcribe.side_effect = LocalWhisper().transcribe if environ.get("DASHBOARD_VOICE_FIXTURE") else transcribe
    if environ.get("DASHBOARD_REAL_CHAT"):
        chat.side_effect = LocalLlamaCompletion
    else:
        engine = chat.return_value
        engine.count_tokens.return_value = 32
        engine.complete.side_effect = complete
    raise SystemExit(main())
`;

async function until(check, description, timeout = 8000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) {
    const result = await check();
    if (result) return result;
    await delay(40);
  }
  assert.fail(`Timed out waiting for ${description}`);
}

test("local dashboard voice, chat, overview, Tasks and Gmail", { timeout: 145000 }, async (context) => {
  const browser = process.env.DASHBOARD_BROWSER || [
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
  ].find(existsSync);
  assert.ok(browser, "Set DASHBOARD_BROWSER to an installed Chromium browser executable.");
  const voiceFixture = process.env.DASHBOARD_VOICE_FIXTURE;
  const realChat = Boolean(process.env.DASHBOARD_REAL_CHAT);
  const directory = await mkdtemp(join(tmpdir(), "assistant-dashboard-test-"));
  const profile = join(directory, "profile");

  let server;
  let chromium;
  let socket;
  let browserClosed;
  let send;
  context.after(async () => {
    if (socket?.readyState === WebSocket.OPEN) {
      await Promise.race([send("Browser.close").catch(() => {}), delay(1500)]);
      socket.close();
    }
    chromium?.kill();
    server?.kill();
    if (browserClosed) await Promise.race([browserClosed, delay(1500)]);
    await rm(directory, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  });

  const config = join(directory, "synthetic.json");
  await writeFile(config, "{}");
  server = spawn(resolve(".venv/Scripts/python.exe"), [
    "-B", "-X", "utf8", "-c", dashboardFixture, "--no-browser", "--port", "0",
    "--reminder-db", join(directory, "tasks.sqlite3"), "--client-config", config,
  ], { stdio: ["ignore", "pipe", "inherit"] });
  let serverOutput = "";
  server.stdout.setEncoding("utf8").on("data", (chunk) => { serverOutput += chunk; });
  const url = await until(() => serverOutput.match(/http:\/\/127\.0\.0\.1:\d+\/#[-\w]+/)?.[0], "dashboard launcher");

  chromium = spawn(browser, [
    "--headless=new", "--disable-gpu", "--disable-background-networking", "--no-first-run", "--remote-debugging-port=0",
    "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
    ...(voiceFixture ? [`--use-file-for-fake-audio-capture=${resolve(voiceFixture)}%noloop`] : []),
    `--user-data-dir=${profile}`, "about:blank",
  ], { stdio: "ignore" });
  browserClosed = once(chromium, "exit");
  const port = await until(async () => {
    const address = await readFile(join(profile, "DevToolsActivePort"), "utf8").catch(() => "");
    return address.split(/\r?\n/)[0];
  }, "Chromium debugging port");
  const pages = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  socket = new WebSocket(pages.find((page) => page.type === "page").webSocketDebuggerUrl);
  await until(() => socket.readyState === WebSocket.OPEN, "Chromium debugging session");

  let nextId = 0;
  const pending = new Map();
  const requests = [];
  const errors = [];
  socket.addEventListener("message", ({ data }) => {
    const reply = JSON.parse(data);
    if (reply.method === "Network.requestWillBeSent") requests.push(new URL(reply.params.request.url).pathname);
    if (reply.method === "Runtime.exceptionThrown") errors.push(reply.params.exceptionDetails.text);
    const complete = pending.get(reply.id);
    if (complete) {
      pending.delete(reply.id);
      complete(reply);
    }
  });
  send = (method, params = {}) => new Promise((resolveReply, rejectReply) => {
    const id = ++nextId;
    const timer = setTimeout(() => rejectReply(new Error(`Chromium did not answer ${method}`)), 5000);
    pending.set(id, ({ error, result }) => {
      clearTimeout(timer);
      if (error) rejectReply(new Error(error.message));
      else resolveReply(result);
    });
    socket.send(JSON.stringify({ id, method, params }));
  });
  async function evaluate(expression) {
    const result = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    assert.equal(result.exceptionDetails, undefined, expression);
    return result.result.value;
  }
  const click = (id) => evaluate(`document.getElementById(${JSON.stringify(id)}).click()`);
  const content = (id) => evaluate(`document.getElementById(${JSON.stringify(id)})?.textContent`);
  async function clickVoice() {
    const point = await evaluate(`(() => {
      const button = document.getElementById('voice-action');
      button.scrollIntoView({ block: 'center' });
      const { x, y, width, height } = button.getBoundingClientRect();
      return { x: x + width / 2, y: y + height / 2 };
    })()`);
    for (const type of ["mousePressed", "mouseReleased"]) {
      await send("Input.dispatchMouseEvent", { type, ...point, button: "left", clickCount: 1 });
    }
  }

  await send("Runtime.enable");
  await send("Network.enable");
  await send("Page.navigate", { url });
  await until(async () => await content("count-open") === "0", "empty real task database");
  assert.equal(await content("voice-status"), "En espera");

  await evaluate(`globalThis.captureMic = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = () => Promise.reject(new DOMException('', 'NotAllowedError'));`);
  await clickVoice();
  await until(async () => (await content("voice-caption")).includes("bloqueado"), "denied microphone permission");
  assert.ok(!requests.includes("/api/voice/transcribe"));

  await evaluate(`navigator.mediaDevices.getUserMedia = async (options) => {
    globalThis.lastMic = await captureMic(options);
    return lastMic;
  };`);
  await clickVoice();
  await until(async () => await content("voice-status") === "Grabando", "microphone capture");
  await click("voice-cancel");
  assert.equal(await content("voice-status"), "En espera");
  assert.equal(await evaluate(`lastMic.getTracks().every((track) => track.readyState === 'ended')`), true);
  assert.ok(!requests.includes("/api/voice/transcribe"));

  await clickVoice();
  await until(async () => await content("voice-status") === "Grabando", "new microphone capture");
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: "reduce" }] });
  assert.equal(await evaluate(`getComputedStyle(document.querySelector('.voice-orbit.outer')).animationName`), "none");
  await click("language");
  assert.equal(await content("voice-status"), "Recording");
  const recordSeconds = voiceFixture ? 15 : 0.5;
  await until(() => evaluate(`state.capture?.length > state.capture?.context.sampleRate * ${recordSeconds}`),
    "PCM data from browser", (recordSeconds + 5) * 1000);
  const stop = performance.now();
  await clickVoice();
  await until(async () => await content("voice-status") === "Transcript", "local transcription result", 48000);
  if (voiceFixture) {
    assert.match(await content("voice-caption"), /plantas.*ropa/i);
    context.diagnostic(`Stop to visible transcript via real Whisper: ${((performance.now() - stop) / 1000).toFixed(2)} s`);
  } else {
    assert.equal(await content("voice-caption"), "<b>Microphone fixture (es)</b>");
  }
  assert.equal(await evaluate(`document.querySelector('#voice-caption b') === null`), true);
  assert.equal(await evaluate(`lastMic.getTracks().every((track) => track.readyState === 'ended')`), true);
  assert.equal(requests.filter((path) => path === "/api/voice/transcribe").length, 1);
  assert.ok(!requests.includes("/api/chat"));

  const transcript = await content("voice-caption");
  assert.equal(await content("voice-review"), "Review before sending");
  await click("voice-review");
  assert.deepEqual(await evaluate(`[state.view, document.activeElement.id, document.getElementById('chat-draft').value]`),
    ["chat", "chat-draft", transcript]);
  assert.ok(!requests.includes("/api/chat"));

  const draft = (text) => evaluate(`(() => {
    const field = document.getElementById('chat-draft');
    field.value = ${JSON.stringify(text)};
    field.dispatchEvent(new Event('input'));
  })()`);
  if (!realChat) {
    await draft("Simulate a failed reply");
    await click("chat-send");
    await until(async () => (await content("chat-status")).includes("ready to retry"), "failed chat reply");
    assert.equal(await evaluate(`document.getElementById('chat-draft').value`), "Simulate a failed reply");
    assert.equal(await evaluate(`document.getElementById('chat-log').children.length`), 0);
  }

  const edited = "La clave del taller es faro azul. Responde solo con la palabra entendido.";
  await draft(edited);
  await click("voice-review");
  assert.equal(await evaluate(`document.getElementById('chat-draft').value`), edited);
  assert.match(await content("chat-status"), /already have a draft/);
  let sentAt = performance.now();
  await click("chat-send");
  if (realChat) {
    assert.equal(await evaluate(`document.getElementById('voice-action').disabled`), true);
    await until(() => evaluate(`request('/api/voice/transcribe', new Uint8Array([0]).buffer, 'es')
      .then(() => false, (error) => error.message === 'voiceBusy')`), "voice defers while chat holds the model lock", 3000);
  }
  async function chatResult(check, description) {
    await until(async () => {
      const error = await evaluate(`state.chatStatus?.error ? state.chatStatus.key : null`);
      assert.ok(!error, `${description} failed with ${error}`);
      return check();
    }, description, 55000);
  }
  await chatResult(async () => (await content("chat-log")).includes(edited), "reply to the edited transcript");
  const answer = () => evaluate(`document.querySelector('#chat-log .assistant:last-child p')?.textContent`);
  assert.match(await answer(), /entendido/i);
  assert.equal(await evaluate(`document.getElementById('chat-draft').value`), "");
  if (realChat) context.diagnostic(`Edited transcript to visible Qwen reply: ${((performance.now() - sentAt) / 1000).toFixed(2)} s`);

  await draft("¿Cuál es la clave del taller? Responde solo con la clave.");
  sentAt = performance.now();
  await click("chat-send");
  await chatResult(async () => /faro azul/i.test((await answer()) || ""), "follow-up with conversational context");
  if (!realChat) {
    assert.equal(await answer(), "<b>faro azul</b>");
    assert.equal(await evaluate(`document.querySelector('#chat-log b') === null`), true);
  } else context.diagnostic(`Contextual follow-up to visible Qwen reply: ${((performance.now() - sentAt) / 1000).toFixed(2)} s`);

  await click("chat-reset");
  assert.equal(await content("chat-log"), "");
  await click("voice-review");
  assert.equal(await evaluate(`document.getElementById('chat-draft').value`), transcript);
  await send("Page.reload");
  await until(async () => await content("voice-status") === "Standing by", "saved English setting after reload");
  assert.equal(await evaluate(`document.getElementById('chat-draft').value`), "");
  await click("language");

  await evaluate(`document.getElementById('tab-home').dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }))`);
  assert.deepEqual(await evaluate(`[document.activeElement.id, document.getElementById('view-tasks').hidden, document.getElementById('tab-home').tabIndex]`), ["tab-tasks", false, -1]);
  await evaluate(`document.getElementById('task-title').value = 'Tarea sintética'; document.getElementById('task-form').requestSubmit()`);
  await until(async () => await content("count-open") === "1", "saved task in overview");
  await click("tab-home");
  assert.match(await content("home-tasks"), /Tarea sintética/);
  await click("tab-tasks");
  await evaluate(`document.querySelector('#tasks-list button').click()`);
  await until(async () => await content("count-completed") === "1", "completed task in overview");

  await click("tab-home");
  await click("home-gmail");
  assert.equal(await evaluate(`document.getElementById('view-gmail').hidden`), false);
  assert.ok(!requests.includes("/api/gmail/connect"));
  await click("connect-gmail");
  await until(async () => await content("home-gmail-title") === "<b>Informe de prueba</b>", "synthetic Gmail headers");
  await click("tab-home");
  assert.ok(!requests.includes("/api/gmail/review"));
  assert.equal(await evaluate(`document.querySelector('#home-gmail-title b') === null`), true);
  await click("home-gmail");
  await until(async () => (await content("gmail-review")).includes("Irene enviará el informe"), "selected email review");
  assert.equal(await evaluate(`new Promise((resolve) => {
    const suggestion = document.querySelector('#gmail-review .suggestion button');
    const dialog = document.getElementById('save-dialog');
    suggestion.click();
    dialog.addEventListener('close', () => resolve(dialog.open), { once: true });
    document.getElementById('cancel-save').click();
    suggestion.click();
  })`), true);
  assert.ok(!requests.includes("/api/gmail/save"));
  await click("confirm-save");
  await until(async () => await content("count-open") === "1", "confirmed Gmail task");
  await click("disconnect-gmail");
  await until(async () => await content("home-gmail-title") === "Abrir Gmail", "cleared Gmail shortcut");

  for (const width of [1440, 390, 320]) {
    await send("Emulation.setDeviceMetricsOverride", { width, height: 900, deviceScaleFactor: 1, mobile: false });
    for (const view of ["home", "tasks", "gmail", "chat"]) {
      await click(`tab-${view}`);
      assert.ok(await evaluate("document.documentElement.scrollWidth <= window.innerWidth"), `${view} overflows at ${width}px`);
    }
  }
  assert.deepEqual(errors, []);
});
