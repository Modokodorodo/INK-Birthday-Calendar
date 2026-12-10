import { useEffect, useRef, useState, type ReactNode } from "react";
import { useConfirm, useToast } from "../components/feedback";
import { IconClose, IconDownload, IconUpload } from "../components/icons";
import { Field, Loading, PageHeader, Segmented, Spinner, Toggle } from "../components/ui";
import { api } from "../lib/api";
import { useApi } from "../lib/hooks";
import { useSettings } from "../lib/settings";
import type { Settings, Snapshot } from "../lib/types";

function Section({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <section className="grid gap-4 border-t border-ink-line py-8 md:grid-cols-[16rem_minmax(0,1fr)] md:gap-10">
      <div>
        <h2 className="text-xl font-medium">{title}</h2>
        {description && <p className="mt-1 text-[14px] text-ink-faint">{description}</p>}
      </div>
      <div className="card space-y-5 p-5 md:p-6">{children}</div>
    </section>
  );
}

const INTERVALS = [
  { value: 1440, label: "1× per dag (zuinigst)" },
  { value: 720, label: "2× per dag" },
  { value: 360, label: "4× per dag" },
  { value: 180, label: "Elke 3 uur" },
  { value: 60, label: "Elk uur" },
];

export default function SettingsPage() {
  const { settings, options, save } = useSettings();
  const [form, setForm] = useState<Settings | null>(null);
  const [saving, setSaving] = useState(false);
  const [advanced, setAdvanced] = useState(false);
  const [newCat, setNewCat] = useState("");
  const toast = useToast();

  useEffect(() => {
    if (settings) setForm(settings);
  }, [settings]);

  if (!form || !options || !settings) return <Loading />;

  const set = <K extends keyof Settings>(k: K, v: Settings[K]) => setForm((f) => (f ? { ...f, [k]: v } : f));
  const dirty = JSON.stringify(form) !== JSON.stringify(settings);

  const submit = async () => {
    setSaving(true);
    try {
      await save(form);
      toast("Instellingen bewaard");
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setSaving(false);
    }
  };

  const addCategory = () => {
    const c = newCat.trim();
    if (!c) return;
    if (form.categories.some((x) => x.toLowerCase() === c.toLowerCase())) {
      toast("Die groep bestaat al", "error");
      return;
    }
    set("categories", [...form.categories, c]);
    setNewCat("");
  };

  return (
    <>
      <PageHeader eyebrow="Voorkeuren" title="Instellingen" />

      <Section title="Algemeen" description="Basisinstellingen voor jullie huishouden.">
        <Field label="Titel op het scherm" htmlFor="s-title">
          <input id="s-title" className="input" maxLength={40} value={form.display_title} onChange={(e) => set("display_title", e.target.value)} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Tijdzone" htmlFor="s-tz" hint="Bepaalt wanneer ‘vandaag’ begint.">
            <select id="s-tz" className="input" value={form.timezone} onChange={(e) => set("timezone", e.target.value)}>
              {options.timezones.map((tz) => (
                <option key={tz} value={tz}>{tz.replace(/_/g, " ")}</option>
              ))}
            </select>
          </Field>
          <Field label="Taal van het scherm" htmlFor="s-lang">
            <select id="s-lang" className="input" value={form.language} onChange={(e) => set("language", e.target.value as Settings["language"])}>
              {options.languages.map((l) => (
                <option key={l.key} value={l.key}>{l.label}</option>
              ))}
            </select>
          </Field>
        </div>
        <Field label="Feestdagen" htmlFor="s-hol">
          <select id="s-hol" className="input" value={form.holiday_region} onChange={(e) => set("holiday_region", e.target.value as Settings["holiday_region"])}>
            {options.holiday_regions.map((r) => (
              <option key={r.key} value={r.key}>{r.label}</option>
            ))}
          </select>
        </Field>
      </Section>

      <Section title="Kalendervenster" description="Welke periode het scherm toont rond vandaag.">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Dagen terug" htmlFor="s-past" hint="Standaard 5">
            <input id="s-past" type="number" min={0} max={14} className="input tabular" value={form.past_days} onChange={(e) => set("past_days", Number(e.target.value))} />
          </Field>
          <Field label="Dagen vooruit" htmlFor="s-fut" hint="Standaard 31">
            <input id="s-fut" type="number" min={1} max={120} className="input tabular" value={form.future_days} onChange={(e) => set("future_days", Number(e.target.value))} />
          </Field>
        </div>
        <Toggle
          checked={form.adaptive_window}
          onChange={(v) => set("adaptive_window", v)}
          label="Slim aanpassen"
          description="Bij weinig items tonen we verder vooruit; bij veel items wordt de lijst compacter. Vandaag gaat altijd voor."
        />
        {form.adaptive_window && (
          <Field label="Maximaal vooruit kijken" htmlFor="s-max" hint="Tot hoever het scherm mag aanvullen als er ruimte is.">
            <input id="s-max" type="number" min={form.future_days} max={366} className="input tabular" value={form.max_future_days} onChange={(e) => set("max_future_days", Number(e.target.value))} />
          </Field>
        )}
        <Toggle checked={form.show_ages} onChange={(v) => set("show_ages", v)} label="Leeftijden tonen" description="Per persoon nog aan of uit te zetten." />
        <div className="space-y-1.5">
          <span className="block text-sm font-medium">Verjaardag op 29 februari, in andere jaren vieren op</span>
          <Segmented
            value={form.leap_day_rule}
            onChange={(v) => set("leap_day_rule", v)}
            options={[
              { value: "feb28", label: "28 februari" },
              { value: "mar1", label: "1 maart" },
            ]}
          />
        </div>
      </Section>

      <Section title="Groepen" description="Om personen te ordenen, zoals familie of collega’s.">
        <div className="flex flex-wrap gap-2">
          {form.categories.length === 0 && <p className="text-ink-faint">Nog geen groepen.</p>}
          {form.categories.map((c) => (
            <span key={c} className="flex items-center gap-1 rounded-full border border-ink-line bg-white py-1 pl-3.5 pr-1.5 text-sm">
              {c}
              <button
                className="rounded-full p-1 text-ink-faint hover:bg-ink/5 hover:text-ink"
                onClick={() => set("categories", form.categories.filter((x) => x !== c))}
                aria-label={`${c} verwijderen`}
              >
                <IconClose width={14} height={14} />
              </button>
            </span>
          ))}
        </div>
        <div className="flex gap-2">
          <input
            className="input"
            placeholder="Nieuwe groep"
            value={newCat}
            maxLength={60}
            onChange={(e) => setNewCat(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), addCategory())}
            aria-label="Nieuwe groep"
          />
          <button className="btn-secondary" onClick={addCategory} disabled={!newCat.trim()}>
            Toevoegen
          </button>
        </div>
      </Section>

      <Section title="Verversen" description="Hoe vaak het scherm een nieuwe afbeelding ophaalt. Minder vaak = langer op één batterijlading.">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Dagelijks om" htmlFor="s-time">
            <input id="s-time" type="time" className="input" value={form.daily_refresh_time} onChange={(e) => set("daily_refresh_time", e.target.value)} />
          </Field>
          <Field label="Frequentie" htmlFor="s-int">
            <select id="s-int" className="input" value={form.refresh_interval_minutes} onChange={(e) => set("refresh_interval_minutes", Number(e.target.value))}>
              {INTERVALS.map((i) => (
                <option key={i.value} value={i.value}>{i.label}</option>
              ))}
              {!INTERVALS.some((i) => i.value === form.refresh_interval_minutes) && (
                <option value={form.refresh_interval_minutes}>Elke {form.refresh_interval_minutes} minuten</option>
              )}
            </select>
          </Field>
        </div>
      </Section>

      <div className="border-t border-ink-line py-6">
        <button className="btn-ghost -ml-3 text-[15px]" onClick={() => setAdvanced((a) => !a)} aria-expanded={advanced}>
          {advanced ? "− Geavanceerde instellingen verbergen" : "+ Geavanceerde instellingen"}
        </button>
      </div>

      {advanced && (
        <>
          <Section title="Schermhardware" description="Standaardprofiel voor voorbeelden. Gekoppelde apparaten hebben hun eigen profiel.">
            <Field label="Schermprofiel" htmlFor="s-prof">
              <select id="s-prof" className="input" value={form.display_profile} onChange={(e) => set("display_profile", e.target.value)}>
                {options.profiles.map((p) => (
                  <option key={p.key} value={p.key}>{p.label}</option>
                ))}
              </select>
            </Field>
            <Field label="Kleinste tekstgrootte (px)" htmlFor="s-minf" hint="De indeling wordt nooit kleiner dan dit; wat niet past wordt vermeld als ‘+N meer’.">
              <input id="s-minf" type="number" min={10} max={24} className="input tabular" value={form.min_font_px} onChange={(e) => set("min_font_px", Number(e.target.value))} />
            </Field>
          </Section>
          <BackupSection />
          <PasswordSection />
        </>
      )}

      {/* Sticky save bar */}
      <div
        className={`fixed inset-x-0 bottom-[4.6rem] z-20 px-4 transition md:bottom-6 ${
          dirty ? "translate-y-0 opacity-100" : "pointer-events-none translate-y-4 opacity-0"
        }`}
      >
        <div className="mx-auto flex max-w-xl items-center justify-between gap-4 rounded-2xl bg-ink px-5 py-3 text-paper shadow-lift">
          <span className="text-[15px]">Niet-bewaarde wijzigingen</span>
          <div className="flex gap-2">
            <button className="btn px-3 py-1.5 text-sm text-paper/80 hover:text-paper" onClick={() => setForm(settings)}>
              Herstellen
            </button>
            <button className="btn bg-paper px-4 py-1.5 text-sm text-ink hover:bg-white" onClick={submit} disabled={saving}>
              {saving && <Spinner />} Bewaren
            </button>
          </div>
        </div>
      </div>
    </>
  );
}

