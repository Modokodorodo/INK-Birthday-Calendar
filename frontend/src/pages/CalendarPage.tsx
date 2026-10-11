import { useMemo, useState } from "react";
import EventForm from "../components/EventForm";
import { useToast } from "../components/feedback";
import { IconChevronLeft, IconChevronRight, IconPlus, IconSearch, TYPE_COLOR, TypeMark } from "../components/icons";
import OccurrenceRow from "../components/OccurrenceRow";
import PersonForm from "../components/PersonForm";
import { EmptyState, ErrorNote, Loading, PageHeader, Segmented } from "../components/ui";
import { api, qs } from "../lib/api";
import { MONTHS, TYPE_LABELS, dateRange, longDate, parseDate, shortDate, toISO, weekdayIndex } from "../lib/format";
import { useApi, useDebounced } from "../lib/hooks";
import type { CalendarEvent, EventType, Occurrence, Person } from "../lib/types";

type Tab = "month" | "agenda" | "manage";

function describeRule(rule: string | null): string {
  if (!rule) return "Eenmalig";
  const map: Record<string, string> = {
    "FREQ=YEARLY": "Elk jaar",
    "FREQ=MONTHLY": "Elke maand",
    "FREQ=WEEKLY": "Elke week",
    "FREQ=WEEKLY;INTERVAL=2": "Om de twee weken",
    "FREQ=DAILY": "Elke dag",
  };
  if (map[rule]) return map[rule];
  if (rule.startsWith("FREQ=YEARLY")) return "Jaarlijks (aangepast)";
  if (rule.startsWith("FREQ=MONTHLY")) return "Maandelijks (aangepast)";
  if (rule.startsWith("FREQ=WEEKLY")) return "Wekelijks (aangepast)";
  return "Aangepaste herhaling";
}

