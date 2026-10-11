import { useState } from "react";
import { Link } from "react-router-dom";
import EventForm from "../components/EventForm";
import { IconPlus, TypeMark } from "../components/icons";
import OccurrenceRow, { yearsLabel } from "../components/OccurrenceRow";
import PersonForm from "../components/PersonForm";
import { EmptyState, ErrorNote, Loading } from "../components/ui";
import { MONTHS, WEEKDAYS, initials, parseDate, relativeDays, shortDate, weekdayIndex } from "../lib/format";
import { useApi } from "../lib/hooks";
import type { Overview } from "../lib/types";

export default function OverviewPage() {
  const { data, error, loading, reload } = useApi<Overview>("/api/calendar/overview");
  const [personOpen, setPersonOpen] = useState(false);
  const [eventOpen, setEventOpen] = useState(false);
  const [previewKey, setPreviewKey] = useState(0);

  const refresh = () => {
    void reload();
    setPreviewKey((k) => k + 1);
  };

  if (loading && !data) return <Loading />;
  if (error && !data) return <ErrorNote message={error} onRetry={reload} />;
  if (!data) return null;

  const today = parseDate(data.today);
  const empty = data.counts.persons === 0 && data.counts.events === 0;

  return (
    <>
      {/* Hero: today */}
      <section className="mb-8 grid gap-6 md:mb-12 md:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)] md:gap-10">
        <div className="flex items-end gap-5">
          <div className="font-serif text-[7.5rem] font-normal leading-[.78] tracking-tighter md:text-[10rem]">
            {today.getDate()}
          </div>
          <div className="pb-1">
            <p className="font-serif text-2xl italic md:text-3xl">{WEEKDAYS[weekdayIndex(today)]}</p>
            <p className="eyebrow mt-2 text-ink-soft">
              {MONTHS[today.getMonth()]} {today.getFullYear()}
            </p>
          </div>
        </div>

        <div className="card p-5 md:p-6">
          <div className="mb-3 flex items-center justify-between">
            <p className="eyebrow">Vandaag</p>
            <span className="text-[13px] text-ink-faint">{data.counts.next_30_days} items de komende 30 dagen</span>
          </div>
          {data.today_events.length === 0 ? (
            <p className="py-3 font-serif text-xl italic text-ink-soft">Niets gepland vandaag.</p>
          ) : (
            <ul className="divide-y divide-ink-line">
              {data.today_events.map((o) => (
                <li key={o.key} className="flex items-center gap-3 py-2.5">
                  <TypeMark type={o.event_type} className="text-accent" />
                  <span className="flex-1 truncate font-serif text-xl font-medium">{o.title}</span>
                  {yearsLabel(o) && <span className="text-sm font-medium text-ink-soft">{yearsLabel(o)}</span>}
                </li>
              ))}
            </ul>
          )}
          <div className="mt-4 flex flex-wrap gap-2">
            <button className="btn-primary" onClick={() => setPersonOpen(true)}>
              <IconPlus width={18} height={18} /> Verjaardag
            </button>
            <button className="btn-secondary" onClick={() => setEventOpen(true)}>
              <IconPlus width={18} height={18} /> Gebeurtenis
            </button>
          </div>
        </div>
      </section>

      {empty ? (
        <EmptyState
          title="Je kalender is nog leeg"
          action={
            <button className="btn-primary" onClick={() => setPersonOpen(true)}>
              <IconPlus width={18} height={18} /> Eerste verjaardag toevoegen
            </button>
          }
        >
          Voeg verjaardagen toe van familie en vrienden. Ze verschijnen meteen op het scherm aan de deur.
        </EmptyState>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {/* Upcoming birthdays */}
          <section className="card p-5 md:p-6 lg:col-span-2">
            <div className="mb-2 flex items-baseline justify-between">
              <h2 className="text-2xl font-medium">Komende verjaardagen</h2>
              <Link to="/personen" className="text-sm font-medium text-ink-soft hover:text-ink">
                Alle personen →
              </Link>
            </div>
            {data.birthdays.length === 0 ? (
              <p className="py-6 text-ink-faint">Geen verjaardagen in de komende vier maanden.</p>
            ) : (
              <ul className="divide-y divide-ink-line">
                {data.birthdays.map((o) => {
                  const d = parseDate(o.date);
                  return (
                    <li key={o.key} className="flex items-center gap-4 py-3">
                      <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-accent-soft font-serif text-[15px] font-semibold text-accent-deep">
                        {initials(o.title)}
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-[16px] font-medium">{o.title}</p>
                        <p className="text-[13px] text-ink-faint">
                          {WEEKDAYS[weekdayIndex(d)]} {shortDate(o.date)}
                          {o.category && ` · ${o.category}`}
                        </p>
                      </div>
                      <div className="text-right">
                        {o.years && <p className="font-serif text-lg font-medium">{yearsLabel(o)}</p>}
                        <p className="text-[12px] text-ink-faint">{relativeDays(o.days_until)}</p>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          {/* Display preview */}
          <section className="card flex flex-col p-5 md:p-6">
            <div className="mb-4 flex items-baseline justify-between">
              <h2 className="text-2xl font-medium">Op het scherm</h2>
              <Link to="/display" className="text-sm font-medium text-ink-soft hover:text-ink">
                Simulator →
              </Link>
            </div>
            <Link to="/display" className="block overflow-hidden rounded-lg border-[6px] border-ink bg-white shadow-lift">
              <img
                key={previewKey}
                src={`/api/preview?look=paper&orientation=landscape&_=${previewKey}`}
                alt="Voorbeeld van het e-inkscherm"
                className="aspect-[5/3] w-full object-contain"
              />
            </Link>
            <p className="mt-3 text-[13px] text-ink-faint">Zo ziet het scherm er vandaag uit.</p>
          </section>

          <section className="card p-5 md:p-6">
            <h2 className="mb-2 text-2xl font-medium">Feestdagen</h2>
            {data.holidays.length === 0 ? (
              <p className="py-4 text-ink-faint">Geen feestdagen in zicht. Kies een regio bij Instellingen.</p>
            ) : (
              <div className="divide-y divide-ink-line">
                {data.holidays.map((o) => (
                  <OccurrenceRow key={o.key} o={o} compact />
                ))}
              </div>
            )}
          </section>

          <section className="card p-5 md:p-6 lg:col-span-2">
            <div className="mb-2 flex items-baseline justify-between">
              <h2 className="text-2xl font-medium">Belangrijke data</h2>
              <Link to="/kalender" className="text-sm font-medium text-ink-soft hover:text-ink">
                Kalender →
              </Link>
            </div>
            {data.important.length === 0 ? (
              <p className="py-4 text-ink-faint">Geen afspraken, jubilea of vakanties in de komende twee maanden.</p>
            ) : (
              <div className="divide-y divide-ink-line">
                {data.important.map((o) => (
                  <OccurrenceRow key={o.key} o={o} compact />
                ))}
              </div>
            )}
          </section>
        </div>
      )}

      <PersonForm open={personOpen} person={null} onClose={() => setPersonOpen(false)} onSaved={refresh} />
      <EventForm open={eventOpen} event={null} onClose={() => setEventOpen(false)} onSaved={refresh} />
    </>
  );
}
