import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "./api";
import type { DisplayOptions, Settings } from "./types";

interface Ctx {
  settings: Settings | null;
  options: DisplayOptions | null;
  save: (patch: Partial<Settings>) => Promise<Settings>;
  reload: () => Promise<void>;
}

const SettingsCtx = createContext<Ctx>({
  settings: null,
  options: null,
  save: async () => {
    throw new Error("not ready");
  },
  reload: async () => {},
});

export const useSettings = () => useContext(SettingsCtx);

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [options, setOptions] = useState<DisplayOptions | null>(null);

  const reload = useCallback(async () => {
    const [s, o] = await Promise.all([
      api.get<Settings>("/api/settings"),
      api.get<DisplayOptions>("/api/display/options"),
    ]);
    setSettings(s);
    setOptions(o);
  }, []);

  useEffect(() => {
    void reload().catch(() => {});
  }, [reload]);

  const save = useCallback(
    async (patch: Partial<Settings>) => {
      if (!settings) throw new Error("Instellingen nog niet geladen");
      const next = await api.put<Settings>("/api/settings", { ...settings, ...patch });
      setSettings(next);
      return next;
    },
    [settings],
  );

  return <SettingsCtx.Provider value={{ settings, options, save, reload }}>{children}</SettingsCtx.Provider>;
}
