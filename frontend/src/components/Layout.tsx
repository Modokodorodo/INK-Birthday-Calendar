import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { api } from "../lib/api";
import { IconCalendar, IconDisplay, IconHome, IconPeople, IconSettings } from "./icons";

const NAV = [
  { to: "/", label: "Overzicht", icon: IconHome },
  { to: "/personen", label: "Personen", icon: IconPeople },
  { to: "/kalender", label: "Kalender", icon: IconCalendar },
  { to: "/display", label: "Display", icon: IconDisplay },
  { to: "/instellingen", label: "Instellingen", icon: IconSettings },
];

export default function Layout({
  children,
  authEnabled,
  onLogout,
}: {
  children: ReactNode;
  authEnabled: boolean;
  onLogout: () => void;
}) {
  const logout = async () => {
    await api.post("/api/auth/logout");
    onLogout();
  };
  return (
    <div className="min-h-dvh">
      <header className="sticky top-0 z-30 border-b border-ink-line/70 bg-paper/85 backdrop-blur-md">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 md:h-16 md:px-8">
          <NavLink to="/" className="flex items-baseline gap-2">
            <span className="font-serif text-xl font-semibold tracking-tight">INK</span>
            <span className="text-[11px] font-semibold uppercase tracking-[0.24em] text-ink-soft">Calendar</span>
          </NavLink>
          <nav className="hidden items-center gap-1 md:flex" aria-label="Hoofdmenu">
            {NAV.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `rounded-lg px-3.5 py-2 text-[15px] font-medium transition ${
                    isActive ? "bg-ink text-paper" : "text-ink-soft hover:bg-ink/5 hover:text-ink"
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
          {authEnabled ? (
            <button onClick={logout} className="btn-ghost px-2.5 py-1.5 text-sm">
              Afmelden
            </button>
          ) : (
            <span className="w-16" />
          )}
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 pb-32 pt-6 md:px-8 md:pb-16 md:pt-10">{children}</main>

      <nav
        className="safe-bottom fixed inset-x-0 bottom-0 z-30 border-t border-ink-line bg-paper-card/95 backdrop-blur-md md:hidden"
        aria-label="Hoofdmenu"
      >
        <div className="grid grid-cols-5">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex flex-col items-center gap-1 pb-2 pt-2.5 text-[11px] font-medium ${
                  isActive ? "text-ink" : "text-ink-faint"
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon width={22} height={22} strokeWidth={isActive ? 2 : 1.6} />
                  {label}
                </>
              )}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}
