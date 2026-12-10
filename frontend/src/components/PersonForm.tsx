import { useEffect, useState, type FormEvent } from "react";
import { api, qs } from "../lib/api";
import { MONTHS, birthdayLabel } from "../lib/format";
import { useSettings } from "../lib/settings";
import type { Person, PersonInput, PersonMatch } from "../lib/types";
import { useConfirm, useToast } from "./feedback";
import { IconTrash } from "./icons";
import { Field, Modal, Spinner, Toggle } from "./ui";

const EMPTY: PersonInput = {
  name: "",
  birthday_month: 0,
  birthday_day: 0,
  birth_year: null,
  category: null,
  show_age: true,
  notes: null,
};

function daysIn(month: number) {
  return month ? new Date(2000, month, 0).getDate() : 31; // 2000: leap year, allows 29 Feb
}

export default function PersonForm({
  open,
  person,
  onClose,
  onSaved,
}: {
  open: boolean;
  person: Person | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [form, setForm] = useState<PersonInput>(EMPTY);
  const [yearText, setYearText] = useState("");
  const [showMore, setShowMore] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { settings } = useSettings();
  const toast = useToast();
  const confirm = useConfirm();

  useEffect(() => {
    if (!open) return;
    if (person) {
      setForm({
        name: person.name,
        birthday_month: person.birthday_month,
        birthday_day: person.birthday_day,
        birth_year: person.birth_year,
        category: person.category,
        show_age: person.show_age,
        notes: person.notes,
      });
      setYearText(person.birth_year ? String(person.birth_year) : "");
      setShowMore(Boolean(person.notes));
    } else {
      setForm(EMPTY);
      setYearText("");
      setShowMore(false);
    }
    setError(null);
  }, [open, person]);

  const set = <K extends keyof PersonInput>(k: K, v: PersonInput[K]) => setForm((f) => ({ ...f, [k]: v }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!form.name.trim()) return setError("Vul een naam in");
    if (!form.birthday_day || !form.birthday_month) return setError("Kies een dag en een maand");
    let birth_year: number | null = null;
    if (yearText.trim()) {
      birth_year = Number(yearText);
      if (!Number.isInteger(birth_year) || birth_year < 1900 || birth_year > new Date().getFullYear()) {
        return setError("Vul een geldig geboortejaar in, bijvoorbeeld 1988");
      }
    }
    setBusy(true);
    try {
      // Warn when this looks like someone who is already in the list. Editing
      // only asks when the name or birthday changed.
      const changed =
        !person ||
        person.name !== form.name ||
        person.birthday_month !== form.birthday_month ||
        person.birthday_day !== form.birthday_day;
      if (changed) {
        const matches = await api.get<PersonMatch[]>(
          `/api/persons/similar${qs({
            name: form.name.trim(),
            birthday_month: form.birthday_month,
            birthday_day: form.birthday_day,
            exclude_id: person?.id,
          })}`,
        );
        if (matches.length) {
          setBusy(false);
          const ok = await confirm({
            title: "Bestaat deze persoon al?",
            message: (
              <>
                Dit lijkt op:
                <ul className="mt-2 space-y-1">
                  {matches.map((m) => (
                    <li key={m.persons[0].id}>
                      <strong className="text-ink">{m.persons[0].name}</strong>
                      {" · "}
                      {birthdayLabel(m.persons[0].birthday_month, m.persons[0].birthday_day, m.persons[0].birth_year)}
                      <span className="text-ink-faint"> ({m.reason.toLowerCase()})</span>
                    </li>
                  ))}
                </ul>
              </>
            ),
            confirmLabel: "Toch bewaren",
          });
          if (!ok) return;
          setBusy(true);
        }
      }
      const body = { ...form, birth_year };
      if (person) await api.put(`/api/persons/${person.id}`, body);
      else await api.post("/api/persons", body);
      toast(person ? "Wijzigingen bewaard" : `${form.name.trim()} is toegevoegd`);
      onSaved();
      onClose();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!person) return;
    const ok = await confirm({
      title: "Persoon verwijderen?",
      message: (
        <>
          <strong className="text-ink">{person.name}</strong> en de verjaardag verdwijnen uit de kalender en van het
          scherm. Dit kan je niet ongedaan maken.
        </>
      ),
      confirmLabel: "Verwijderen",
      danger: true,
    });
    if (!ok) return;
    try {
      await api.del(`/api/persons/${person.id}`);
      toast(`${person.name} is verwijderd`);
      onSaved();
      onClose();
    } catch (err) {
      toast((err as Error).message, "error");
    }
  };

  const categories = settings?.categories ?? [];

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={person ? "Persoon bewerken" : "Verjaardag toevoegen"}
      footer={
        <div className="flex items-center gap-3">
          {person && (
            <button type="button" className="btn-ghost px-3 text-accent" onClick={remove} aria-label="Verwijderen">
              <IconTrash />
            </button>
          )}
          <button type="button" className="btn-secondary ml-auto" onClick={onClose}>
            Annuleren
          </button>
          <button type="submit" form="person-form" className="btn-primary min-w-28" disabled={busy}>
            {busy && <Spinner />} Bewaren
          </button>
        </div>
      }
    >
      <form id="person-form" onSubmit={submit} className="space-y-5" noValidate>
        <Field label="Naam" htmlFor="p-name">
          <input
            id="p-name"
            className="input"
            value={form.name}
            onChange={(e) => set("name", e.target.value)}
            placeholder="Bijvoorbeeld Emma Janssens"
            autoComplete="off"
            autoFocus
          />
        </Field>

        <Field label="Verjaardag" hint="Het geboortejaar is optioneel; zonder jaar tonen we geen leeftijd.">
          <div className="grid grid-cols-[5.5rem_1fr_6.5rem] gap-2">
            <select
              aria-label="Dag"
              className="input"
              value={form.birthday_day || ""}
              onChange={(e) => set("birthday_day", Number(e.target.value))}
            >
              <option value="">Dag</option>
              {Array.from({ length: daysIn(form.birthday_month) }, (_, i) => (
                <option key={i + 1} value={i + 1}>{i + 1}</option>
              ))}
            </select>
            <select
              aria-label="Maand"
              className="input"
              value={form.birthday_month || ""}
              onChange={(e) => {
                const m = Number(e.target.value);
                setForm((f) => ({ ...f, birthday_month: m, birthday_day: Math.min(f.birthday_day, daysIn(m)) }));
              }}
            >
              <option value="">Maand</option>
              {MONTHS.map((m, i) => (
                <option key={m} value={i + 1}>{m}</option>
              ))}
            </select>
            <input
              aria-label="Geboortejaar (optioneel)"
              className="input tabular"
              inputMode="numeric"
              maxLength={4}
              placeholder="Jaar"
              value={yearText}
              onChange={(e) => setYearText(e.target.value.replace(/\D/g, ""))}
            />
          </div>
        </Field>

        {form.birthday_month === 2 && form.birthday_day === 29 && (
          <p className="rounded-xl bg-sky-soft px-4 py-3 text-[13px] text-sky">
            Schrikkeldag! In andere jaren vieren we deze verjaardag op{" "}
            {settings?.leap_day_rule === "mar1" ? "1 maart" : "28 februari"} (aan te passen bij Instellingen).
          </p>
        )}

        {categories.length > 0 && (
          <div className="space-y-2">
            <span className="block text-sm font-medium">Groep</span>
            <div className="flex flex-wrap gap-2">
              {categories.map((c) => (
                <button
                  type="button"
                  key={c}
                  onClick={() => set("category", form.category === c ? null : c)}
                  className={`rounded-full border px-3.5 py-1.5 text-sm transition ${
                    form.category === c ? "border-ink bg-ink text-paper" : "border-ink-line bg-white text-ink-soft hover:border-ink/40"
                  }`}
                  aria-pressed={form.category === c}
                >
                  {c}
                </button>
              ))}
            </div>
          </div>
        )}

        <Toggle
          checked={form.show_age && Boolean(yearText)}
          disabled={!yearText}
          onChange={(v) => set("show_age", v)}
          label="Leeftijd tonen"
          description={yearText ? "Bijvoorbeeld ‘wordt 34’ op het scherm." : "Vul een geboortejaar in om de leeftijd te tonen."}
        />

        {showMore ? (
          <Field label="Notities" htmlFor="p-notes" hint="Alleen zichtbaar in deze app, niet op het scherm.">
            <textarea
              id="p-notes"
              rows={3}
              className="input resize-none"
              value={form.notes ?? ""}
              onChange={(e) => set("notes", e.target.value || null)}
              placeholder="Cadeau-ideeën, adres…"
            />
          </Field>
        ) : (
          <button type="button" className="text-sm font-medium text-ink-soft underline-offset-4 hover:underline" onClick={() => setShowMore(true)}>
            + Notitie toevoegen
          </button>
        )}

        {error && (
          <p className="rounded-xl bg-accent-soft px-4 py-3 text-sm text-accent-deep" role="alert">
            {error}
          </p>
        )}
      </form>
    </Modal>
  );
}
