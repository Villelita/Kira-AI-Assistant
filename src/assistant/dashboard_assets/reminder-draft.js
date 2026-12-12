"use strict";

const reminderCommand = /^recu[ée]rdame(?=$|[ \t,])/iu;
const reminderUnits = { segundo: 1000, minuto: 60_000, hora: 3_600_000 };

function localReminderValue(date) {
  const pad = (number) => String(number).padStart(2, "0");
  const year = String(date.getFullYear()).padStart(4, "0");
  const day = [year, pad(date.getMonth() + 1), pad(date.getDate())].join("-");
  const time = [date.getHours(), date.getMinutes(), date.getSeconds()].map(pad).join(":");
  return `${day}T${time}`;
}

function resolveReminderTime(value) {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?$/.test(value)) return null;
  const local = value.length === 16 ? `${value}:00` : value;
  const date = new Date(local);
  if (!Number.isFinite(date.getTime()) || localReminderValue(date) !== local) return null;

  // A repeated wall time can refer to two instants when the offset changes.
  for (const direction of [-1, 1]) {
    const nearby = new Date(date.getTime() + direction * 86_400_000);
    const difference = nearby.getTimezoneOffset() - date.getTimezoneOffset();
    if (difference && localReminderValue(new Date(date.getTime() + difference * 60_000)) === local) return null;
  }
  return date;
}

function parseReminderDraft(prompt, now = new Date()) {
  prompt = prompt.trim();
  if (!reminderCommand.test(prompt)) return null;
  const request = prompt.replace(reminderCommand, "").replace(/^[ ,\t]+/u, "");
  const relative = /^en +([1-9]\d{0,3}) +(segundo|minuto|hora)s?(?:[ ,]+(.+))?$/iu.exec(request);
  if (relative) {
    const delay = Number(relative[1]) * reminderUnits[relative[2].toLowerCase()];
    const due = new Date(Math.ceil((now.getTime() + delay) / 1000) * 1000);
    return { text: (relative[3] || "").trim(), when: localReminderValue(due), issue: null };
  }

  const dated = /^(hoy|mañana|pasado mañana|el (\d{4}-\d{2}-\d{2})) +a +las? +(\d{1,2})(?::(\d{2}))?(?: *(a\.? *m\.?|p\.? *m\.?)(?= |,|$))?(?:[ ,]+(.+))?$/iu.exec(request);
  if (!dated) return { text: request, when: "", issue: "reminderClarify" };
  const [, day, absolute, hourText, minuteText, period, title] = dated;
  const text = (title || "").trim();
  if (/(?:^|[ ,])(?:o|y) +(?:(?:(?:hoy|mañana|pasado mañana|el \d{4}-\d{2}-\d{2}) +)?a las?\b|\d{1,2}:\d{2}\b)/iu.test(text)) {
    return { text: request, when: "", issue: "reminderClarify" };
  }
  let hour = Number(hourText);
  const minute = Number(minuteText || 0);
  if (period) {
    if (hour < 1 || hour > 12) return { text, when: "", issue: "reminderDate" };
    hour = hour % 12 + (period.toLowerCase().startsWith("p") ? 12 : 0);
  } else if (hour >= 1 && hour <= 12 && !minuteText) {
    return { text, when: "", issue: "reminderMeridiem" };
  }
  if (hour > 23 || minute > 59) return { text, when: "", issue: "reminderDate" };

  const calendar = new Date(now);
  const days = { hoy: 0, "mañana": 1, "pasado mañana": 2 };
  calendar.setDate(calendar.getDate() + (days[day.toLowerCase()] ?? 0));
  const date = absolute || localReminderValue(calendar).slice(0, 10);
  const time = [hour, minute, 0].map((number) => String(number).padStart(2, "0")).join(":");
  const when = `${date}T${time}`;
  const instant = resolveReminderTime(when);
  if (!instant) return { text, when: "", issue: "reminderDate" };
  return { text, when, issue: instant <= now ? "reminderPast" : null };
}
