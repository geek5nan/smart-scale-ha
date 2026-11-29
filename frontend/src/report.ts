import { html, nothing, svg } from "lit";
import type { Ctx } from "./context";
import type { Details, Member, Texts, Weighing } from "./types";

/** The values a report can use: the household metrics, then whatever else the scale reported. */
interface Values {
  weight: number; bmi?: number; fat?: number; fat_mass?: number; water?: number; hr?: number; visceral?: number;
  bone?: number; muscle?: number; asmi?: number; protein?: number | null; score?: number; params: Record<string, number>;
}
interface Profile { male: boolean | null; age: number | null; height: number | null; member?: Member }
interface Range {
  key: string; value: number; unit: string; digits: number; bounds: number[]; labels: string[]; tones: string[];
  min: number; max: number; index: number; pos: number;
}

function values(r: Weighing, details: Details): Values {
  const m = r.metrics || {}, p = details.parameters || {};
  const weight = m.weight ?? r.weight_kg;
  return {
    weight, bmi: m.bmi ?? p.bmi, fat: m.body_fat ?? p.body_fat_rate, fat_mass: m.fat_mass ?? p.fat_mass,
    water: m.body_water ?? p.moisture_rate, hr: m.heart_rate ?? p.bpm, visceral: m.visceral_fat ?? p.visceral_fat,
    bone: m.bone_mass ?? p.bone_mass, muscle: m.muscle_mass ?? p.muscle_mass, asmi: p.limbs_skeletal_muscle_index,
    protein: p.protein_rate ?? (p.protein_mass && weight ? (100 * p.protein_mass) / weight : null),
    score: p.body_score, params: p,
  };
}

/** Who stood on the scale, as far as the report needs: sex, age, height (all may be unknown). */
function profile(ctx: Ctx, r: Weighing, v: Values): Profile {
  const member = ctx.owner(r) ? ctx.member(r.person) : undefined;
  const height = member?.height_cm ? member.height_cm : v.weight && v.bmi ? 100 * Math.sqrt(v.weight / v.bmi) : null;
  return { male: member ? !!member.male : null, age: member ? ctx.age(member) : null, height, member };
}

/** Reference ranges; the note under the report says where each comes from. */
function ranges(t: Texts, v: Values, prof: Profile): Range[] {
  const L = t.rep.labels, out: Range[] = [];
  const add = (key: string, value: number | null | undefined, unit: string, digits: number, bounds: number[],
               labels: string[], tones: string[], min: number, max: number) => {
    if (value != null && Number.isFinite(Number(value))) out.push({ key, value: Number(value), unit, digits, bounds, labels, tones, min, max, index: 0, pos: 0 });
  };
  const four = ["low", "ok", "high", "bad"];
  const h = prof.height ? prof.height / 100 : null;
  if (h) add("weight", v.weight, "kg", 1, [18.5, 24, 28].map((b) => b * h * h), [L.thin, L.normal, L.heavy, L.obese], four, 14 * h * h, 35 * h * h);
  add("bmi", v.bmi, "", 1, [18.5, 24, 28], [L.low, L.normal, L.high, L.veryHigh], four, 14, 35);
  if (prof.male != null) {
    const fb = prof.male ? [10, 20, 25] : [20, 30, 35];
    add("body_fat", v.fat, "%", 1, fb, [L.thin, L.standard, L.heavy, L.obese], four, fb[0] - 8, fb[2] + 12);
    if (v.weight) add("fat_mass", v.fat_mass, "kg", 1, fb.map((b) => (b * v.weight) / 100), [L.thin, L.standard, L.heavy, L.obese], four,
      ((fb[0] - 8) * v.weight) / 100, ((fb[2] + 12) * v.weight) / 100);
    const wb = prof.male ? [55, 65] : [45, 60];
    add("water", v.water, "%", 1, wb, [L.lack, L.standard, L.good], ["high", "ok", "ok"], wb[0] - 15, wb[1] + 10);
    if (v.weight) {
      const std = prof.male ? (v.weight < 60 ? 2.5 : v.weight < 75 ? 2.9 : 3.2) : (v.weight < 45 ? 1.8 : v.weight < 60 ? 2.2 : 2.5);
      add("bone", v.bone, "kg", 1, [std], [L.lack, L.standard], ["high", "ok"], std * 0.6, std * 1.4);
    }
    const cut = prof.male ? 7.0 : 5.7;
    add("asmi", v.asmi, "kg/m²", 1, [cut], [L.low, L.normal], ["high", "ok"], cut * 0.7, cut * 1.5);
  }
  add("protein", v.protein, "%", 1, [16, 20], [L.lack, L.standard, L.good], ["high", "ok", "ok"], 10, 26);
  add("heart_rate", v.hr, "bpm", 0, [60, 100], [L.low, L.normal, L.high], ["high", "ok", "high"], 40, 130);
  add("visceral", v.visceral, "", 0, [10, 15], [L.standard, L.high, L.veryHigh], ["ok", "high", "bad"], 1, 25);
  for (const spec of out) {
    const n = spec.bounds.length + 1;
    let i = spec.bounds.findIndex((b) => spec.value < b);
    if (i < 0) i = n - 1;
    const lo = i === 0 ? spec.min : spec.bounds[i - 1], hi = i === n - 1 ? spec.max : spec.bounds[i];
    spec.index = i;
    spec.pos = (100 * (i + Math.min(1, Math.max(0, (spec.value - lo) / (hi - lo || 1))))) / n;
  }
  return out;
}