function BackupSection() {
  const snaps = useApi<Snapshot[]>("/api/backup/snapshots");
  const { reload: reloadSettings } = useSettings();
  const fileRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const confirm = useConfirm();

  const restore = async (file: File) => {
    const ok = await confirm({
      title: "Back-up terugzetten?",
      message: `Alle huidige personen, gebeurtenissen en instellingen worden vervangen door de inhoud van ‘${file.name}’. Vooraf maken we automatisch een momentopname, zodat je dit kan terugdraaien.`,
      confirmLabel: "Terugzetten",
      danger: true,
    });
    if (!ok) return;
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await api.post<{ persons: number; events: number }>("/api/backup/import", fd);
      toast(`Teruggezet: ${res.persons} personen en ${res.events} gebeurtenissen`);
      await reloadSettings();
      void snaps.reload();
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const snapshotNow = async () => {
    await api.post("/api/backup/snapshots");
    toast("Momentopname gemaakt");
    void snaps.reload();
  };

  const loadSamples = async () => {
    const ok = await confirm({
      title: "Voorbeeldgegevens laden?",
      message: "We voegen ongeveer 30 fictieve personen en enkele gebeurtenissen toe, handig om de schermontwerpen te testen. Je bestaande gegevens blijven behouden.",
      confirmLabel: "Laden",
    });
    if (!ok) return;
    const res = await api.post<{ added: number }>("/api/backup/sample-data");
    toast(`${res.added} voorbeelditems toegevoegd`);
  };

  const removeSamples = async () => {
    const ok = await confirm({
      title: "Voorbeeldgegevens verwijderen?",
      message: "We verwijderen de fictieve personen en gebeurtenissen. Je eigen gegevens blijven behouden. Vooraf maken we automatisch een momentopname.",
      confirmLabel: "Verwijderen",
      danger: true,
    });
    if (!ok) return;
    try {
      const res = await api.del<{ removed: number }>("/api/backup/sample-data");
      toast(res.removed ? `${res.removed} voorbeelditems verwijderd` : "Er waren geen voorbeeldgegevens");
      void snaps.reload();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  return (
    <Section title="Back-up" description="Automatisch elke dag een momentopname (laatste 30 bewaard). Exporteer af en toe ook naar een andere plek.">
      <div className="flex flex-wrap gap-2">
        <a className="btn-secondary" href="/api/backup/export" download>
          <IconDownload width={18} height={18} /> Exporteren
        </a>
        <button className="btn-secondary" onClick={() => fileRef.current?.click()} disabled={busy}>
          {busy ? <Spinner /> : <IconUpload width={18} height={18} />} Terugzetten…
        </button>
        <input
          ref={fileRef}
          type="file"
          accept="application/json,.json"
          className="hidden"
          onChange={(e) => e.target.files?.[0] && restore(e.target.files[0])}
        />
        <button className="btn-ghost" onClick={snapshotNow}>Momentopname maken</button>
      </div>
      <div>
        <p className="eyebrow mb-2">Momentopnamen op de server</p>
        {!snaps.data?.length ? (
          <p className="text-[14px] text-ink-faint">Nog geen momentopnamen.</p>
        ) : (
          <ul className="max-h-56 divide-y divide-ink-line overflow-y-auto rounded-xl border border-ink-line">
            {snaps.data.map((s) => (
              <li key={s.name} className="flex items-center justify-between gap-3 px-3.5 py-2 text-[13px]">
                <span className="truncate font-mono">{s.name}</span>
                <a className="shrink-0 font-medium text-ink-soft hover:text-ink" href={`/api/backup/snapshots/${s.name}`} download>
                  {(s.size / 1024).toFixed(0)} kB ↓
                </a>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="border-t border-ink-line pt-4">
        <div className="-ml-3 flex flex-wrap gap-1">
          <button className="btn-ghost text-sm" onClick={loadSamples}>Voorbeeldgegevens laden</button>
          <button className="btn-ghost text-sm" onClick={removeSamples}>Voorbeeldgegevens verwijderen</button>
        </div>
      </div>
    </Section>
  );
}

function PasswordSection() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const toast = useToast();

  const submit = async () => {
    setError(null);
    if (next.length < 8) return setError("Kies een wachtwoord van minstens 8 tekens");
    setBusy(true);
    try {
      await api.post("/api/auth/password", { current_password: current, new_password: next });
      toast("Wachtwoord gewijzigd");
      setCurrent("");
      setNext("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Section title="Wachtwoord" description="Andere aangemelde toestellen worden afgemeld.">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Huidig wachtwoord" htmlFor="pw-cur">
          <input id="pw-cur" type="password" className="input" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} />
        </Field>
        <Field label="Nieuw wachtwoord" htmlFor="pw-new" error={error}>
          <input id="pw-new" type="password" className="input" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} />
        </Field>
      </div>
      <button className="btn-secondary" onClick={submit} disabled={busy || !current || !next}>
        {busy && <Spinner />} Wachtwoord wijzigen
      </button>
    </Section>
  );
}
