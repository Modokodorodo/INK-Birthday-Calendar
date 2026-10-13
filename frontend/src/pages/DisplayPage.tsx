import { useEffect, useMemo, useState } from "react";
import DevicesPanel from "../components/DevicesPanel";
import { useToast } from "../components/feedback";
import { IconChevronLeft, IconChevronRight, IconCompare, IconDownload } from "../components/icons";
import { Loading, PageHeader, Segmented, Spinner, Toggle } from "../components/ui";
import { qs } from "../lib/api";
import { longDate, parseDate, toISO } from "../lib/format";
import { useApi, useDebounced } from "../lib/hooks";
import { useSettings } from "../lib/settings";
import type { Orientation, Plan, Preset, Settings, Variant } from "../lib/types";

type Zoom = "fit" | "1" | "2";
type Look = "paper" | "exact";

const DENSITY_LABELS: Record<string, string> = {
  spacious: "ruim",
  comfortable: "comfortabel",
  compact: "compact",
  tight: "zeer compact",
};

const STEP_LABELS: Record<string, string> = {
  "extend-future": "extra dagen toegevoegd om het scherm te vullen",
  "shrink-future": "periode ingekort tot wat past",
  "drop-past": "oudere dagen weggelaten",
  "truncate-today": "niet alles van vandaag past",
};

interface SimState {
  date: string;
  variant: Variant;
  orientation: Orientation;
  profile: string;
  color_mode: "auto" | "mono";
  flip: boolean;
  font_scale: number;
  past_days: number;
  future_days: number;
}

function fromSettings(s: Settings): Omit<SimState, "date"> {
  return {
    variant: s.display_theme,
    orientation: s.display_orientation,
    profile: s.display_profile,
    color_mode: s.color_mode,
    flip: s.display_flip,
    font_scale: s.font_scale,
    past_days: s.past_days,
    future_days: s.future_days,
  };
}

