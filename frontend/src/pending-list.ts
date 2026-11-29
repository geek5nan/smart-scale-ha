import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { repeat } from "lit/directives/repeat.js";
import { fmt, icon, initial } from "./format";
import type { Ctx } from "./context";
import type { IdentityChoice, Weighing } from "./types";
import { shared } from "./styles";
import { noteBadge } from "./widgets";

const PENDING_SHOWN = 5;
const SUGGEST_KG = 5; // only point at a member whose recent weight is this close

/**
 * What needs someone to act: weighings nobody could be matched to (one click gives each to a member or ignores
 * it), and scale identities no member is linked to (one click opens that member's profile with the identity
 * selected, so every weighing of that identity follows once saved).
 */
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

  /** Recognised but unlinked scale identities, each with its latest weighing and how many it has. */
  private unlinked() {
    const groups = new Map<string, { latest: Weighing; count: number }>();
    for (const r of this.ctx.data.measurements) {
      if (this.ctx.owner(r) || r.pending || r.ignored || !r.ms3001_identity) continue;
      const g = groups.get(r.ms3001_identity);
      groups.set(r.ms3001_identity, { latest: r, count: (g?.count || 0) + 1 });
    }
    return [...groups.entries()].reverse();
  }

  private identities(latest: Record<string, number>) {
    const ctx = this.ctx, t = ctx.t, people = Object.entries(ctx.people());
    const groups = ctx.admin ? this.unlinked() : [];
    if (!groups.length) return nothing;
    return html`<div class="card pending">
      <div class="pending-head">${icon("account")}<div>
        <b>${t.unlinkedTitle(groups.length)}</b><span class="muted small">${t.unlinkedHint}</span></div></div>
      ${groups.map(([identity, { latest: r, count }]) => {
        const choice: IdentityChoice = { provider: "xiaomi_mi_fitness", identity, name: r.person_name || "" };
        const best = people.map(([pid]) => ({ pid, d: latest[pid] != null ? Math.abs(latest[pid] - r.weight_kg) : Infinity }))
          .sort((a, b) => a.d - b.d)[0];
        return html`<div class="pending-item">
          <div class="what"><div class="identity">${ctx.xiaomiName(identity, r.person_name || "")}</div>
            <div class="muted small">${t.unlinkedLatest(count, ctx.when(r.measured_at), fmt("weight", r.weight_kg))}</div></div>
          <div class="chips">
            ${people.map(([pid, name]) => html`<button class="chip ${best && best.pid === pid && best.d <= SUGGEST_KG ? "suggested" : ""}"
                @click=${() => ctx.actions.openForm(pid, r.id, choice)}><span class="avatar sm">${initial(name)}</span>${name}</button>`)}
            <button class="chip" @click=${() => ctx.actions.openForm(null, r.id, choice)}>${icon("plus")}${t.add}</button>
          </div>
        </div>`;
      })}
    </div>`;
  }

  protected override render() {
    const ctx = this.ctx, t = ctx.t;
    const pending = ctx.data.measurements.filter((r) => r.pending && !r.ignored).reverse();
    const people = Object.entries(ctx.people());
    if (!people.length) return nothing;
    const latest = ctx.latestWeights();
    if (!pending.length) return this.identities(latest);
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
    </div>${this.identities(latest)}`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-pending-list": PendingList } }
