import { useEffect, useState, type FormEvent } from "react";
import { api } from "../lib/api";
import { TYPE_LABELS, toISO } from "../lib/format";
import { useApi } from "../lib/hooks";
import type { CalendarEvent, EventInput, EventType, Person } from "../lib/types";
import { useConfirm, useToast } from "./feedback";
import { IconTrash, TYPE_COLOR, TypeMark } from "./icons";
import { Field, Modal, Spinner, Toggle } from "./ui";

const TYPES: EventType[] = ["event", "anniversary", "vacation", "holiday", "reminder", "birthday", "custom"];

const REPEAT_OPTIONS = [
  { value: "", label: "Niet herhalen" },
  { value: "FREQ=YEARLY", label: "Elk jaar" },
  { value: "FREQ=MONTHLY", label: "Elke maand" },
  { value: "FREQ=WEEKLY", label: "Elke week" },
  { value: "FREQ=WEEKLY;INTERVAL=2", label: "Om de twee weken" },
  { value: "FREQ=DAILY", label: "Elke dag" },
];

function emptyEvent(date?: string): EventInput {
  return {
    title: "",
    description: null,
    event_type: "event",
    start_date: date ?? toISO(new Date()),
    end_date: null,
    all_day: true,
    start_time: null,
    recurrence_rule: null,
    related_person_id: null,
    show_anniversary_count: false,
    category: null,
  };
}

