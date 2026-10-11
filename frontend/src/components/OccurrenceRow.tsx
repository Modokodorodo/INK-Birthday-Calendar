import { TYPE_LABELS, dateRange, parseDate, relativeDays, MONTHS_SHORT, WEEKDAYS_SHORT, weekdayIndex } from "../lib/format";
import type { Occurrence } from "../lib/types";
import { TYPE_COLOR, TypeMark } from "./icons";

export function yearsLabel(o: Occurrence) {
  if (!o.years) return null;
  if (o.event_type === "birthday") {
    return o.days_until > 0 ? `wordt ${o.years}` : o.days_until === 0 ? `${o.years} jaar` : `werd ${o.years}`;
  }
  return `${o.years} jaar`;
}

/** One calendar item: date block, type marker, title and details. */
export default function OccurrenceRow({
  o,
  onClick,
  showDate = true,
  compact = false,
}: {
  o: Occurrence;
  onClick?: () => void;
  showDate?: boolean;
  compact?: boolean;
}) {
  const d = parseDate(o.date);
  const multi = o.end_date !== o.date;
  const years = yearsLabel(o);
  const Tag = onClick ? "button" : "div";
  return (
    <Tag
      onClick={onClick}
      className={`group flex w-full items-center gap-4 text-left ${compact ? "py-2.5" : "py-3"} ${
        onClick ? "-mx-2 rounded-xl px-2 transition hover:bg-ink/[.035]" : ""
      }`}
    >
      {showDate && (
        <div className="w-12 shrink-0 text-center">
          <div className="font-serif text-[1.65rem] font-medium leading-none tabular">{d.getDate()}</div>
          <div className="mt-1 text-[11px] font-semibold uppercase tracking-wider text-ink-faint">
            {WEEKDAYS_SHORT[weekdayIndex(d)]} · {MONTHS_SHORT[d.getMonth()]}
          </div>
        </div>
      )}
      <TypeMark type={o.event_type} className={TYPE_COLOR[o.event_type]} />
      <div className="min-w-0 flex-1">
        <div className="truncate text-[15px] font-medium">
          {o.time && <span className="mr-2 tabular text-ink-soft">{o.time.slice(0, 5)}</span>}
          {o.title}
        </div>
        <div className="truncate text-[13px] text-ink-faint">
          {TYPE_LABELS[o.event_type]}
          {multi && ` · ${dateRange(o.date, o.end_date)}`}
          {o.category && ` · ${o.category}`}
        </div>
      </div>
      <div className="shrink-0 text-right">
        {years && <div className="text-sm font-medium">{years}</div>}
        <div className="text-[12px] text-ink-faint">{relativeDays(o.days_until)}</div>
      </div>
    </Tag>
  );
}