export default function CalendarPage() {
  const [tab, setTab] = useState<Tab>("month");
  const [eventOpen, setEventOpen] = useState(false);
  const [editingEvent, setEditingEvent] = useState<CalendarEvent | null>(null);
  const [defaultDate, setDefaultDate] = useState<string | undefined>();
  const [personOpen, setPersonOpen] = useState(false);
  const [editingPerson, setEditingPerson] = useState<Person | null>(null);
  const [version, setVersion] = useState(0);
  const toast = useToast();

  const bump = () => setVersion((v) => v + 1);

  const openOccurrence = async (o: Occurrence) => {
    try {
      if (o.key.startsWith("p") && o.person_id) {
        setEditingPerson(await api.get<Person>(`/api/persons/${o.person_id}`));
        setPersonOpen(true);
      } else if (o.event_id) {
        setEditingEvent(await api.get<CalendarEvent>(`/api/calendar/events/${o.event_id}`));
        setEventOpen(true);
      } else {
        toast("Feestdagen worden automatisch berekend. Kies de regio bij Instellingen.");
      }
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const newEvent = (date?: string) => {
    setEditingEvent(null);
    setDefaultDate(date);
    setEventOpen(true);
  };

  return (
    <>
      <PageHeader
        eyebrow="Gebeurtenissen"
        title="Kalender"
        action={
          <button className="btn-primary" onClick={() => newEvent()}>
            <IconPlus width={18} height={18} /> <span className="hidden sm:inline">Nieuwe gebeurtenis</span>
            <span className="sm:hidden">Nieuw</span>
          </button>
        }
      />
      <div className="mb-6 max-w-md">
        <Segmented
          ariaLabel="Weergave"
          value={tab}
          onChange={setTab}
          options={[
            { value: "month", label: "Maand" },
            { value: "agenda", label: "Agenda" },
            { value: "manage", label: "Beheren" },
          ]}
        />
      </div>

      {tab === "month" && <MonthView version={version} onOpen={openOccurrence} onNew={newEvent} />}
      {tab === "agenda" && <AgendaView version={version} onOpen={openOccurrence} />}
      {tab === "manage" && (
        <ManageView
          version={version}
          onEdit={(e) => {
            setEditingEvent(e);
            setEventOpen(true);
          }}
          onNew={() => newEvent()}
        />
      )}

      <EventForm
        open={eventOpen}
        event={editingEvent}
        defaultDate={defaultDate}
        onClose={() => setEventOpen(false)}
        onSaved={bump}
      />
      <PersonForm open={personOpen} person={editingPerson} onClose={() => setPersonOpen(false)} onSaved={bump} />
    </>
  );
}

// ---------------------------------------------------------------------------

function MonthView({
  version,
  onOpen,
  onNew,
}: {
  version: number;
  onOpen: (o: Occurrence) => void;
  onNew: (date: string) => void;
}) {
  const todayIso = toISO(new Date());
  const [cursor, setCursor] = useState(() => {
    const d = new Date();
    return new Date(d.getFullYear(), d.getMonth(), 1);
  });
  const [selected, setSelected] = useState(todayIso);

  const gridStart = new Date(cursor);
  gridStart.setDate(1 - weekdayIndex(cursor));
  const days = Array.from({ length: 42 }, (_, i) => {
    const d = new Date(gridStart);
    d.setDate(gridStart.getDate() + i);
    return d;
  });
  const start = toISO(days[0]);
  const end = toISO(days[41]);
  const { data, error, loading, reload } = useApi<Occurrence[]>(
    `/api/calendar/occurrences${qs({ start, end, v: version })}`,
  );

  const byDay = useMemo(() => {
    const map = new Map<string, Occurrence[]>();
    for (const o of data ?? []) {
      // Spread multi-day items over every day they cover (within the grid).
      let d = parseDate(o.date);
      const last = parseDate(o.end_date);
      while (d <= last) {
        const k = toISO(d);
        if (k >= start && k <= end) map.set(k, [...(map.get(k) ?? []), o]);
        d = new Date(d.getFullYear(), d.getMonth(), d.getDate() + 1);
      }
    }
    return map;
  }, [data, start, end]);

  const move = (delta: number) => setCursor((c) => new Date(c.getFullYear(), c.getMonth() + delta, 1));
  const selectedItems = byDay.get(selected) ?? [];

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <section className="card p-3 md:p-5">
        <div className="mb-3 flex items-center justify-between px-1">
          <h2 className="text-2xl font-medium first-letter:uppercase">
            {MONTHS[cursor.getMonth()]} <span className="text-ink-faint">{cursor.getFullYear()}</span>
          </h2>
          <div className="flex items-center gap-1">
            <button
              className="btn-ghost px-3 py-1.5 text-sm"
              onClick={() => {
                const d = new Date();
                setCursor(new Date(d.getFullYear(), d.getMonth(), 1));
                setSelected(todayIso);
              }}
            >
              Vandaag
            </button>
            <button className="btn-ghost p-2" onClick={() => move(-1)} aria-label="Vorige maand">
              <IconChevronLeft />
            </button>
            <button className="btn-ghost p-2" onClick={() => move(1)} aria-label="Volgende maand">
              <IconChevronRight />
            </button>
          </div>
        </div>
        {error && <ErrorNote message={error} onRetry={reload} />}
        <div className="grid grid-cols-7 text-center text-[11px] font-semibold uppercase tracking-wider text-ink-faint">
          {["ma", "di", "wo", "do", "vr", "za", "zo"].map((d) => (
            <div key={d} className="py-2">{d}</div>
          ))}
        </div>
        <div className={`grid grid-cols-7 gap-px overflow-hidden rounded-xl bg-ink-line ${loading ? "opacity-60" : ""}`}>
          {days.map((d) => {
            const iso = toISO(d);
            const items = byDay.get(iso) ?? [];
            const inMonth = d.getMonth() === cursor.getMonth();
            const isToday = iso === todayIso;
            const isSel = iso === selected;
            return (
              <button
                key={iso}
                onClick={() => setSelected(iso)}
                onDoubleClick={() => onNew(iso)}
                className={`flex min-h-[3.6rem] flex-col items-start gap-1 p-1.5 text-left transition md:min-h-[5.5rem] md:p-2 ${
                  isSel ? "bg-accent-soft/70" : inMonth ? "bg-white hover:bg-paper" : "bg-paper/80"
                }`}
                aria-label={`${longDate(iso)}, ${items.length} items`}
              >
                <span
                  className={`flex h-7 w-7 items-center justify-center rounded-full text-sm tabular ${
                    isToday ? "bg-ink font-semibold text-paper" : inMonth ? "text-ink" : "text-ink-faint/70"
                  }`}
                >
                  {d.getDate()}
                </span>
                <span className="flex flex-wrap gap-1 md:hidden">
                  {items.slice(0, 4).map((o) => (
                    <TypeMark key={o.key} type={o.event_type} className={`h-2 w-2 ${TYPE_COLOR[o.event_type]}`} />
                  ))}
                </span>
                <span className="hidden w-full space-y-0.5 md:block">
                  {items.slice(0, 2).map((o) => (
                    <span key={o.key} className="flex items-center gap-1.5 truncate text-[12px] leading-tight text-ink-soft">
                      <TypeMark type={o.event_type} className={`h-2 w-2 ${TYPE_COLOR[o.event_type]}`} />
                      <span className="truncate">{o.title}</span>
                    </span>
                  ))}
                  {items.length > 2 && <span className="block text-[11px] text-ink-faint">+{items.length - 2} meer</span>}
                </span>
              </button>
            );
          })}
        </div>
        <p className="mt-3 px-1 text-[12px] text-ink-faint">Tip: dubbelklik op een dag om er meteen iets aan toe te voegen.</p>
      </section>

      <section className="card p-5 md:p-6">
        <p className="eyebrow">{selected === todayIso ? "Vandaag" : "Geselecteerde dag"}</p>
        <h3 className="mb-3 mt-1 text-2xl font-medium first-letter:uppercase">{longDate(selected, true)}</h3>
        {selectedItems.length === 0 ? (
          <p className="py-4 text-ink-faint">Niets gepland.</p>
        ) : (
          <div className="divide-y divide-ink-line">
            {selectedItems.map((o) => (
              <OccurrenceRow key={o.key} o={o} showDate={false} onClick={() => onOpen(o)} />
            ))}
          </div>
        )}
        <button className="btn-secondary mt-4 w-full" onClick={() => onNew(selected)}>
          <IconPlus width={18} height={18} /> Toevoegen op {shortDate(selected)}
        </button>
      </section>
    </div>
  );
}

// ---------------------------------------------------------------------------

function AgendaView({ version, onOpen }: { version: number; onOpen: (o: Occurrence) => void }) {
  const start = toISO(new Date());
  const endD = new Date();
  endD.setDate(endD.getDate() + 90);
  const { data, error, loading, reload } = useApi<Occurrence[]>(
    `/api/calendar/occurrences${qs({ start, end: toISO(endD), v: version })}`,
  );
  const months = useMemo(() => {
    const out: { label: string; items: Occurrence[] }[] = [];
    for (const o of data ?? []) {
      const d = parseDate(o.date < start ? start : o.date);
      const label = `${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
      if (!out.length || out[out.length - 1].label !== label) out.push({ label, items: [] });
      out[out.length - 1].items.push(o);
    }
    return out;
  }, [data, start]);

  if (loading && !data) return <Loading />;
  if (error) return <ErrorNote message={error} onRetry={reload} />;
  if (!months.length) return <EmptyState title="Niets gepland">De komende drie maanden zijn nog leeg.</EmptyState>;

  return (
    <div className="space-y-8">
      {months.map((m) => (
        <section key={m.label}>
          <h2 className="mb-2 px-1 text-2xl font-medium first-letter:uppercase">{m.label}</h2>
          <div className="card divide-y divide-ink-line px-4 md:px-5">
            {m.items.map((o) => (
              <OccurrenceRow key={o.key} o={o} onClick={() => onOpen(o)} />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------

const FILTERS: (EventType | "")[] = ["", "event", "anniversary", "vacation", "holiday", "reminder", "birthday", "custom"];

function ManageView({
  version,
  onEdit,
  onNew,
}: {
  version: number;
  onEdit: (e: CalendarEvent) => void;
  onNew: () => void;
}) {
  const [query, setQuery] = useState("");
  const [type, setType] = useState<EventType | "">("");
  const q = useDebounced(query.trim());
  const { data, error, loading, reload } = useApi<CalendarEvent[]>(
    `/api/calendar/events${qs({ q, type, v: version })}`,
  );

  return (
    <>
      <div className="mb-4 flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <IconSearch className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-faint" width={18} height={18} />
          <input
            type="search"
            className="input pl-10"
            placeholder="Zoek gebeurtenissen"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Zoek gebeurtenissen"
          />
        </div>
        <select className="input sm:w-56" value={type} onChange={(e) => setType(e.target.value as EventType | "")} aria-label="Filter op soort">
          {FILTERS.map((t) => (
            <option key={t} value={t}>{t ? TYPE_LABELS[t] : "Alle soorten"}</option>
          ))}
        </select>
      </div>
      {loading && !data ? (
        <Loading />
      ) : error ? (
        <ErrorNote message={error} onRetry={reload} />
      ) : !data?.length ? (
        <EmptyState
          title={q || type ? "Niets gevonden" : "Nog geen gebeurtenissen"}
          action={!q && !type ? <button className="btn-primary" onClick={onNew}>Gebeurtenis toevoegen</button> : undefined}
        >
          {q || type
            ? "Probeer een andere zoekterm of soort."
            : "Voeg jubilea, vakanties, afspraken en herinneringen toe. Verjaardagen beheer je bij Personen."}
        </EmptyState>
      ) : (
        <ul className="card divide-y divide-ink-line overflow-hidden">
          {data.map((e) => (
            <li key={e.id}>
              <button onClick={() => onEdit(e)} className="flex w-full items-center gap-4 px-4 py-3.5 text-left transition hover:bg-ink/[.03] md:px-5">
                <TypeMark type={e.event_type} className={TYPE_COLOR[e.event_type]} />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[15px] font-medium">{e.title}</p>
                  <p className="truncate text-[13px] text-ink-faint">
                    {TYPE_LABELS[e.event_type]} · {describeRule(e.recurrence_rule)}
                    {e.source === "sample" && " · voorbeeld"}
                  </p>
                </div>
                <div className="shrink-0 text-right text-sm text-ink-soft tabular">
                  {e.end_date ? dateRange(e.start_date, e.end_date) : shortDate(e.start_date)}
                  <span className="block text-[12px] text-ink-faint">{e.start_date.slice(0, 4)}</span>
                </div>
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