const rangeBar = (t: Texts, spec: Range) => html`<div class="rng">
  <div class="rng-head"><span class="muted">${t.rep.items[spec.key] || spec.key}</span>
    <span class="num">${spec.value.toFixed(spec.digits)}<small>${spec.unit}</small></span></div>
  <div class="rng-bar">${spec.labels.map((_, j) => html`<i class="tone-${spec.tones[j]} ${j === spec.index ? "on" : ""}"></i>`)}
    <b style="left:${spec.pos.toFixed(1)}%"></b></div>
  <div class="rng-labels">${spec.labels.map((l, j) => html`<span class=${j === spec.index ? "on" : ""}>${l}</span>`)}</div>
</div>`;

/** BMI against body fat, three by three; needs sex for the body fat thresholds. */
function bodyType(t: Texts, v: Values, prof: Profile) {
  const R = t.rep;
  if (v.bmi == null || v.fat == null || prof.male == null) return null;
  const row = v.bmi < 18.5 ? 0 : v.bmi < 24 ? 1 : 2;
  const fb = prof.male ? [10, 20] : [20, 30];
  const col = v.fat < fb[0] ? 0 : v.fat < fb[1] ? 1 : 2;
  return html`<div class="matrix">
    ${[2, 1, 0].map((y) => html`<span class="axis">${R.axisBmi[y]}</span>${[0, 1, 2].map((x) =>
      html`<span class="cell ${y === row && x === col ? "on" : ""}">${R.types[y][x]}</span>`)}`)}
    <span class="axis corner">BMI ╲ ${R.items.body_fat}</span>${R.axisFat.map((a: string) => html`<span class="axis">${a}</span>`)}
  </div>`;
}

/** Arms, legs and trunk from a Xiaomi 8-electrode report; level codes 0 and 1 were checked against Mi Fitness, others show as codes. */
function segments(t: Texts, params: Record<string, number>, kind: "fat" | "muscle") {
  const R = t.rep, names = ["left_upper_limb", "right_upper_limb", "trunk", "left_lower_limb", "right_lower_limb"];
  if (!names.some((n) => params[`${n}_${kind}_mass`] != null)) return null;
  // Code 1 is "above standard": a warning for fat, but more muscle is not a problem.
  const tone = (code?: number) => (code === 0 ? "ok" : code === 1 ? (kind === "muscle" ? "ok" : "high") : "none");
  const level = (code?: number) => (code == null ? "" : R.levelCodes[code] || R.code(code));
  const info = Object.fromEntries(names.map((n) => [n, { value: params[`${n}_${kind}_mass`], code: params[`${n}_${kind}_mass_level`] }]));
  const label = (n: string, cls: string, area: string) => html`<div class="seg-label ${cls} tone-${tone(info[n].code)}" style="grid-area:${area}">
    <div class="num">${info[n].value != null ? Number(info[n].value).toFixed(1) : "–"}<small>kg</small></div>
    <div class="name">${R.seg[n]}</div><div class="lvl">${level(info[n].code)}</div></div>`;
  const part = (n: string, x: number, y: number, w: number, h: number, rx: number) =>
    svg`<g class="tone-${tone(info[n].code)}"><rect class="part" x=${x} y=${y} width=${w} height=${h} rx=${rx}></rect></g>`;
  const figure = html`<svg viewBox="0 0 110 210" aria-hidden="true">${svg`<circle class="head" cx="55" cy="16" r="12"></circle>
    ${part("trunk", 34, 32, 42, 72, 12)}${part("left_upper_limb", 15, 34, 15, 68, 7)}${part("right_upper_limb", 80, 34, 15, 68, 7)}
    ${part("left_lower_limb", 36, 108, 18, 98, 8)}${part("right_lower_limb", 56, 108, 18, 98, 8)}`}</svg>`;
  const balance = ["upper_limb", "lower_limb", "limbs"].filter((b) => params[`${b}_${kind}_balance`] != null).map((b) => {
    const code = params[`${b}_${kind}_balance`];
    return html`<div><b>${R.balanceCodes[code] || R.code(code)}</b><span>${R.balance[b]}</span></div>`;
  });
  return html`<div class="rcard"><h4>${R.segments} · ${R[kind]}</h4>
    <div class="legend"><span class="tone-ok">${R.levelCodes[0]}</span><span class="tone-high">${R.levelCodes[1]}</span></div>
    <div class="figure-grid" style="grid-template-areas:'lu fig ru' 'x fig tr' 'll fig rl'">
      ${label("left_upper_limb", "", "lu")}${figure}${label("right_upper_limb", "right", "ru")}
      ${label("trunk", "right", "tr")}${label("left_lower_limb", "", "ll")}${label("right_lower_limb", "right", "rl")}
    </div>${balance.length ? html`<div class="balance">${balance}</div>` : nothing}</div>`;
}

