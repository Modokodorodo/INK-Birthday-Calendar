import type { SVGProps } from "react";
import type { EventType } from "../lib/types";

type P = SVGProps<SVGSVGElement>;

const base = (props: P) => ({
  width: 20,
  height: 20,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.7,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  "aria-hidden": true,
  ...props,
});

export const IconHome = (p: P) => (
  <svg {...base(p)}><path d="M4 10.5 12 4l8 6.5V19a1 1 0 0 1-1 1h-4.5v-5.5h-5V20H5a1 1 0 0 1-1-1z" /></svg>
);
export const IconPeople = (p: P) => (
  <svg {...base(p)}><circle cx="9" cy="8.5" r="3.2" /><path d="M3.5 19c.6-3.2 2.8-5 5.5-5s4.9 1.8 5.5 5" /><path d="M15.5 5.6a3 3 0 0 1 0 5.8M17.5 14.3c1.6.6 2.7 2.2 3 4.7" /></svg>
);
export const IconCalendar = (p: P) => (
  <svg {...base(p)}><rect x="3.5" y="5" width="17" height="15" rx="2.5" /><path d="M3.5 9.5h17M8 3v4M16 3v4" /></svg>
);
export const IconDisplay = (p: P) => (
  <svg {...base(p)}><rect x="3" y="4.5" width="18" height="12" rx="1.8" /><path d="M7 8.5h5M7 11.5h8" /><path d="M9 20h6M12 16.5V20" /></svg>
);
export const IconSettings = (p: P) => (
  <svg {...base(p)}><path d="M4 7h9M17 7h3M4 17h3M11 17h9" /><circle cx="15" cy="7" r="2" /><circle cx="9" cy="17" r="2" /></svg>
);
export const IconPlus = (p: P) => (
  <svg {...base(p)}><path d="M12 5v14M5 12h14" /></svg>
);
export const IconSearch = (p: P) => (
  <svg {...base(p)}><circle cx="11" cy="11" r="6" /><path d="m20 20-4.2-4.2" /></svg>
);
export const IconClose = (p: P) => (
  <svg {...base(p)}><path d="M6 6l12 12M18 6 6 18" /></svg>
);
export const IconChevronLeft = (p: P) => (
  <svg {...base(p)}><path d="m15 5-7 7 7 7" /></svg>
);
export const IconChevronRight = (p: P) => (
  <svg {...base(p)}><path d="m9 5 7 7-7 7" /></svg>
);
export const IconDownload = (p: P) => (
  <svg {...base(p)}><path d="M12 4v11M7 10.5l5 5 5-5M5 20h14" /></svg>
);
export const IconUpload = (p: P) => (
  <svg {...base(p)}><path d="M12 16V5M7 9.5l5-5 5 5M5 20h14" /></svg>
);
export const IconRefresh = (p: P) => (
  <svg {...base(p)}><path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3L19.5 9" /><path d="M19.5 4v5h-5" /></svg>
);
export const IconTrash = (p: P) => (
  <svg {...base(p)}><path d="M5 7h14M10 7V5h4v2M7 7l1 12.5h8L17 7" /></svg>
);
export const IconBattery = (p: P) => (
  <svg {...base(p)}><rect x="3" y="7.5" width="16" height="9" rx="2" /><path d="M21 10.5v3" /></svg>
);
export const IconWifi = (p: P) => (
  <svg {...base(p)}><path d="M3 9.5a13 13 0 0 1 18 0M6 13a8.5 8.5 0 0 1 12 0M9 16.5a4 4 0 0 1 6 0" /><circle cx="12" cy="19.5" r=".6" fill="currentColor" /></svg>
);
export const IconCheck = (p: P) => (
  <svg {...base(p)}><path d="m5 12.5 4.5 4.5L19 7.5" /></svg>
);
export const IconCopy = (p: P) => (
  <svg {...base(p)}><rect x="8" y="8" width="12" height="12" rx="2" /><path d="M16 8V5.5A1.5 1.5 0 0 0 14.5 4h-9A1.5 1.5 0 0 0 4 5.5v9A1.5 1.5 0 0 0 5.5 16H8" /></svg>
);
export const IconCompare = (p: P) => (
  <svg {...base(p)}><rect x="3" y="5" width="7.5" height="14" rx="1.5" /><rect x="13.5" y="5" width="7.5" height="14" rx="1.5" /></svg>
);

/** The same geometric type markers as on the e-ink display. */
export function TypeMark({ type, className = "" }: { type: EventType; className?: string }) {
  const shapes: Record<EventType, JSX.Element> = {
    birthday: <circle cx="8" cy="8" r="5.5" />,
    anniversary: <path d="M8 14 L2.2 8.1 A3.3 3.3 0 0 1 8 4 A3.3 3.3 0 0 1 13.8 8.1 Z" />,
    holiday: <path d="M8 1.5 L9.9 6 L14.6 6.3 L11 9.4 L12.1 14 L8 11.5 L3.9 14 L5 9.4 L1.4 6.3 L6.1 6 Z" />,
    vacation: <path d="M8 2.5 L14.5 13.5 L1.5 13.5 Z" />,
    event: <rect x="3" y="3" width="10" height="10" />,
    reminder: <circle cx="8" cy="8" r="4.6" fill="none" stroke="currentColor" strokeWidth="2.2" />,
    custom: <path d="M8 1.8 L14.2 8 L8 14.2 L1.8 8 Z" />,
  };
  return (
    <svg viewBox="0 0 16 16" fill="currentColor" className={`h-3 w-3 shrink-0 ${className}`} aria-hidden>
      {shapes[type]}
    </svg>
  );
}

export const TYPE_COLOR: Record<EventType, string> = {
  birthday: "text-accent",
  anniversary: "text-accent",
  holiday: "text-sky",
  vacation: "text-moss",
  event: "text-ink",
  reminder: "text-sky",
  custom: "text-ink-soft",
};
