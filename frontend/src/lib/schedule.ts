/** When each part reaches the age to replace it, and a calendar file of those days. */

/** Today for a part already past it; null when so far off that a date would mean nothing. */
export function dueDate(age: number, replaceAt: number, perWeek: number, today = new Date()): Date | null {
  const days = Math.max(0, Math.floor(((replaceAt - age) / perWeek) * 7));
  if (!(days <= 36_500)) return null;
  return new Date(today.getFullYear(), today.getMonth(), today.getDate() + days);
}

const escape = (text: string) => text.replace(/[\\;,]/g, "\\$&").replace(/\r?\n/g, "\\n");
const two = (value: number) => String(value).padStart(2, "0");
const day = (date: Date) => `${date.getFullYear()}${two(date.getMonth() + 1)}${two(date.getDate())}`;

/** An iCalendar file (RFC 5545) with one all-day entry each. */
export function calendar(entries: { title: string; date: Date }[], stamp = new Date()): string {
  const now = stamp.toISOString().replace(/[-:]|\.\d{3}/g, "");
  const events = entries.flatMap(({ title, date }, i) => [
    "BEGIN:VEVENT",
    `UID:${now}-${i}@foresight`,
    `DTSTAMP:${now}`,
    `DTSTART;VALUE=DATE:${day(date)}`,
    `SUMMARY:${escape(title)}`,
    "END:VEVENT",
  ]);
  return ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Foresight//Replacement planner//EN", ...events, "END:VCALENDAR", ""].join("\r\n");
}