function controls(t: Texts, params: Record<string, number>) {
  const R = t.rep, keys = ["weight_control", "fat_control", "muscle_control"].filter((k) => params[k] != null);
  if (!keys.length) return nothing;
  const text = (k: string, v: number) => {
    const amount = Math.abs(v).toFixed(1);
    if (k === "muscle_control") return v > 0 ? R.gain(amount) : R.keep;  // never advise losing muscle
    return v < 0 ? R.lose(amount) : v > 0 ? R.gain(amount) : R.keep;
  };
  return html`<div class="rcard"><h4>${R.controls}</h4><div class="ctl">${keys.map((k) =>
    html`<div><b class="num">${text(k, Number(params[k]))}</b><span>${R.ctl[k]}</span></div>`)}</div></div>`;
}

/**
 * The visual report for one weighing, or null when it has nothing beyond the weight or nobody has claimed it:
 * ranges, scores and suggested changes only mean something for a known person.
 */
export function report(ctx: Ctx, r: Weighing, details: Details) {
  const t = ctx.t, R = t.rep, v = values(r, details), prof = profile(ctx, r, v);
  if (!prof.member || (v.bmi == null && v.fat == null)) return null;
  const specs = ranges(t, v, prof), zh = ctx.zh;
  // Name what is outside its range; the bars below carry the band, so the headline stays neutral.
  const flagged = specs.filter((s) => s.tones[s.index] !== "ok").map((s) => R.items[s.key] || s.key);
  const who = [prof.male == null ? null : prof.male ? t.male : t.female, prof.age != null ? `${prof.age} ${R.years}` : null,
    prof.member?.height_cm ? `${prof.member.height_cm} cm` : null].filter(Boolean).join(" · ");
  const p = v.params;
  const facts = ([["whr", p.whr, 2, ""], ["body_age", p.body_age, 0, R.years],
    ["basal_metabolism", r.metrics.basal_metabolism ?? p.basal_metabolism, 0, "kcal"],
    ["recommended_calories_intake", p.recommended_calories_intake, 0, "kcal"], ["muscle", v.muscle, 1, "kg"]] as [string, number | undefined, number, string][])
    .filter(([, value]) => value != null);
  const type = bodyType(t, v, prof), fat = segments(t, p, "fat"), muscle = segments(t, p, "muscle");
  return html`<div class="report">
    <div class="rcard summary">
      ${v.score != null ? html`<div class="big num">${Number(v.score).toFixed(0)}${R.points ? html`<small>${R.points}</small>` : nothing}</div>` : nothing}
      <div class="text"><div class="muted small">${[v.score != null ? R.score : "", who].filter(Boolean).join(" · ")}</div>
        <div>${flagged.length ? R.attention(flagged.join(zh ? "、" : ", ")) : R.allGood}</div>
        <div class="muted small">${R.disclaimer}</div></div>
    </div>
    <div class="rcard"><h4>${R.ranges}</h4><div class="ranges">${specs.map((spec) => rangeBar(t, spec))}</div></div>
    ${type || facts.length ? html`<div class="rgrid">
      ${type ? html`<div class="rcard"><h4>${R.bodyType}</h4>${type}</div>` : nothing}
      ${facts.length ? html`<div class="rcard"><h4>${R.assessment}</h4><dl class="facts">${facts.map(([k, value, digits, unit]) =>
        html`<dt>${R.facts[k]}</dt><dd class="num">${Number(value).toFixed(digits)} ${unit}</dd>`)}</dl></div>` : nothing}
    </div>` : nothing}
    ${fat || muscle ? html`<div class="rgrid">${fat || nothing}${muscle || nothing}</div>` : nothing}
    ${controls(t, p)}
    <div class="note">${R.note}</div>
  </div>`;
}
