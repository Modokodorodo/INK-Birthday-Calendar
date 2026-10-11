import { useState, type FormEvent } from "react";
import { api } from "../lib/api";
import { timeAgo } from "../lib/format";
import { useApi } from "../lib/hooks";
import { useSettings } from "../lib/settings";
import type { Device } from "../lib/types";
import { useConfirm, useToast } from "./feedback";
import { IconBattery, IconCopy, IconPlus, IconRefresh, IconTrash, IconWifi } from "./icons";
import { ErrorNote, Field, Loading, Modal, Segmented, Spinner } from "./ui";

function online(d: Device) {
  if (!d.last_seen) return "never";
  const hours = (Date.now() - new Date(`${d.last_seen}Z`).getTime()) / 3600_000;
  return hours < 26 ? "ok" : "late";
}

export default function DevicesPanel() {
  const { data, error, loading, reload } = useApi<Device[]>("/api/devices");
  const { options, settings } = useSettings();
  const [addOpen, setAddOpen] = useState(false);
  const [name, setName] = useState("Badkamerdeur");
  const [model, setModel] = useState("");
  const [orientation, setOrientation] = useState<"landscape" | "portrait">("landscape");
  const [busy, setBusy] = useState(false);
  const [token, setToken] = useState<{ device: Device; token: string } | null>(null);
  const toast = useToast();
  const confirm = useConfirm();

  const create = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const dev = await api.post<Device & { token: string }>("/api/devices", {
        name,
        display_model: model || settings?.display_profile,
        orientation,
      });
      setAddOpen(false);
      setToken({ device: dev, token: dev.token });
      void reload();
    } catch (err) {
      toast((err as Error).message, "error");
    } finally {
      setBusy(false);
    }
  };

  const refresh = async (d: Device) => {
    await api.post(`/api/devices/${d.id}/refresh`);
    toast(`${d.name} ververst bij de volgende keer dat het ontwaakt`);
    void reload();
  };

  const rotate = async (d: Device) => {
    const ok = await confirm({
      title: "Nieuwe sleutel maken?",
      message: "De oude sleutel werkt meteen niet meer. Je moet de nieuwe sleutel op het apparaat instellen.",
      confirmLabel: "Nieuwe sleutel",
    });
    if (!ok) return;
    const res = await api.post<Device & { token: string }>(`/api/devices/${d.id}/token`);
    setToken({ device: res, token: res.token });
  };

  const remove = async (d: Device) => {
    const ok = await confirm({
      title: "Apparaat verwijderen?",
      message: (
        <>
          <strong className="text-ink">{d.name}</strong> kan daarna geen afbeeldingen meer ophalen. Het scherm blijft
          de laatste afbeelding tonen.
        </>
      ),
      confirmLabel: "Verwijderen",
      danger: true,
    });
    if (!ok) return;
    await api.del(`/api/devices/${d.id}`);
    toast("Apparaat verwijderd");
    void reload();
  };

  const profileLabel = (key: string) => options?.profiles.find((p) => p.key === key)?.label ?? key;

  return (
    <section className="card p-5 md:p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-medium">Apparaten</h2>
          <p className="text-[14px] text-ink-faint">E-inkschermen die hun afbeelding bij deze server ophalen.</p>
        </div>
        <button className="btn-secondary" onClick={() => setAddOpen(true)}>
          <IconPlus width={18} height={18} /> Apparaat koppelen
        </button>
      </div>

      {loading && !data ? (
        <Loading />
      ) : error ? (
        <ErrorNote message={error} onRetry={reload} />
      ) : !data?.length ? (
        <div className="rounded-2xl border border-dashed border-ink-line px-5 py-8 text-center">
          <p className="font-serif text-lg">Nog geen scherm gekoppeld</p>
          <p className="mx-auto mt-1 max-w-md text-[14px] text-ink-faint">
            Geen probleem: alles werkt ook zonder hardware. De simulator hierboven toont exact wat een scherm zou
            tonen.
          </p>
        </div>
      ) : (
        <ul className="divide-y divide-ink-line">
          {data.map((d) => {
            const state = online(d);
            return (
              <li key={d.id} className="flex flex-wrap items-center gap-4 py-4">
                <span
                  className={`h-2.5 w-2.5 shrink-0 rounded-full ${
                    state === "ok" ? "bg-moss" : state === "late" ? "bg-accent" : "bg-ink/20"
                  }`}
                  title={state === "ok" ? "Recent gezien" : state === "late" ? "Al even niet gezien" : "Nog nooit verbonden"}
                />
                <div className="min-w-0 flex-1">
                  <p className="font-medium">
                    {d.name} <span className="text-[13px] font-normal text-ink-faint">#{d.id}</span>
                  </p>
                  <p className="text-[13px] text-ink-faint">
                    {profileLabel(d.display_model)} · {d.orientation === "portrait" ? "staand" : "liggend"} · laatst
                    gezien {timeAgo(d.last_seen)}
                    {d.firmware_version && ` · firmware ${d.firmware_version}`}
                  </p>
                  {d.last_error && <p className="mt-1 text-[13px] text-accent">Laatste fout: {d.last_error}</p>}
                  {d.refresh_requested && <p className="mt-1 text-[13px] text-sky">Verversing aangevraagd</p>}
                </div>
                <div className="flex items-center gap-4 text-[13px] text-ink-soft">
                  <span className="flex items-center gap-1.5" title="Batterij">
                    <IconBattery width={18} height={18} />
                    {d.battery_level !== null ? `${d.battery_level}%` : "—"}
                  </span>
                  <span className="flex items-center gap-1.5" title="Wifi-signaal">
                    <IconWifi width={18} height={18} />
                    {d.rssi !== null ? `${d.rssi} dBm` : "—"}
                  </span>
                </div>
                <div className="flex gap-1">
                  <button className="btn-ghost p-2" title="Verversen" aria-label="Verversen" onClick={() => refresh(d)}>
                    <IconRefresh width={18} height={18} />
                  </button>
                  <button className="btn-ghost px-2.5 py-1.5 text-sm" onClick={() => rotate(d)}>
                    Sleutel
                  </button>
                  <button className="btn-ghost p-2 text-accent" title="Verwijderen" aria-label="Verwijderen" onClick={() => remove(d)}>
                    <IconTrash width={18} height={18} />
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title="Apparaat koppelen"
        footer={
          <div className="flex justify-end gap-3">
            <button className="btn-secondary" onClick={() => setAddOpen(false)}>Annuleren</button>
            <button className="btn-primary" form="device-form" disabled={busy || !name.trim()}>
              {busy && <Spinner />} Koppelen
            </button>
          </div>
        }
      >
        <form id="device-form" onSubmit={create} className="space-y-5">
          <Field label="Naam" htmlFor="d-name">
            <input id="d-name" className="input" value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Field label="Schermtype" htmlFor="d-model">
            <select id="d-model" className="input" value={model || settings?.display_profile} onChange={(e) => setModel(e.target.value)}>
              {options?.profiles.map((p) => (
                <option key={p.key} value={p.key}>{p.label}</option>
              ))}
            </select>
          </Field>
          <div className="space-y-1.5">
            <span className="block text-sm font-medium">Oriëntatie</span>
            <Segmented
              value={orientation}
              onChange={setOrientation}
              options={[
                { value: "landscape", label: "Liggend" },
                { value: "portrait", label: "Staand" },
              ]}
            />
          </div>
        </form>
      </Modal>

      <Modal
        open={token !== null}
        onClose={() => setToken(null)}
        title="Apparaatsleutel"
        footer={
          <div className="flex justify-end">
            <button className="btn-primary" onClick={() => setToken(null)}>Ik heb de sleutel bewaard</button>
          </div>
        }
      >
        {token && (
          <div className="space-y-4 text-[15px]">
            <p className="text-ink-soft">
              Stel deze gegevens in op <strong className="text-ink">{token.device.name}</strong>. De sleutel wordt maar één
              keer getoond.
            </p>
            <dl className="space-y-3 rounded-2xl bg-paper-deep/70 p-4">
              <div>
                <dt className="eyebrow">Apparaat-ID</dt>
                <dd className="font-mono text-lg">{token.device.id}</dd>
              </div>
              <div>
                <dt className="eyebrow">Sleutel</dt>
                <dd className="flex items-center gap-2">
                  <code className="min-w-0 flex-1 break-all font-mono text-[13px]">{token.token}</code>
                  <button
                    className="btn-ghost p-2"
                    aria-label="Kopiëren"
                    onClick={() => {
                      void navigator.clipboard?.writeText(token.token);
                      toast("Sleutel gekopieerd");
                    }}
                  >
                    <IconCopy width={18} height={18} />
                  </button>
                </dd>
              </div>
              <div>
                <dt className="eyebrow">Server</dt>
                <dd className="font-mono text-[13px]">{window.location.origin}</dd>
              </div>
            </dl>
          </div>
        )}
      </Modal>
    </section>
  );
}
