export type EventType =
  | "birthday"
  | "anniversary"
  | "holiday"
  | "vacation"
  | "event"
  | "reminder"
  | "custom";

export interface Person {
  id: number;
  name: string;
  birthday_month: number;
  birthday_day: number;
  birth_year: number | null;
  date_of_birth: string | null;
  category: string | null;
  show_age: boolean;
  notes: string | null;
  next_birthday: string;
  days_until: number;
  turns: number | null;
}

export interface PersonInput {
  name: string;
  birthday_month: number;
  birthday_day: number;
  birth_year: number | null;
  category: string | null;
  show_age: boolean;
  notes: string | null;
}

export interface CalendarEvent {
  id: number;
  title: string;
  description: string | null;
  event_type: EventType;
  start_date: string;
  end_date: string | null;
  all_day: boolean;
  start_time: string | null;
  recurrence_rule: string | null;
  related_person_id: number | null;
  show_anniversary_count: boolean;
  category: string | null;
  source: string;
}

export type EventInput = Omit<CalendarEvent, "id" | "source">;

export interface Occurrence {
  key: string;
  date: string;
  end_date: string;
  title: string;
  event_type: EventType;
  years: number | null;
  time: string | null;
  person_id: number | null;
  event_id: number | null;
  category: string | null;
  source: string;
  days_until: number;
}

export interface Overview {
  today: string;
  today_events: Occurrence[];
  birthdays: Occurrence[];
  holidays: Occurrence[];
  important: Occurrence[];
  counts: { persons: number; events: number; next_30_days: number };
}

export interface Settings {
  timezone: string;
  language: "nl" | "en";
  display_title: string;
  past_days: number;
  future_days: number;
  adaptive_window: boolean;
  max_future_days: number;
  display_theme: Variant;
  display_orientation: Orientation;
  display_flip: boolean;
  display_profile: string;
  color_mode: "auto" | "mono";
  font_scale: number;
  min_font_px: number;
  show_ages: boolean;
  leap_day_rule: "feb28" | "mar1";
  holiday_region: "none" | "BE" | "NL";
  daily_refresh_time: string;
  refresh_interval_minutes: number;
  categories: string[];
}

export type Variant = "minimal" | "timeline" | "typographic";
export type Orientation = "landscape" | "portrait";

export interface DisplayOptions {
  profiles: { key: string; label: string; width: number; height: number; color_mode: string; description: string }[];
  variants: { key: Variant; label: string; description: string }[];
  holiday_regions: { key: string; label: string }[];
  languages: { key: string; label: string }[];
  timezones: string[];
}

export interface Preset {
  key: string;
  label: string;
  date: string;
}

export interface Plan {
  date: string;
  width: number;
  height: number;
  color_mode: string;
  density: string;
  font_px: number;
  steps: string[];
  used: number;
  budget: number;
  hidden_count: number;
  days: { date: string; relation: string; shown: number; hidden: number }[];
}

export interface Device {
  id: number;
  name: string;
  display_model: string;
  width: number;
  height: number;
  color_mode: string;
  refresh_requested: boolean;
  last_image_version: string | null;
  last_seen: string | null;
  last_refresh: string | null;
  battery_level: number | null;
  battery_voltage: number | null;
  rssi: number | null;
  firmware_version: string | null;
  last_error: string | null;
  token?: string;
}

export interface Snapshot {
  name: string;
  size: number;
  created_at: string;
}

/** Persons that look like the same person, with a Dutch reason. */
export interface PersonMatch {
  reason: string;
  persons: Person[];
}
