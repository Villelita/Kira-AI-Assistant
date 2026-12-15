"use strict";

function calendarPeriod(input) {
  const text = input.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim()
    .replace(/^[¿¡]+|[?!]+$/g, "").trim().replace(/\s+/g, " ");
  const spanish = /^(?:que (?:tengo|(?:citas|eventos) tengo)|(?:mi )?(?:agenda|calendario)|muestrame (?:mi )?(?:agenda|calendario))(?: (?:de|para))? (hoy|esta semana)(?: en (?:mi|el) calendario)?$/u.exec(text);
  if (spanish) return spanish[1] === "hoy" ? "today" : "week";
  const english = /^(?:what do i have|what(?:['’]s| is) on my (?:calendar|agenda)|(?:my )?(?:agenda|calendar)|show my (?:agenda|calendar)) (today|this week)$/u.exec(text);
  if (english) return english[1] === "today" ? "today" : "week";
  return null;
}

function calendarDateKey(date) {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${String(date.getFullYear()).padStart(4, "0")}-${month}-${day}`;
}

function calendarWindow(period, now = new Date()) {
  const start = new Date(now);
  if (period === "week") start.setDate(start.getDate() - (start.getDay() + 6) % 7);
  start.setHours(0, 0, 0, 0);
  const stop = new Date(start);
  stop.setDate(stop.getDate() + (period === "week" ? 7 : 1));
  stop.setHours(0, 0, 0, 0);
  return { first: calendarDateKey(start), stop: calendarDateKey(stop),
    start_utc: start.toISOString(), end_utc: stop.toISOString() };
}

function calendarCivilRange(first, stop, locale) {
  const start = new Date(first + "T00:00:00Z");
  const last = new Date(stop + "T00:00:00Z");
  last.setUTCDate(last.getUTCDate() - 1);
  const formatter = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeZone: "UTC" });
  return formatter.formatRange(start, last);
}

function calendarEventTimes(event, locale) {
  if (event.all_day) return calendarCivilRange(event.start, event.end, locale);
  const start = new Date(event.start);
  const end = new Date(event.end);
  if (start.getTimezoneOffset() !== end.getTimezoneOffset()) {
    const formatter = new Intl.DateTimeFormat(locale, {
      year: "numeric", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "shortOffset",
    });
    return `${formatter.format(start)} – ${formatter.format(end)}`;
  }
  const options = { dateStyle: "medium", timeStyle: "short" };
  return new Intl.DateTimeFormat(locale, options).formatRange(start, end);
}

function calendarEventOrder(left, right) {
  const leftDay = left.all_day ? left.start : calendarDateKey(new Date(left.start));
  const rightDay = right.all_day ? right.start : calendarDateKey(new Date(right.start));
  return leftDay.localeCompare(rightDay) || Number(right.all_day) - Number(left.all_day)
    || new Date(left.start) - new Date(right.start);
}
