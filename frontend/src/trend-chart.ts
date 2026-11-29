import { LitElement, css, html, nothing, svg } from "lit";
import { customElement, property, query, state } from "lit/decorators.js";
import { DAY, fmt, num } from "./format";
import type { Ctx } from "./context";
import { shared } from "./styles";
import type { Weighing } from "./types";

const MIN_SPAN: Record<string, number> = { weight: 1, body_fat: 1 }; // keep tiny wobbles from filling the whole chart
const W = 600, H = 140, TOP = 10, BOTTOM = 10;

interface Point { t: number; v: number; when: string; source: string; x: number; y: number }

/** One measure over time for one member; hovering or touching shows the nearest weighing. */
@customElement("ss-trend-chart")
export class TrendChart extends LitElement {
  static override styles = [shared, css`:host { display:block; }`];

  @property({ attribute: false }) accessor ctx!: Ctx;
  @property({ attribute: false }) accessor weighings: Weighing[] = [];
  @property() accessor metric = "weight";
  @property({ type: Number }) accessor range = 90;   // days; 0 is everything
  @property() accessor gradient = "g";               // a unique id for the fill gradient

  @state() accessor hover: { left: number; top: number; tipLeft: number; point: Point } | null = null;
  @query(".plot") accessor plot!: HTMLElement;
  @query(".tip") accessor tip!: HTMLElement | null;

  private points(): { points: Point[]; lo: number; hi: number } {
    const cutoff = this.range ? Date.now() - this.range * DAY : -Infinity;
    const raw = this.weighings.filter((r) => r.metrics[this.metric] != null && Date.parse(r.measured_at) >= cutoff)
      .map((r) => ({ t: Date.parse(r.measured_at), v: r.metrics[this.metric] as number, when: r.measured_at, source: this.ctx.sourceLabel(r) }));
    if (raw.length < 2) return { points: [], lo: 0, hi: 0 };
    const values = raw.map((p) => p.v), t0 = raw[0].t, t1 = raw[raw.length - 1].t;
    let lo = Math.min(...values), hi = Math.max(...values);
    const span = Math.max(hi - lo, MIN_SPAN[this.metric] || 1), mid = (hi + lo) / 2;
    lo = mid - span / 2; hi = mid + span / 2;
    const points = raw.map((p) => ({ ...p, x: ((p.t - t0) / Math.max(1, t1 - t0)) * W, y: TOP + (1 - (p.v - lo) / (hi - lo)) * (H - TOP - BOTTOM) }));
    return { points, lo, hi };
  }

  private move(ev: PointerEvent, points: Point[]) {
    const box = this.plot.getBoundingClientRect();
    const fx = ((ev.clientX - box.left) / box.width) * W;
    const point = points.reduce((a, b) => (Math.abs(b.x - fx) < Math.abs(a.x - fx) ? b : a));
    const left = (point.x / W) * box.width;
    const half = (this.tip?.offsetWidth || 0) / 2;
    this.hover = { left, top: (point.y / H) * box.height, tipLeft: Math.min(Math.max(left, half), box.width - half), point };
  }

  protected override updated() {
    // The tip's width is known only once it shows: keep it inside the plot.
    if (this.hover && this.tip) {
      const width = this.plot.getBoundingClientRect().width, half = this.tip.offsetWidth / 2;
      const tipLeft = Math.min(Math.max(this.hover.left, half), width - half);
      if (Math.abs(tipLeft - this.hover.tipLeft) > 0.5) this.hover = { ...this.hover, tipLeft };
    }
  }

  protected override render() {
    const t = this.ctx.t, { points, lo, hi } = this.points();
    if (points.length < 2) return html`<div class="chart-wrap"><div class="chart-empty">${t.trendEmpty}</div></div>`;
    const line = points.map((p, i) => `${i ? "L" : "M"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join("");
    const h = this.hover;
    return html`<div class="chart-wrap"><div class="chart" role="img" aria-label=${t.metrics[this.metric]}
        @pointermove=${(ev: PointerEvent) => this.move(ev, points)} @pointerdown=${(ev: PointerEvent) => this.move(ev, points)}
        @pointerleave=${() => (this.hover = null)} @pointercancel=${() => (this.hover = null)}>
      <div class="plot">
        <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
          ${svg`<defs><linearGradient id=${this.gradient} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stop-color="var(--primary-color)" stop-opacity=".22"></stop>
            <stop offset="1" stop-color="var(--primary-color)" stop-opacity="0"></stop></linearGradient></defs>
          <line x1="0" x2=${W} y1=${TOP} y2=${TOP} stroke="var(--divider-color)" stroke-dasharray="3 4" vector-effect="non-scaling-stroke"></line>
          <line x1="0" x2=${W} y1=${H - BOTTOM} y2=${H - BOTTOM} stroke="var(--divider-color)" stroke-dasharray="3 4" vector-effect="non-scaling-stroke"></line>
          <path d=${`${line}L${W},${H}L0,${H}Z`} fill=${`url(#${this.gradient})`}></path>
          <path d=${line} fill="none" stroke="var(--primary-color)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"></path>`}
        </svg>
        ${h ? html`<div class="cross" style="display:block;left:${h.left}px"></div>
          <div class="dot" style="display:block;left:${h.left}px;top:${h.top}px"></div>
          <div class="tip" style="display:block;left:${h.tipLeft}px"><b class="num">${fmt(this.metric, h.point.v)}</b>${this.ctx.when(h.point.when)} · ${h.point.source}</div>`
        : nothing}
      </div>
      <span class="axis num" style="top:${(TOP / H) * 100}%">${num(this.metric, hi)}</span>
      <span class="axis num" style="top:${((H - BOTTOM) / H) * 100}%">${num(this.metric, lo)}</span>
      <div class="dates"><span>${this.ctx.when(points[0].when, true)}</span><span>${this.ctx.when(points[points.length - 1].when, true)}</span></div>
    </div></div>`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-trend-chart": TrendChart } }