function DeviceFrame({
  src,
  width,
  height,
  zoom,
  onLoaded,
  loading,
  label,
}: {
  src: string;
  width: number;
  height: number;
  zoom: Zoom;
  onLoaded?: () => void;
  loading?: boolean;
  label: string;
}) {
  const scale = zoom === "fit" ? undefined : Number(zoom);
  return (
    <div className={zoom === "fit" ? "w-full" : "overflow-auto"}>
      <div
        className="relative mx-auto rounded-[14px] bg-[#2a2926] p-[3%] shadow-lift ring-1 ring-black/10"
        style={
          scale
            ? { width: width * scale + 36, padding: 18 }
            : { maxWidth: width >= height ? "100%" : 480, aspectRatio: undefined }
        }
      >
        <div className="relative overflow-hidden rounded-[3px] bg-[#e2e0d8]" style={{ aspectRatio: `${width} / ${height}` }}>
          <img
            src={src}
            alt={label}
            width={width}
            height={height}
            onLoad={onLoaded}
            onError={onLoaded}
            className={`block h-full w-full ${zoom !== "fit" ? "pixelated" : ""}`}
          />
          {loading && (
            <div className="absolute inset-0 flex items-center justify-center bg-white/40 backdrop-blur-[1px]">
              <span className="flex items-center gap-2 rounded-full bg-ink px-3 py-1.5 text-[13px] text-paper">
                <Spinner className="h-3 w-3" /> Renderen…
              </span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function DisplayPage() {
  const { settings, options, save } = useSettings();
  const presets = useApi<Preset[]>("/api/display/presets");
  const toast = useToast();
  const [sim, setSim] = useState<SimState | null>(null);
  const [zoom, setZoom] = useState<Zoom>("fit");
  const [look, setLook] = useState<Look>("paper");
  const [compare, setCompare] = useState(false);
  const [imgLoading, setImgLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (settings && !sim) {
      setSim({ date: toISO(new Date()), ...fromSettings(settings) });
    }
  }, [settings, sim]);

  // Debounce so dragging a slider does not render dozens of images.
  const debounced = useDebounced(sim, 250);
  // `flip` only rotates the image sent to the device; the preview stays upright.
  const params = useMemo(() => {
    if (!debounced) return null;
    const { flip: _flip, ...rest } = debounced;
    return rest;
  }, [debounced]);
  const src = params ? `/api/preview${qs({ ...params, look })}` : null;
  const plan = useApi<Plan>(params ? `/api/preview/plan${qs(params)}` : null);

  useEffect(() => {
    if (src) setImgLoading(true);
  }, [src]);

  if (!settings || !options || !sim || !params) return <Loading />;

  const set = <K extends keyof SimState>(k: K, v: SimState[K]) => setSim((s) => (s ? { ...s, [k]: v } : s));
  const profile = options.profiles.find((p) => p.key === sim.profile) ?? options.profiles[0];
  const [w, h] =
    sim.orientation === "portrait"
      ? [Math.min(profile.width, profile.height), Math.max(profile.width, profile.height)]
      : [Math.max(profile.width, profile.height), Math.min(profile.width, profile.height)];
  const colorCapable = profile.color_mode !== "mono";

  const stepDay = (delta: number) => {
    const d = parseDate(sim.date);
    d.setDate(d.getDate() + delta);
    set("date", toISO(d));
  };

  const dirty =
    sim.variant !== settings.display_theme ||
    sim.orientation !== settings.display_orientation ||
    sim.profile !== settings.display_profile ||
    sim.color_mode !== settings.color_mode ||
    sim.flip !== settings.display_flip ||
    sim.font_scale !== settings.font_scale ||
    sim.past_days !== settings.past_days ||
    sim.future_days !== settings.future_days;

  const saveDefaults = async () => {
    setSaving(true);
    try {
      await save({
        display_theme: sim.variant,
        display_orientation: sim.orientation,
        display_profile: sim.profile,
        color_mode: sim.color_mode,
        display_flip: sim.flip,
        font_scale: sim.font_scale,
        past_days: sim.past_days,
        future_days: Math.max(sim.future_days, 1),
        max_future_days: Math.max(settings.max_future_days, sim.future_days),
      });
      toast(`Toegepast. Het scherm toont dit vanaf de volgende verversing (${settings.daily_refresh_time}) of na RESET.`);
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setSaving(false);
    }
  };

  const p = plan.data;

  return (
    <>
      <PageHeader eyebrow="E-inkscherm" title="Display">
        Een exacte simulatie: dezelfde afbeelding die het scherm aan de deur ophaalt.
      </PageHeader>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
        {/* Stage */}
        <section className="min-w-0 space-y-4">
          <div className="card overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ink-line px-4 py-3 md:px-5">
              <div className="flex items-center gap-1">
                <button className="btn-ghost p-2" onClick={() => stepDay(-1)} aria-label="Vorige dag">
                  <IconChevronLeft width={18} height={18} />
                </button>
                <p className="min-w-0 font-serif text-lg first-letter:uppercase">{longDate(sim.date, true)}</p>
                <button className="btn-ghost p-2" onClick={() => stepDay(1)} aria-label="Volgende dag">
                  <IconChevronRight width={18} height={18} />
                </button>
              </div>
              <div className="flex items-center gap-2">
                <button
                  className={`btn px-3 py-1.5 text-sm ${compare ? "bg-ink text-paper" : "btn-secondary"}`}
                  onClick={() => setCompare((c) => !c)}
                  aria-pressed={compare}
                >
                  <IconCompare width={17} height={17} /> Vergelijk
                </button>
                <a className="btn-secondary px-3 py-1.5 text-sm" href={`${src}&download=1`} download>
                  <IconDownload width={17} height={17} /> PNG
                </a>
              </div>
            </div>

            <div className="bg-[radial-gradient(ellipse_at_top,#fffefb,#efebe3)] px-4 py-8 md:px-10 md:py-12">
              {compare ? (
                <div className={`grid gap-6 ${sim.orientation === "portrait" ? "grid-cols-1 sm:grid-cols-3" : "grid-cols-1 lg:grid-cols-3"}`}>
                  {options.variants.map((v) => (
                    <button
                      key={v.key}
                      onClick={() => {
                        set("variant", v.key);
                        setCompare(false);
                      }}
                      className="group flex flex-col gap-3 self-start text-left"
                    >
                      <DeviceFrame
                        src={`/api/preview${qs({ ...params, variant: v.key, look })}`}
                        width={w}
                        height={h}
                        zoom="fit"
                        label={v.label}
                      />
                      <p className={`text-center text-sm font-medium ${v.key === sim.variant ? "text-ink" : "text-ink-soft group-hover:text-ink"}`}>
                        {v.label}
                      </p>
                    </button>
                  ))}
                </div>
              ) : (
                <DeviceFrame
                  src={src!}
                  width={w}
                  height={h}
                  zoom={zoom}
                  loading={imgLoading}
                  onLoaded={() => setImgLoading(false)}
                  label="Voorbeeld van het e-inkscherm"
                />
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-ink-line px-4 py-3 text-[13px] text-ink-soft md:px-5">
              <p className="tabular">
                {w} × {h} px · {sim.color_mode === "mono" || !colorCapable ? "zwart-wit" : "6 kleuren"}
                {p && ` · indeling ${DENSITY_LABELS[p.density] ?? p.density}`}
                {p && p.hidden_count > 0 && ` · ${p.hidden_count} items passen niet`}
              </p>
              {!compare && (
                <div className="w-56">
                  <Segmented
                    size="sm"
                    ariaLabel="Zoom"
                    value={zoom}
                    onChange={setZoom}
                    options={[
                      { value: "fit", label: "Passend" },
                      { value: "1", label: "100%" },
                      { value: "2", label: "200%" },
                    ]}
                  />
                </div>
              )}
            </div>
          </div>

          {p && p.steps.some((s) => STEP_LABELS[s]) && (
            <p className="px-1 text-[13px] text-ink-faint">
              Automatische indeling: {p.steps.map((s) => STEP_LABELS[s]).filter(Boolean).join(", ")}.
            </p>
          )}
        </section>

        {/* Controls */}
        <aside className="space-y-4">
          <div className="card space-y-5 p-5">
            <div className="space-y-2">
              <p className="eyebrow">Datum simuleren</p>
              <div className="flex flex-wrap gap-1.5">
                {presets.data?.map((pr) => (
                  <button
                    key={pr.key}
                    onClick={() => set("date", pr.date)}
                    className={`rounded-full border px-3 py-1.5 text-[13px] transition ${
                      sim.date === pr.date ? "border-ink bg-ink text-paper" : "border-ink-line bg-white text-ink-soft hover:border-ink/40"
                    }`}
                  >
                    {pr.label}
                  </button>
                ))}
              </div>
              <input
                type="date"
                className="input"
                value={sim.date}
                onChange={(e) => e.target.value && set("date", e.target.value)}
                aria-label="Kies een datum"
              />
            </div>

            <div className="space-y-2">
              <p className="eyebrow">Ontwerp</p>
              <div className="space-y-2">
                {options.variants.map((v) => (
                  <button
                    key={v.key}
                    onClick={() => set("variant", v.key)}
                    className={`block w-full rounded-xl border px-3.5 py-3 text-left transition ${
                      sim.variant === v.key ? "border-ink bg-ink text-paper" : "border-ink-line bg-white hover:border-ink/40"
                    }`}
                    aria-pressed={sim.variant === v.key}
                  >
                    <span className="block text-[15px] font-medium">
                      {v.label}
                      {v.key === "minimal" && <span className={`ml-2 text-[12px] font-normal ${sim.variant === v.key ? "text-paper/70" : "text-ink-faint"}`}>standaard</span>}
                    </span>
                    <span className={`mt-0.5 block text-[13px] ${sim.variant === v.key ? "text-paper/75" : "text-ink-faint"}`}>
                      {v.description}
                    </span>
                  </button>
                ))}
              </div>
            </div>

            <div className="space-y-3">
              <p className="eyebrow">Scherm</p>
              <select className="input" value={sim.profile} onChange={(e) => set("profile", e.target.value)} aria-label="Schermprofiel">
                {options.profiles.map((pr) => (
                  <option key={pr.key} value={pr.key}>{pr.label}</option>
                ))}
              </select>
              <Segmented
                ariaLabel="Oriëntatie"
                value={sim.orientation}
                onChange={(v) => set("orientation", v)}
                options={[
                  { value: "landscape", label: "Liggend" },
                  { value: "portrait", label: "Staand" },
                ]}
              />
              <Segmented
                ariaLabel="Kleur"
                value={colorCapable ? sim.color_mode : "mono"}
                onChange={(v) => colorCapable && set("color_mode", v)}
                options={[
                  { value: "auto", label: colorCapable ? "Kleur" : "Kleur (n.v.t.)" },
                  { value: "mono", label: "Zwart-wit" },
                ]}
              />
              <Segmented
                ariaLabel="Weergave"
                value={look}
                onChange={setLook}
                options={[
                  { value: "paper", label: "Echt papier" },
                  { value: "exact", label: "Exacte pixels" },
                ]}
              />
              <Toggle
                checked={sim.flip}
                onChange={(v) => set("flip", v)}
                label="180° draaien"
                description="Als het scherm ondersteboven hangt. Het voorbeeld hierboven blijft rechtop."
              />
            </div>
          </div>

          <div className="card space-y-5 p-5">
            <p className="eyebrow">Typografie & periode</p>
            <div className="space-y-1.5">
              <div className="flex justify-between text-sm">
                <label htmlFor="fs" className="font-medium">Tekstgrootte</label>
                <span className="tabular text-ink-soft">{Math.round(sim.font_scale * 100)}%</span>
              </div>
              <input
                id="fs"
                type="range"
                min={0.8}
                max={1.3}
                step={0.05}
                value={sim.font_scale}
                onChange={(e) => set("font_scale", Number(e.target.value))}
                className="w-full accent-ink"
              />
              <p className="text-[12px] text-ink-faint">
                Groter = beter leesbaar, maar minder dagen tegelijk. Lange namen lopen door op een tweede regel.
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <label className="space-y-1.5 text-sm font-medium">
                Dagen terug
                <input
                  type="number"
                  min={0}
                  max={14}
                  className="input tabular"
                  value={sim.past_days}
                  onChange={(e) => set("past_days", Math.max(0, Math.min(14, Number(e.target.value) || 0)))}
                />
              </label>
              <label className="space-y-1.5 text-sm font-medium">
                Dagen vooruit
                <input
                  type="number"
                  min={1}
                  max={120}
                  className="input tabular"
                  value={sim.future_days}
                  onChange={(e) => set("future_days", Math.max(1, Math.min(120, Number(e.target.value) || 1)))}
                />
              </label>
            </div>
          </div>
          <p className="px-1 text-[13px] text-ink-faint">
            Ontwerp, oriëntatie, kleur, tekstgrootte en periode gelden voor het scherm aan de deur. Het scherm
            ververst dagelijks om {settings.daily_refresh_time}; druk op RESET op het scherm om meteen te verversen.
          </p>
        </aside>
      </div>

      <div className="mt-8">
        <DevicesPanel />
      </div>

      <div
        className={`fixed inset-x-0 bottom-[4.6rem] z-20 px-4 transition md:bottom-6 ${
          dirty ? "translate-y-0 opacity-100" : "pointer-events-none translate-y-4 opacity-0"
        }`}
      >
        <div className="mx-auto flex max-w-xl items-center justify-between gap-4 rounded-2xl bg-ink px-5 py-3 text-paper shadow-lift">
          <span className="text-[15px]">Niet toegepast op het scherm</span>
          <div className="flex gap-2">
            <button
              className="btn px-3 py-1.5 text-sm text-paper/80 hover:text-paper"
              onClick={() => setSim((cur) => (cur ? { ...cur, ...fromSettings(settings) } : cur))}
            >
              Herstellen
            </button>
            <button className="btn bg-paper px-4 py-1.5 text-sm text-ink hover:bg-white" onClick={saveDefaults} disabled={saving}>
              {saving && <Spinner />} Toepassen op het scherm
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
