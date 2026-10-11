import type { EventType } from "./types";

export const MONTHS = [
  "januari", "februari", "maart", "april", "mei", "juni",
  "juli", "augustus", "september", "oktober", "november", "december",
];
export const MONTHS_SHORT = ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"];
export const WEEKDAYS = ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"];
export const WEEKDAYS_SHORT = ["ma", "di", "wo", "do", "vr", "za", "zo"];

export const TYPE_LABELS: Record<EventType, string> = {
  birthday: "Verjaardag",
  anniversary: "Jubileum",
  holiday: "Feestdag",
  vacation: "Vakantie",
  event: "Afspraak",
  reminder: "Herinnering",
  custom: "Overig",
};

/** Parse "YYYY-MM-DD" as a local calendar date (no timezone shift). */
export function parseDate(iso: string): Date {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function toISO(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export function weekdayIndex(d: Date) {
  return (d.getDay() + 6) % 7; // Monday = 0
}

export function longDate(iso: string, withYear = false) {
  const d = parseDate(iso);
  const base = `${WEEKDAYS[weekdayIndex(d)]} ${d.getDate()} ${MONTHS[d.getMonth()]}`;
  return withYear ? `${base} ${d.getFullYear()}` : base;
}

export function shortDate(iso: string) {
  const d = parseDate(iso);
  return `${d.getDate()} ${MONTHS_SHORT[d.getMonth()]}`;
}

export function dateRange(start: string, end: string) {
  if (start === end) return shortDate(start);
  const a = parseDate(start);
  const b = parseDate(end);
  if (a.getMonth() === b.getMonth() && a.getFullYear() === b.getFullYear()) {
    return `${a.getDate()}–${b.getDate()} ${MONTHS_SHORT[b.getMonth()]}`;
  }
  return `${shortDate(start)} – ${shortDate(end)}`;
}

export function relativeDays(n: number) {
  if (n === 0) return "vandaag";
  if (n === 1) return "morgen";
  if (n === -1) return "gisteren";
  if (n < 0) return `${-n} dagen geleden`;
  if (n < 14) return `over ${n} dagen`;
  if (n < 60) return `over ${Math.round(n / 7)} weken`;
  return `over ${Math.round(n / 30)} maanden`;
}

export function birthdayLabel(month: number, day: number, year?: number | null) {
  return `${day} ${MONTHS[month - 1]}${year ? ` ${year}` : ""}`;
}

export function timeAgo(iso: string | null): string {
  if (!iso) return "nooit";
  const t = new Date(iso.endsWith("Z") ? iso : `${iso}Z`).getTime();
  const mins = Math.round((Date.now() - t) / 60000);
  if (mins < 1) return "zojuist";
  if (mins < 60) return `${mins} min geleden`;
  const h = Math.round(mins / 60);
  if (h < 24) return `${h} uur geleden`;
  const d = Math.round(h / 24);
  return d === 1 ? "gisteren" : `${d} dagen geleden`;
}

export function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]!.toUpperCase())
    .join("");
}
