import { useMemo, useState } from "react";
import { IconPlus, IconSearch } from "../components/icons";
import PersonForm from "../components/PersonForm";
import { EmptyState, ErrorNote, Loading, PageHeader, Segmented } from "../components/ui";
import { MONTHS, birthdayLabel, initials, parseDate, relativeDays } from "../lib/format";
import { useApi, useDebounced } from "../lib/hooks";
import type { Person, PersonMatch } from "../lib/types";
import { qs } from "../lib/api";

type Sort = "upcoming" | "name";

export default function PersonsPage() {
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<Sort>("upcoming");
  const q = useDebounced(query.trim());
  const { data, error, loading, reload } = useApi<Person[]>(`/api/persons${qs({ q, sort })}`);
  const dupes = useApi<PersonMatch[]>("/api/persons/duplicates");
  const [editing, setEditing] = useState<Person | null>(null);
  const [open, setOpen] = useState(false);

  const groups = useMemo(() => {
    if (!data) return [];
    if (sort === "name") return [{ label: null as string | null, people: data }];
    const out: { label: string | null; people: Person[] }[] = [];
    for (const p of data) {
      const d = parseDate(p.next_birthday);
      const label = `${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
      if (!out.length || out[out.length - 1].label !== label) out.push({ label, people: [] });
      out[out.length - 1].people.push(p);
    }
    return out;
  }, [data, sort]);

  const openNew = () => {
    setEditing(null);
    setOpen(true);
  };

  return (
    <>
      <PageHeader
        eyebrow="Verjaardagen"
        title="Personen"
        action={
          <button className="btn-primary hidden md:inline-flex" onClick={openNew}>
            <IconPlus width={18} height={18} /> Persoon toevoegen
          </button>
        }
      >
        {data && !q && `${data.length} ${data.length === 1 ? "persoon" : "personen"}`}
      </PageHeader>

      <div className="mb-6 flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <IconSearch className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-ink-faint" width={18} height={18} />
          <input
            type="search"
            className="input pl-10"
            placeholder="Zoek op naam"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Zoek personen"
          />
        </div>
        <div className="sm:w-64">
          <Segmented
            ariaLabel="Sorteren"
            value={sort}
            onChange={setSort}
            options={[
              { value: "upcoming", label: "Eerstvolgend" },
              { value: "name", label: "A–Z" },
            ]}
          />
        </div>
      </div>

      {!q && !!dupes.data?.length && (
        <section className="mb-8 rounded-2xl border border-accent/30 bg-accent/[.04] p-4 md:p-5">
          <h2 className="eyebrow mb-1 text-accent">Mogelijke dubbels</h2>
          <p className="mb-3 text-[14px] text-ink-soft">
            Deze personen lijken op elkaar. Open er een om ze aan te passen of te verwijderen.
          </p>
          <ul className="space-y-3">
            {dupes.data.map((g) => (
              <li key={g.persons.map((p) => p.id).join("-")}>
                <p className="mb-1.5 text-[12px] text-ink-faint">{g.reason}</p>
                <div className="flex flex-wrap gap-2">
                  {g.persons.map((p) => (
                    <button
                      key={p.id}
                      className="btn-secondary text-sm"
                      onClick={() => {
                        setEditing(p);
                        setOpen(true);
                      }}
                    >
                      {p.name}
                      <span className="text-ink-faint">· {birthdayLabel(p.birthday_month, p.birthday_day, p.birth_year)}</span>
                    </button>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {loading && !data ? (
        <Loading />
      ) : error ? (
        <ErrorNote message={error} onRetry={reload} />
      ) : data && data.length === 0 ? (
        q ? (
          <EmptyState title="Niemand gevonden">Geen personen die overeenkomen met ‘{q}’.</EmptyState>
        ) : (
          <EmptyState
            title="Nog geen personen"
            action={
              <button className="btn-primary" onClick={openNew}>
                <IconPlus width={18} height={18} /> Eerste persoon toevoegen
              </button>
            }
          >
            Voeg familie en vrienden toe; hun verjaardagen verschijnen automatisch op het scherm.
          </EmptyState>
        )
      ) : (
        <div className="space-y-8">
          {groups.map((g, gi) => (
            <section key={g.label ?? gi}>
              {g.label && <h2 className="eyebrow mb-2 px-1 first-letter:uppercase">{g.label}</h2>}
              <ul className="card divide-y divide-ink-line overflow-hidden">
                {g.people.map((p) => (
                  <li key={p.id}>
                    <button
                      onClick={() => {
                        setEditing(p);
                        setOpen(true);
                      }}
                      className="flex w-full items-center gap-4 px-4 py-3.5 text-left transition hover:bg-ink/[.03] md:px-5"
                    >
                      <span
                        className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full font-serif text-[15px] font-semibold ${
                          p.days_until === 0 ? "bg-accent text-white" : "bg-paper-deep text-ink-soft"
                        }`}
                      >
                        {initials(p.name)}
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-[16px] font-medium">{p.name}</p>
                        <p className="truncate text-[13px] text-ink-faint">
                          {birthdayLabel(p.birthday_month, p.birthday_day, p.birth_year)}
                          {p.category && ` · ${p.category}`}
                        </p>
                      </div>
                      <div className="shrink-0 text-right">
                        {p.turns !== null && p.show_age && (
                          <p className="font-serif text-lg font-medium">
                            {p.days_until === 0 ? `${p.turns} jaar` : `wordt ${p.turns}`}
                          </p>
                        )}
                        <p className={`text-[12px] ${p.days_until <= 7 ? "font-medium text-accent" : "text-ink-faint"}`}>
                          {relativeDays(p.days_until)}
                        </p>
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      )}

      {/* Floating add button on phones */}
      <button
        onClick={openNew}
        className="fixed bottom-24 right-5 z-20 flex h-14 w-14 items-center justify-center rounded-full bg-ink text-paper shadow-lift md:hidden"
        aria-label="Persoon toevoegen"
      >
        <IconPlus width={26} height={26} />
      </button>

      <PersonForm
        open={open}
        person={editing}
        onClose={() => setOpen(false)}
        onSaved={() => {
          reload();
          dupes.reload();
        }}
      />
    </>
  );
}
