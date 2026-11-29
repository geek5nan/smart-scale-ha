import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { repeat } from "lit/directives/repeat.js";
import { fmt, icon, initial } from "./format";
import type { Ctx } from "./context";
import { shared } from "./styles";
import { noteBadge } from "./widgets";

const PENDING_SHOWN = 5;
const SUGGEST_KG = 5; // only point at a member whose recent weight is this close

/** Weighings nobody could be matched to: one click gives each to a member or ignores it. */
@customElement("ss-pending-list")
export class PendingList extends LitElement {
  static override styles = [shared, css`:host { display:block; }`];

  @property({ attribute: false }) accessor ctx!: Ctx;
  @state() accessor expanded = false;
  @state() accessor busy = "";   // "<weighing id>:<person or 'ignore'>" while that click is in flight

  private async run(key: string, action: () => Promise<void>) {
    this.busy = key;
    try { await action(); } finally { this.busy = ""; }
  }

  protected override render() {
    const ctx = this.ctx, t = ctx.t;
    const pending = ctx.data.measurements.filter((r) => r.pending && !r.ignored).reverse();
    const people = Object.entries(ctx.people());
    if (!pending.length || !people.length) return nothing;
    const latest = ctx.latestWeights();
    const shown = pending.slice(0, this.expanded ? pending.length : PENDING_SHOWN);
    return html`<div class="card pending">
      <div class="pending-head">${icon("alert")}<div>
        <b>${(pending.length === 1 ? t.pendingOne : t.pending)(pending.length)}</b><span class="muted small">${t.pendingHint}</span></div></div>
      ${repeat(shown, (r) => r.id, (r) => {
        const ranked = people.map(([pid, name]) => ({ pid, name, d: latest[pid] != null ? Math.abs(latest[pid] - r.weight_kg) : Infinity }))
          .sort((a, b) => a.d - b.d);
        const best = ranked[0] && ranked[0].d <= SUGGEST_KG ? ranked[0].pid : null;
        const reason = r.match && t.reasons[r.match.reason];
        return html`<div class="pending-item">
          <div class="what"><div class="kg num">${fmt("weight", r.weight_kg)}</div>
            <div class="muted small"><span class="badge">${ctx.sourceLabel(r)}</span> ${ctx.when(r.measured_at)}${reason ? ` · ${reason}` : ""} ${noteBadge(t, r)}</div></div>
          <div class="chips">
            ${ranked.map(({ pid, name, d }) => html`<button class="chip ${pid === best ? "suggested" : ""} ${this.busy === `${r.id}:${pid}` ? "busy" : ""}"
                title=${d < Infinity ? t.diff(d.toFixed(1)) : ""} @click=${() => this.run(`${r.id}:${pid}`, () => ctx.actions.assign(r.id, pid))}>
                <span class="avatar sm">${initial(name)}</span>${name}${pid === best ? html`<span class="hint">${t.closest}</span>` : nothing}</button>`)}
            <button class="chip ignore ${this.busy === `${r.id}:ignore` ? "busy" : ""}" title=${t.ignoredToast}
              @click=${() => this.run(`${r.id}:ignore`, () => ctx.actions.ignore(r.id, true))}>${icon("close")}${t.ignore}</button>
          </div>
        </div>`;
      })}
      ${pending.length > PENDING_SHOWN ? html`<div class="more"><button class="btn text" @click=${() => (this.expanded = !this.expanded)}>
        ${this.expanded ? t.pendingLess : t.pendingMore(pending.length - PENDING_SHOWN)}</button></div>` : nothing}
    </div>`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-pending-list": PendingList } }
