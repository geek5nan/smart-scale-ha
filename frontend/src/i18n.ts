import type { Texts } from "./types";

const FILES: Record<string, string> = { zh: "zh-Hans", en: "en" };
const loaded: Record<string, Promise<Texts>> = {};

/** "{0} kg" becomes (a) => `${a} kg`; everything else stays as it is. */
function compile(value: unknown): unknown {
  if (typeof value === "string") {
    return value.includes("{0}") ? (...a: unknown[]) => value.replace(/\{(\d)\}/g, (_, i) => String(a[Number(i)])) : value;
  }
  if (Array.isArray(value)) return value.map(compile);
  if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, compile(v)]));
  return value;
}

export function languageOf(hassLanguage: string): "zh" | "en" {
  return (hassLanguage || "").startsWith("zh") ? "zh" : "en";
}

/** The panel's text in one language, from i18n/<language>.json next to the bundle (same cache key). */
export function loadTexts(language: "zh" | "en"): Promise<Texts> {
  const here = new URL(import.meta.url);
  return (loaded[language] ||= fetch(new URL(`i18n/${FILES[language]}.json${here.search}`, here))
    .then((r) => r.json())
    .then((d) => ({ ...(compile(d.panel) as object), params: d.params, sources: d.backend.sources, identityOwner: compile(d.backend.identity_owner), identityMember: compile(d.backend.identity_member) })));
}
