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

const scripts = createContext({});
for (const name of ["reminder-draft", "appointment-draft"]) {
  const asset = new URL(`../../src/assistant/dashboard_assets/${name}.js`, import.meta.url);
  runInContext(readFileSync(asset, "utf8"), scripts, { filename: asset.pathname });
}
const parse = runInContext("parseAppointmentDraft", scripts);
const review = runInContext("reviewAppointmentDraft", scripts);
const localValue = runInContext("localReminderValue", scripts);
const now = new Date(2026, 11, 15, 12);
const fields = { title: "Revisión", date: "2026-12-18", time: "23:45", duration: "30" };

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
