import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { createContext, runInContext } from "node:vm";

const originalZone = process.env.TZ;
process.env.TZ = "America/Mexico_City";
test.after(() => {
  if (originalZone === undefined) delete process.env.TZ;
  else process.env.TZ = originalZone;
});

const scripts = createContext({ TextEncoder });
for (const name of ["reminder-draft", "appointment-draft"]) {
  const asset = new URL(`../../src/assistant/dashboard_assets/${name}.js`, import.meta.url);
  runInContext(readFileSync(asset, "utf8"), scripts, { filename: asset.pathname });
}
const parse = runInContext("parseAppointmentDraft", scripts);
const review = runInContext("reviewAppointmentDraft", scripts);
const localValue = runInContext("localReminderValue", scripts);
const serialize = runInContext("serializeAppointmentCalendar", scripts);
const now = new Date(2026, 11, 15, 12);
const fields = { title: "Revisión", date: "2026-12-18", time: "23:45", duration: "30" };
const identity = { id: "91557fba-3bea-4d47-9df0-16241add9b12", stamp: new Date("2026-12-15T16:05:06Z") };

test("a bare hour keeps the date and duration and awaits clarification", () => {
  assert.deepEqual({ ...parse("Agenda una revisión el viernes a las 11 por 30 minutos", now) }, {
    title: "una revisión", date: "2026-12-18", time: "", duration: "30", issue: "appointmentMeridiem",
  });
  assert.equal(parse("Agenda una revisión el viernes a las 11 p. m. por 30 minutos", now).time, "23:00");
  assert.equal(parse("Agenda una revisión el viernes a las 12 a.m. por 30 minutos", now).time, "00:00");
});

test("a partial draft leaves unspecified fields blank and catches an invalid date", () => {
  assert.deepEqual({ ...parse("Agenda revisión mañana", now) }, {
    title: "revisión", date: "2026-12-16", time: "", duration: "", issue: null,
  });
  const invalid = parse("Crea una cita el 2026-02-30 a las 09:00 por 1 hora", now);
  assert.equal(invalid.date, "");
  assert.equal(invalid.time, "09:00");
  assert.equal(invalid.duration, "60");
  assert.equal(invalid.issue, "appointmentDate");
  assert.equal(parse("Agenda la revisión el miércoles a las 25:00 por 20 minutos", now).issue, "appointmentTime");
});

test("competing dates or hours require a single choice and other Chat requests pass through", () => {
  assert.equal(parse("Agenda revisión el viernes o el sábado a las 09:00 por 30 minutos", now).issue,
    "appointmentAlternatives");
  assert.equal(parse("Agenda revisión el viernes a las 09:00 o a las 10:00 por 30 minutos", now).issue,
    "appointmentAlternatives");
  for (const input of ["¿Qué tengo hoy?", "Programa un script", "Crea una imagen", "No agendes nada"]) {
    assert.equal(parse(input, now), null);
  }
});

test("validated start and end preserve elapsed duration across local midnight", () => {
  const result = review(fields, now);
  assert.equal(result.zone, "America/Mexico_City");
  assert.equal(result.start.toISOString(), "2026-12-19T05:45:00.000Z");
  assert.equal(localValue(result.end), "2026-12-19T00:15:00");
  assert.equal(result.end - result.start, 30 * 60_000);
  const edited = review({ ...fields, title: "<b>Revisión</b>", duration: "45" }, now);
  assert.equal(edited.title, "<b>Revisión</b>");
  assert.equal(localValue(edited.end), "2026-12-19T00:30:00");
});

test("the form rejects missing fields, past starts, and invalid duration values", () => {
  for (const [edit, issue] of [
    [{ title: "" }, "appointmentTitle"],
    [{ title: "x".repeat(241) }, "appointmentTitle"],
    [{ date: "" }, "appointmentDate"],
    [{ time: "" }, "appointmentTime"],
    [{ date: "2026-12-14" }, "appointmentPast"],
    ...["", "0", "1.5", "1441", "1e2"].map((duration) => [{ duration }, "appointmentDuration"]),
  ]) assert.equal(review({ ...fields, ...edit }, now).issue, issue);
});

test("the local-time resolver rejects skipped or repeated hours and duration stays elapsed through DST", (context) => {
  process.env.TZ = "America/New_York";
  context.after(() => { process.env.TZ = "America/Mexico_City"; });
  const earlier = new Date(2026, 0, 1);
  assert.equal(review({ ...fields, date: "2026-03-08", time: "02:30" }, earlier).issue, "appointmentTime");
  assert.equal(review({ ...fields, date: "2026-11-01", time: "01:30" }, earlier).issue, "appointmentTime");
  const spring = review({ ...fields, date: "2026-03-08", time: "01:30", duration: "60" }, earlier);
  assert.equal(localValue(spring.end), "2026-03-08T03:30:00");
  assert.equal(spring.end - spring.start, 60 * 60_000);
});

test("the export describes one event in UTC across local midnight", () => {
  const result = review(fields, now);
  const expected = [
    "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Kira AI Assistant//Appointment Export//EN", "BEGIN:VEVENT",
    `UID:${identity.id}@kira.local`, "DTSTAMP:20261215T160506Z", "DTSTART:20261219T054500Z", "DTEND:20261219T061500Z",
    "SUMMARY:Revisión", "END:VEVENT", "END:VCALENDAR", "",
  ].join("\r\n");
  assert.equal(serialize(result, identity), expected);
});

test("the exported instants preserve elapsed time across a daylight-saving transition", (context) => {
  process.env.TZ = "America/New_York";
  context.after(() => { process.env.TZ = "America/Mexico_City"; });
  const spring = review({ ...fields, date: "2026-03-08", time: "01:30", duration: "60" }, new Date(2026, 0, 1));
  const calendar = serialize(spring, identity);
  assert.ok(calendar.includes("DTSTART:20260308T063000Z\r\nDTEND:20260308T073000Z\r\n"));
  assert.equal(localValue(spring.end), "2026-03-08T03:30:00");
});

test("summary text is escaped and folded within UTF-8 byte limits", () => {
  const reviewResult = review(fields, now);
  const longTitle = "á🗓️".repeat(34);
  const title = `Agenda, revisión; zona\\equipo\r\nATTENDEE:mailto:unknown@example.invalid ${longTitle}`;
  const calendar = serialize({ ...reviewResult, title }, identity);
  const encoded = Buffer.from(calendar, "utf8").toString("utf8");
  assert.ok(encoded.split("\r\n").every((line) => Buffer.byteLength(line, "utf8") <= 75));
  assert.ok(encoded.includes("\r\n "));
  assert.ok(!encoded.includes("\uFFFD"));
  assert.ok(!encoded.split("\r\n").some((line) => line.startsWith("ATTENDEE")));
  const unfolded = encoded.replace(/\r\n /g, "");
  assert.ok(unfolded.includes(`SUMMARY:Agenda\\, revisión\\; zona\\\\equipo\\nATTENDEE:mailto:unknown@example.invalid ${longTitle}\r\n`));
});

test("the serializer rejects invalid ranges and control characters", () => {
  const result = review(fields, now);
  const cases = [{ ...result, end: result.start }, { ...result, end: new Date("+010000-01-01T00:00:00Z") },
    { ...result, title: "Cita\x00inválida" }];
  for (const invalid of cases) assert.throws(() => serialize(invalid, identity), { name: "RangeError" });
});