export default function EventForm({
  open,
  event,
  defaultDate,
  onClose,
  onSaved,
}: {
  open: boolean;
  event: CalendarEvent | null;
  defaultDate?: string;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [form, setForm] = useState<EventInput>(emptyEvent());
  const [multiDay, setMultiDay] = useState(false);
  const [customRule, setCustomRule] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const persons = useApi<Person[]>(open ? "/api/persons?sort=name" : null);
  const toast = useToast();
  const confirm = useConfirm();

  useEffect(() => {
    if (!open) return;
    const f = event ? { ...event } : emptyEvent(defaultDate);
    setForm(f);
    setMultiDay(Boolean(f.end_date));
    setCustomRule(Boolean(f.recurrence_rule) && !REPEAT_OPTIONS.some((o) => o.value === f.recurrence_rule));
    setError(null);
  }, [open, event, defaultDate]);

  const set = <K extends keyof EventInput>(k: K, v: EventInput[K]) => setForm((f) => ({ ...f, [k]: v }));

  const chooseType = (t: EventType) => {
    setForm((f) => {
      const next = { ...f, event_type: t };
      if (!event) {
        // Sensible defaults for a new item of this type.
        if (t === "anniversary" || t === "birthday") {
          next.recurrence_rule = "FREQ=YEARLY";
          next.show_anniversary_count = t === "anniversary";
        } else if (t === "holiday") {
          next.recurrence_rule = "FREQ=YEARLY";
        } else if (f.recurrence_rule === "FREQ=YEARLY") {
          next.recurrence_rule = null;
          next.show_anniversary_count = false;
        }
      }
      return next;
    });
    if (t === "vacation" && !event) setMultiDay(true);
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!form.title.trim()) return setError("Geef de gebeurtenis een titel");
    if (multiDay && !form.end_date) return setError("Kies een einddatum of zet ‘Meerdere dagen’ uit");
    if (!form.all_day && !form.start_time) return setError("Kies een tijdstip");
    const body: EventInput = {
      ...form,
      end_date: multiDay ? form.end_date : null,
      start_time: form.all_day ? null : form.start_time,
    };
    setBusy(true);
    try {
      if (event) await api.put(`/api/calendar/events/${event.id}`, body);
      else await api.post("/api/calendar/events", body);
      toast(event ? "Wijzigingen bewaard" : "Gebeurtenis toegevoegd");
      onSaved();
      onClose();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!event) return;
    const ok = await confirm({
      title: "Gebeurtenis verwijderen?",
      message: (
        <>
          <strong className="text-ink">{event.title}</strong>
          {event.recurrence_rule ? " en alle herhalingen verdwijnen" : " verdwijnt"} uit de kalender. Dit kan je niet
          ongedaan maken.
        </>
      ),
      confirmLabel: "Verwijderen",
      danger: true,
    });
    if (!ok) return;
    try {
      await api.del(`/api/calendar/events/${event.id}`);
      toast("Gebeurtenis verwijderd");
      onSaved();
      onClose();
    } catch (err) {
      toast((err as Error).message, "error");
    }
  };

  const yearly = form.recurrence_rule?.startsWith("FREQ=YEARLY");

  return (
    <Modal
      open={open}
      onClose={onClose}
      wide
      title={event ? "Gebeurtenis bewerken" : "Nieuwe gebeurtenis"}
      footer={
        <div className="flex items-center gap-3">
          {event && (
            <button type="button" className="btn-ghost px-3 text-accent" onClick={remove} aria-label="Verwijderen">
              <IconTrash />
            </button>
          )}
          <button type="button" className="btn-secondary ml-auto" onClick={onClose}>
            Annuleren
          </button>
          <button type="submit" form="event-form" className="btn-primary min-w-28" disabled={busy}>
            {busy && <Spinner />} Bewaren
          </button>
        </div>
      }
    >
      <form id="event-form" onSubmit={submit} className="space-y-5" noValidate>
        <Field label="Titel" htmlFor="e-title">
          <input
            id="e-title"
            className="input"
            value={form.title}
            onChange={(e) => set("title", e.target.value)}
            placeholder="Bijvoorbeeld Etentje bij Wouter & An"
            autoComplete="off"
          />
        </Field>

        <div className="space-y-2">
          <span className="block text-sm font-medium">Soort</span>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {TYPES.map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => chooseType(t)}
                aria-pressed={form.event_type === t}
                className={`flex items-center gap-2.5 rounded-xl border px-3 py-2.5 text-left text-sm transition ${
                  form.event_type === t
                    ? "border-ink bg-ink text-paper"
                    : "border-ink-line bg-white text-ink hover:border-ink/40"
                }`}
              >
                <TypeMark type={t} className={form.event_type === t ? "text-paper" : TYPE_COLOR[t]} />
                {TYPE_LABELS[t]}
              </button>
            ))}
          </div>
          {form.event_type === "birthday" && (
            <p className="text-[13px] text-ink-faint">
              Tip: verjaardagen voeg je het makkelijkst toe bij <strong>Personen</strong>, dan berekenen we ook de
              leeftijd.
            </p>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={multiDay ? "Van" : "Datum"} htmlFor="e-start">
            <input
              id="e-start"
              type="date"
              className="input"
              value={form.start_date}
              onChange={(e) => {
                const v = e.target.value;
                setForm((f) => ({ ...f, start_date: v, end_date: f.end_date && f.end_date < v ? v : f.end_date }));
              }}
            />
          </Field>
          {multiDay ? (
            <Field label="Tot en met" htmlFor="e-end">
              <input
                id="e-end"
                type="date"
                className="input"
                min={form.start_date}
                value={form.end_date ?? ""}
                onChange={(e) => set("end_date", e.target.value || null)}
              />
            </Field>
          ) : !form.all_day ? (
            <Field label="Tijdstip" htmlFor="e-time">
              <input
                id="e-time"
                type="time"
                className="input"
                value={form.start_time?.slice(0, 5) ?? ""}
                onChange={(e) => set("start_time", e.target.value || null)}
              />
            </Field>
          ) : null}
        </div>

        <div className="space-y-4 rounded-2xl bg-paper-deep/60 p-4">
          <Toggle
            checked={multiDay}
            onChange={(v) => {
              setMultiDay(v);
              if (v) setForm((f) => ({ ...f, all_day: true, end_date: f.end_date ?? f.start_date }));
            }}
            label="Meerdere dagen"
            description="Voor vakanties, uitstappen en weekends weg."
          />
          {!multiDay && (
            <Toggle
              checked={!form.all_day}
              onChange={(v) => set("all_day", !v)}
              label="Op een bepaald uur"
              description="Het tijdstip verschijnt naast de titel op het scherm."
            />
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Herhaling" htmlFor="e-repeat">
            {customRule ? (
              <input
                id="e-repeat"
                className="input font-mono text-sm"
                value={form.recurrence_rule ?? ""}
                onChange={(e) => set("recurrence_rule", e.target.value.toUpperCase() || null)}
                placeholder="FREQ=MONTHLY;BYDAY=1TU"
              />
            ) : (
              <select
                id="e-repeat"
                className="input"
                value={form.recurrence_rule ?? ""}
                onChange={(e) => {
                  if (e.target.value === "__custom") return setCustomRule(true);
                  set("recurrence_rule", e.target.value || null);
                }}
              >
                {REPEAT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
                <option value="__custom">Aangepast…</option>
              </select>
            )}
          </Field>
          <Field label="Gekoppelde persoon" htmlFor="e-person" hint="Optioneel">
            <select
              id="e-person"
              className="input"
              value={form.related_person_id ?? ""}
              onChange={(e) => set("related_person_id", e.target.value ? Number(e.target.value) : null)}
            >
              <option value="">Niemand</option>
              {persons.data?.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </Field>
        </div>
        {customRule && (
          <p className="-mt-2 text-[13px] text-ink-faint">
            Geavanceerd: een iCalendar-regel (RRULE).{" "}
            <button type="button" className="underline" onClick={() => { setCustomRule(false); set("recurrence_rule", null); }}>
              Terug naar eenvoudige keuze
            </button>
          </p>
        )}

        {yearly && (
          <Toggle
            checked={form.show_anniversary_count}
            onChange={(v) => set("show_anniversary_count", v)}
            label="Aantal jaren tonen"
            description={`Bijvoorbeeld ‘${Math.max(1, new Date().getFullYear() - Number(form.start_date.slice(0, 4)))} jaar’, gerekend vanaf ${form.start_date.slice(0, 4)}.`}
          />
        )}

        <Field label="Omschrijving" htmlFor="e-desc" hint="Optioneel, niet zichtbaar op het scherm.">
          <textarea
            id="e-desc"
            rows={2}
            className="input resize-none"
            value={form.description ?? ""}
            onChange={(e) => set("description", e.target.value || null)}
          />
        </Field>

        {error && (
          <p className="rounded-xl bg-accent-soft px-4 py-3 text-sm text-accent-deep" role="alert">
            {error}
          </p>
        )}
      </form>
    </Modal>
  );
}
