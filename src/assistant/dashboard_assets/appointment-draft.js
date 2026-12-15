"use strict";

const appointmentCommand = /^(?:ag[eé]nda(?:me)?(?=$|[ ,])|(?:programa|crea) +(?=(?:(?:una?|la|el) +)?(?:cita|reuni[oó]n|evento|revisi[oó]n|llamada)\b))/iu;
const appointmentDay = "(?:hoy|mañana|pasado mañana|lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo|\\d{4}-\\d{2}-\\d{2})";
const appointmentDateTail = new RegExp(`(?:^|[ ,]+)(?:el +)?(${appointmentDay})$`, "iu");
const appointmentAlternatives = new RegExp(`(?:^|[ ,])(?:o|y) +(?:(?:el +)?${appointmentDay}(?=$|[ ,])|a las?\\b|(?:por|durante) +\\d|\\d{1,2}:\\d{2}\\b|agenda\\b)`, "iu");
const appointmentWeekdays = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];
const appointmentMaxMinutes = 1440;

function appointmentDateValue(value, now) {
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const utc = new Date(value + "T00:00:00Z");
    return Number.isFinite(utc.getTime()) && utc.toISOString().slice(0, 10) === value ? value : "";
  }
  const day = value.toLowerCase().replace("miercoles", "miércoles").replace("sabado", "sábado");
  const calendar = new Date(now);
  const relative = { hoy: 0, "mañana": 1, "pasado mañana": 2 };
  const delta = relative[day] ?? (appointmentWeekdays.indexOf(day) - calendar.getDay() + 7) % 7;
  calendar.setDate(calendar.getDate() + delta);
  return localReminderValue(calendar).slice(0, 10);
}

function parseAppointmentDraft(prompt, now = new Date()) {
  prompt = prompt.trim();
  if (!appointmentCommand.test(prompt)) return null;
  let remaining = prompt.replace(appointmentCommand, "").replace(/^[ ,]+|[.!?]+$/gu, "").trim();
  if (appointmentAlternatives.test(remaining)) {
    return { title: "", date: "", time: "", duration: "", issue: "appointmentAlternatives" };
  }
  const draft = { title: "", date: "", time: "", duration: "", issue: null };
  const duration = /(?:^|[ ,]+)(?:por|durante) +(\d{1,4}) +(minutos?|horas?)$/iu.exec(remaining);
  if (duration) {
    const minutes = Number(duration[1]) * (duration[2].toLowerCase().startsWith("hora") ? 60 : 1);
    draft.duration = String(minutes);
    remaining = remaining.slice(0, duration.index).trim();
  }
  const clock = /(?:^|[ ,]+)a +las? +(\d{1,2})(?::(\d{2}))?(?: *(a\.? *m\.?|p\.? *m\.?))?$/iu.exec(remaining);
  if (clock) {
    let hour = Number(clock[1]);
    const minute = Number(clock[2] || 0);
    const meridiem = clock[3]?.toLowerCase();
    if (hour > 23 || minute > 59 || (meridiem && (hour < 1 || hour > 12))) {
      draft.issue = "appointmentTime";
    } else if (!meridiem && !clock[2] && hour >= 1 && hour <= 12) {
      draft.issue = "appointmentMeridiem";
    } else {
      if (meridiem) hour = hour % 12 + (meridiem.startsWith("p") ? 12 : 0);
      draft.time = [hour, minute].map((number) => String(number).padStart(2, "0")).join(":");
    }
    remaining = remaining.slice(0, clock.index).trim();
  }
  const date = appointmentDateTail.exec(remaining);
  if (date) {
    draft.date = appointmentDateValue(date[1], now);
    if (!draft.date && !draft.issue) draft.issue = "appointmentDate";
    remaining = remaining.slice(0, date.index).trim();
  }
  draft.title = remaining;
  return draft;
}

function reviewAppointmentDraft(fields, now = new Date()) {
  const title = fields.title.trim();
  const start = resolveReminderTime(`${fields.date}T${fields.time}`);
  const duration = Number(fields.duration);
  if (!title || title.length > 240) return { issue: "appointmentTitle", field: "appointment-title" };
  if (!fields.date) return { issue: "appointmentDate", field: "appointment-date" };
  if (!start) return { issue: "appointmentTime", field: "appointment-time" };
  if (start <= now) return { issue: "appointmentPast", field: "appointment-date" };
  if (!/^\d{1,4}$/.test(fields.duration) || duration < 1 || duration > appointmentMaxMinutes) {
    return { issue: "appointmentDuration", field: "appointment-duration" };
  }
  const end = new Date(start.getTime() + duration * 60_000);
  return { title, start, end, duration, zone: Intl.DateTimeFormat().resolvedOptions().timeZone };
}
