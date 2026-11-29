import { css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { PARAMS, fmt, icon } from "./format";
import { report } from "./report";
import { shared } from "./styles";
import type { Details, Weighing } from "./types";
import { ModalDialog } from "./widgets";

const IMPEDANCE_PAIRS = ["12", "13", "14", "23", "24", "34"];
/** Parameters that judge or advise rather than measure; they assume a profile, so an unclaimed weighing leaves them out. */
const JUDGEMENTS = /^(body_score|score_standard_type|body_age|recommended_calories_intake|standard_weight(_v2)?|body_shape|somatotype)$|_(control|level|balance)$/;
/** Scale parameters that Main figures already shows under another name. */
const SHOWN_AS: Record<string, string> = { weight: "weight", bmi: "bmi", body_fat_rate: "body_fat", fat_mass: "fat_mass",
  moisture_rate: "body_water", basal_metabolism: "basal_metabolism", muscle_mass: "muscle_mass", visceral_fat: "visceral_fat",
  bpm: "heart_rate", bone_mass: "bone_mass" };
const FIGURES = ["weight", "bmi", "body_fat", "fat_mass", "lean_mass", "body_water", "basal_metabolism",
  "muscle_mass", "visceral_fat", "heart_rate", "bone_mass"];

/** One weighing: a visual report when there is body composition, and every value the scale reported. */
@customElement("ss-details-dialog")
export class DetailsDialog extends ModalDialog {
  static override styles = [shared, css`:host { display:contents; }
    .dialog-head { display:flex; align-items:flex-start; gap:8px; }
    .dialog-head > div { flex:1; min-width:0; }
    .dialog-head .iconbtn { margin:-6px -10px 0 0; }
    .claim { display:flex; align-items:center; gap:16px; flex-wrap:wrap; padding:14px 16px; margin-bottom:8px; border-radius:14px; border:1px solid var(--line); }
    .claim p { flex:1 1 260px; margin:0; line-height:1.5; }`];

  @property() accessor weighingId = "";
  @state() accessor details: Details | null = null;
  @state() accessor tab: "report" | "data" = "report";

  protected override wide = true;

  protected override firstUpdated() {
    super.firstUpdated();
    this.load();
  }

  private async load() {
    try {
      const reply = await this.ctx.actions.call<{ details?: Details }>("get_measurement", { measurement_id: this.weighingId }, true);
      this.details = reply?.details || {};
    } catch (err) {
      this.ctx.actions.toast((err as Error).message || String(err));
      this.details = {};
    }
  }

  /** Impedance, quality and recognition for a weighing Home Assistant stored itself (e.g. the AFU). */
  private storedFacts(r: Weighing, d: Details) {
    const t = this.ctx.t.d, rows: [string, string][] = [];
    if (d.impedance?.length) rows.push([t.impedance, t.lowHigh(d.impedance[0], d.impedance[1])]);
    if (d.quality) rows.push([t.quality, t.q[d.quality] || d.quality]);
    if (d.match) rows.push([t.match, `${t.m[d.match.reason] || d.match.reason}${d.match.distance_kg != null ? " · " + t.distance(d.match.distance_kg) : ""}`]);
    if (d.profile_written) rows.push([t.profile, t.p[d.profile_written] || d.profile_written]);
    if (d.battery != null) rows.push([t.battery, `${d.battery} %`]);
    if (r.metrics.method) rows.push([t.method, t.segal]);
    return html`<section><h4>${this.ctx.t.measuredData}</h4>
      <dl class="facts">${rows.map(([k, v]) => html`<dt>${k}</dt><dd class="num">${v}</dd>`)}</dl></section>`;
  }

  /** Every parameter a scale report carried, in a fixed order, and its raw impedance. */
  private reportFacts(r: Weighing, d: Details, claimed: boolean) {
    const t = this.ctx.t, params = d.parameters || {}, order = Object.keys(PARAMS);
    const rank = (k: string) => (order.indexOf(k) < 0 ? 999 : order.indexOf(k));
    // A figure Home Assistant recalculated for a member differs from the scale's own, and then both are worth showing.
    const shown = (k: string) => SHOWN_AS[k] != null && r.metrics[SHOWN_AS[k]] != null
      && Math.abs(Number(r.metrics[SHOWN_AS[k]]) - Number(params[k])) < 0.05;
    const keys = Object.keys(params).filter((k) => !/^[lh]fz\d\d$/.test(k) && (claimed || !JUDGEMENTS.test(k)) && !shown(k)).sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
    const value = (key: string, v: number) => { const spec = PARAMS[key]; return spec ? `${Number(v).toFixed(spec[1])}${spec[0] ? " " + spec[0] : ""}` : String(v); };
    const facts: [string, string][] = [[t.d.method, d.report_source === "v432" ? t.d.v432 : t.d.ms3001]];
    if (d.report_source) facts.push([t.d.reportSource, t.d.sources[d.report_source] || d.report_source]);
    const impedance = IMPEDANCE_PAIRS.filter((pair) => params[`lfz${pair}`] != null || params[`hfz${pair}`] != null);
    return html`<section><h4>${t.measuredData}</h4><dl class="facts">${facts.map(([k, v]) => html`<dt>${k}</dt><dd>${v}</dd>`)}</dl></section>
      ${keys.length ? html`<section><h4>${t.allParams}</h4><div class="params">${keys.map((k) =>
        html`<div><span>${t.params[k] || k}</span><span class="num">${value(k, params[k])}</span></div>`)}</div></section>` : nothing}
      ${impedance.length ? html`<section><h4>${t.impedanceRaw}</h4><div class="params">${impedance.map((pair) =>
        html`<div><span>Z${pair}</span><span class="num">${params[`lfz${pair}`] ?? "–"} / ${params[`hfz${pair}`] ?? "–"}</span></div>`)}</div></section>` : nothing}`;
  }

  protected body() {
    const ctx = this.ctx, t = ctx.t, r = ctx.data.measurements.find((m) => m.id === this.weighingId);
    if (!r) return nothing;
    const who = ctx.owner(r) ? ctx.people()[r.person as string] : r.pending ? t.unassigned : `${ctx.xiaomiName(r.ms3001_identity, r.person_name || "")} · ${t.unlinked}`;
    const head = html`<div class="dialog-head"><div><h3 id="dialog-title">${t.details}</h3>
        <p class="small">${[ctx.when(r.measured_at), ctx.sourceLabel(r), who].filter(Boolean).join(" · ")}</p></div>
      <button class="iconbtn" aria-label=${t.close} title=${t.close} @click=${() => this.close()}>${icon("close")}</button></div>`;
    const close = html`<div class="dlg-actions"><button class="btn text" @click=${() => this.close()}>${t.close}</button></div>`;
    if (!this.details) return html`<div class="dlg">${head}<div class="skeleton" style="height:160px"></div>${close}</div>`;
    const d = this.details, figures = FIGURES.filter((k) => r.metrics[k] != null), claimed = !!ctx.owner(r);
    const visual = report(ctx, r, d), tab = visual ? this.tab : "data";
    const claim = claimed ? nothing : html`<div class="claim"><p>${t.rep.claimFirst}</p>
      <button class="btn tonal" @click=${() => ctx.actions.openPicker(r.id)}>${t.rep.chooseOwner}</button></div>`;
    const data = html`${claim}<section><h4>${t.mainFigures}</h4>${figures.length > 1
        ? html`<div class="tiles">${figures.map((k) => html`<div class="tile"><div class="label">${t.metrics[k]}</div><div class="value num">${fmt(k, r.metrics[k])}</div></div>`)}</div>`
        : html`<p>${t.noFigures} · ${fmt("weight", r.weight_kg)}</p>`}</section>
      ${r.stored ? this.storedFacts(r, d) : this.reportFacts(r, d, claimed)}`;
    return html`<div class="dlg">${head}
      ${visual ? html`<div class="seg tabs" role="tablist">
        <button aria-pressed=${String(tab === "report")} @click=${() => (this.tab = "report")}>${t.rep.tabReport}</button>
        <button aria-pressed=${String(tab === "data")} @click=${() => (this.tab = "data")}>${t.rep.tabData}</button></div>` : nothing}
      <div class="pane">${tab === "report" ? visual : data}</div>
      ${close}</div>`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-details-dialog": DetailsDialog } }
