import { svg } from "lit";
import type { Member } from "./types";

export const UNITS: Record<string, string> = {
  weight: "kg", bmi: "", body_fat: "%", fat_mass: "kg", lean_mass: "kg", body_water: "%", basal_metabolism: "kcal",
  muscle_mass: "kg", visceral_fat: "", heart_rate: "bpm", bone_mass: "kg",
};
const DIGITS: Record<string, number> = { basal_metabolism: 0, visceral_fat: 0, heart_rate: 0 };
export const DAY = 864e5;

export const num = (key: string, v: number | null | undefined) => (v == null ? "–" : Number(v).toFixed(DIGITS[key] ?? 1));
export const fmt = (key: string, v: number | null | undefined) =>
  v == null ? "–" : `${num(key, v)}${UNITS[key] ? " " + UNITS[key] : ""}`;
export const initial = (name: string | null | undefined) => ([...String(name || "?").trim()][0] || "?").toUpperCase();

/** Units and digits of every parameter a Xiaomi 8-electrode report can carry; names are in i18n/<language>.json. */
export const PARAMS: Record<string, [string, number]> = {
  weight: ["kg", 1], bmi: ["", 1], body_fat_rate: ["%", 1], fat_mass: ["kg", 1], muscle_mass: ["kg", 1], muscle_rate: ["%", 1],
  moisture_rate: ["%", 1], body_moisture_mass: ["kg", 1], bone_mass: ["kg", 1], bone_rate: ["%", 1], protein_mass: ["kg", 1],
  protein_rate: ["%", 1], visceral_fat: ["", 0], bpm: ["bpm", 0], basal_metabolism: ["kcal/d", 0], body_age: ["", 0],
  body_score: ["", 0], whr: ["", 2], limbs_skeletal_muscle_index: ["kg/m²", 1], recommended_calories_intake: ["kcal/d", 0],
  standard_weight: ["kg", 1], standard_weight_v2: ["kg", 1], weight_control: ["kg", 1], fat_control: ["kg", 1],
  muscle_control: ["kg", 1], body_shape: ["", 0], somatotype: ["", 0], score_standard_type: ["", 0],
};
for (const part of ["left_upper_limb", "right_upper_limb", "left_lower_limb", "right_lower_limb", "trunk"]) {
  PARAMS[`${part}_muscle_mass`] = ["kg", 1];
  PARAMS[`${part}_fat_mass`] = ["kg", 1];
  PARAMS[`${part}_muscle_mass_level`] = ["", 0];
  PARAMS[`${part}_fat_mass_level`] = ["", 0];
}
for (const part of ["limbs", "upper_limb", "lower_limb"]) {
  PARAMS[`${part}_muscle_balance`] = ["", 0];
  PARAMS[`${part}_fat_balance`] = ["", 0];
}

/** Material Design Icons paths (Apache 2.0), inlined so the panel needs nothing else from the frontend. */
const ICONS = {
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
  pencil: "M20.71,7.04C21.1,6.65 21.1,6 20.71,5.63L18.37,3.29C18,2.9 17.35,2.9 16.96,3.29L15.12,5.12L18.87,8.87M3,17.25V21H6.75L17.81,9.93L14.06,6.18L3,17.25Z",
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  check: "M21,7L9,19L3.5,13.5L4.91,12.09L9,16.17L19.59,5.59L21,7Z",
  chevron: "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z",
  alert: "M11,15H13V17H11V15M11,7H13V13H11V7M12,2C6.47,2 2,6.5 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4A8,8 0 0,1 20,12A8,8 0 0,1 12,20Z",
  account: "M12,4A4,4 0 0,1 16,8A4,4 0 0,1 12,12A4,4 0 0,1 8,8A4,4 0 0,1 12,4M12,14C16.42,14 20,15.79 20,18V20H4V18C4,15.79 7.58,14 12,14Z",
  info: "M11,9H13V7H11M12,20C7.59,20 4,16.41 4,12C4,7.59 7.59,4 12,4C16.41,4 20,7.59 20,12C20,16.41 16.41,20 12,20M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M11,17H13V11H11V17Z",
};
export type IconName = keyof typeof ICONS;
export const icon = (name: IconName) =>
  svg`<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d=${ICONS[name]}></path></svg>`;

/** "Today 10:57", "Yesterday 22:56" or a date, in the user's language. */
export function when(iso: string, language: string, texts: { today: string; yesterday: string }, dateOnly = false): string {
  const d = new Date(iso), now = new Date();
  const time = d.toLocaleTimeString(language, { hour: "2-digit", minute: "2-digit" });
  const days = Math.round((new Date(now.toDateString()).getTime() - new Date(d.toDateString()).getTime()) / DAY);
  const date = d.toLocaleDateString(language, { month: "short", day: "numeric", ...(d.getFullYear() !== now.getFullYear() ? { year: "numeric" } : {}) });
  if (dateOnly) return date;
  if (days === 0) return `${texts.today} ${time}`;
  if (days === 1) return `${texts.yesterday} ${time}`;
  return `${date} ${time}`;
}

/** A month's short name in the user's language (e.g. "Mar"), from the browser rather than a catalog. */
export function monthName(month: number, language: string): string {
  return new Date(2000, month - 1, 1).toLocaleString(language || undefined, { month: "short" });
}

/** Age in whole years today; a missing birth month counts as July. */
export function age(member: Member | null | undefined): number | null {
  if (!member) return null;
  const now = new Date();
  if (member.birth_date) {
    const b = new Date(member.birth_date);
    const before = now.getMonth() < b.getMonth() || (now.getMonth() === b.getMonth() && now.getDate() < b.getDate());
    return now.getFullYear() - b.getFullYear() - (before ? 1 : 0);
  }
  if (!member.birth_year) return null;
  return now.getFullYear() - member.birth_year - (now.getMonth() + 1 < (member.birth_month || 7) ? 1 : 0);
}
