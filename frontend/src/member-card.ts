import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { UNITS, fmt, icon, initial, num } from "./format";
import type { Ctx } from "./context";
import { shared } from "./styles";
import "./trend-chart";
import type { Weighing } from "./types";

const TILES = ["bmi", "fat_mass", "lean_mass", "body_water", "basal_metabolism"];
const EXTRA_TILES = ["muscle_mass", "visceral_fat", "heart_rate"]; // only scales that report them (Xiaomi 8-electrode)
const RANGES = [30, 90, 0];

/** One household member: latest figures, change since last time, and a trend. */
@customElement("ss-member-card")
export class MemberCard extends LitElement {
  static override styles = [shared, css`:host { display:block; } .member { height:100%; }`];

  @property({ attribute: false }) accessor ctx!: Ctx;
  @property() accessor personId = "";
  @state() accessor metric = "weight";
  @state() accessor range = 90;

  private delta(rows: Weighing[], key: string): string {
    const values = rows.map((r) => r.metrics[key]).filter((v): v is number => v != null);
    if (values.length < 2) return "";
    const d = values[values.length - 1] - values[values.length - 2];
    const text = Math.abs(d) < 0.05 ? "±0" : `${d > 0 ? "↑" : "↓"} ${num(key, Math.abs(d))}`;
    return `${this.ctx.t.sinceLast} ${text}${UNITS[key] && text !== "±0" ? " " + UNITS[key] : ""}`;
  }

  protected override render() {
    const ctx = this.ctx, t = ctx.t, pid = this.personId;
    const name = ctx.people()[pid], member = ctx.member(pid) || ({} as Record<string, never>);
    const rows = ctx.weighingsOf(pid), last = rows[rows.length - 1], values = last ? last.metrics : {};
    const years = ctx.age(member as never);
    const facts = [member.male ? t.male : t.female, years != null ? t.age(years) : null,
      member.height_cm ? `${member.height_cm} cm` : null].filter(Boolean).join(" · ");
    const hero = (key: string) => html`<div class="hero"><div class="label">${t.metrics[key]}</div>
      <div class="value num">${num(key, values[key])}${values[key] != null && UNITS[key] ? html`<span class="unit">${UNITS[key]}</span>` : nothing}</div>
      <div class="delta">${this.delta(rows, key) || " "}</div></div>`;
    return html`<div class="card member">
      <div class="member-head"><span class="avatar">${initial(name)}</span>
        <div class="who"><div class="name">${name}</div>
          <div class="muted small">${facts}${last ? ` · ${ctx.when(last.measured_at)}` : ""}</div></div>
        ${ctx.admin ? html`<button class="iconbtn" aria-label=${t.edit} @click=${() => ctx.actions.openForm(pid)}>${icon("pencil")}</button>` : nothing}
      </div>
      ${last ? html`
        <div class="heroes">${hero("weight")}${hero("body_fat")}</div>
        <div class="tiles">${TILES.concat(EXTRA_TILES.filter((k) => values[k] != null)).map((k) =>
          html`<div class="tile"><div class="label">${t.metrics[k]}</div><div class="value num">${fmt(k, values[k])}</div></div>`)}</div>
        <div>
          <div class="chart-bar">
            <div class="seg" role="group">${["weight", "body_fat"].map((k) =>
              html`<button aria-pressed=${String(this.metric === k)} @click=${() => (this.metric = k)}>${t.metrics[k]}</button>`)}</div>
            <div class="seg quiet" role="group">${RANGES.map((d) =>
              html`<button aria-pressed=${String(this.range === d)} @click=${() => (this.range = d)}>${d ? t.days(d) : t.all}</button>`)}</div>
          </div>
          <ss-trend-chart .ctx=${ctx} .weighings=${rows} metric=${this.metric} range=${this.range} gradient=${`g-${pid}`}></ss-trend-chart>
        </div>`
      : html`<div class="chart-empty">${t.nobody}</div>`}
    </div>`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-member-card": MemberCard } }
