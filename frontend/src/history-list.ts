import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { repeat } from "lit/directives/repeat.js";
import { fmt, icon, initial } from "./format";
import type { Ctx } from "./context";
import { shared } from "./styles";
import { noteBadge } from "./widgets";

const PAGE = 20, MORE = 30;

/** Every weighing, newest first, filtered by member or "to confirm". */
@customElement("ss-history-list")
export class HistoryList extends LitElement {
  static override styles = [shared, css`:host { display:block; }`];

  @property({ attribute: false }) accessor ctx!: Ctx;
  @state() accessor filter = "all";   // "all", "pending" or a member id
  @state() accessor shown = PAGE;

  private choose(filter: string) { this.filter = filter; this.shown = PAGE; }

  protected override render() {
    const ctx = this.ctx, t = ctx.t, all = ctx.data.measurements;
    if (!all.length) return html`<div class="empty muted">${t.noHistory}</div>`;
    const people = ctx.people();
    const filter = this.filter === "all" || this.filter === "pending" || people[this.filter] ? this.filter : "all";
    const rows = all.filter((r) => filter === "all" || (filter === "pending" ? r.pending && !r.ignored : ctx.owner(r) === filter)).slice().reverse();
    const filters: [string, string][] = [["all", t.all], ...Object.entries(people),
      ...(all.some((r) => r.pending && !r.ignored) ? [["pending", t.unassigned] as [string, string]] : [])];
    return html`<div class="section-head"><h2>${t.history}</h2></div>
      ${filters.length > 1 ? html`<div class="filters" role="group">${filters.map(([value, label]) =>
        html`<button class="filter" aria-pressed=${String(filter === value)} @click=${() => this.choose(value)}>${label}</button>`)}</div>` : nothing}
      <div class="card rows">
        ${rows.length ? html`<div class="row head muted small" aria-hidden="true"><span class="c-when">${t.colWhen}</span>
          <span class="c-owner">${t.colOwner}</span><span class="c-source">${t.colScale}</span><span class="c-weight right">${t.metrics.weight}</span>
          <span class="c-fat right">${t.metrics.body_fat}</span><span class="c-note"></span><span class="c-more"></span></div>` : nothing}
        ${rows.length ? repeat(rows.slice(0, this.shown), (r) => r.id, (r) => {
          const pid = ctx.owner(r), identity = r.ms3001_identity;
          const recognised = !pid && !r.pending && identity ? ctx.xiaomiName(identity, r.person_name || "") : "";
          const ownerName = pid ? people[pid] : recognised || t.unassigned;
          // The whole row opens the details; the owner and link buttons keep their own action.
          return html`<div class="row" @click=${(ev: Event) => { if (!(ev.target as Element).closest("button")) ctx.actions.openDetails(r.id); }}>
            <span class="c-when num">${ctx.when(r.measured_at)}</span>
            <span class="c-owner"><button class="owner" title=${ownerName} @click=${() => ctx.actions.openPicker(r.id)}>
              ${pid ? html`<span class="avatar sm">${initial(people[pid])}</span><span>${people[pid]}</span>`
                : recognised ? html`<span class="avatar sm ghost">${initial(recognised)}</span><span class="muted">${recognised}</span>`
                : html`<span class="avatar sm ghost">?</span><span class="muted">${t.unassigned}</span>`}
            </button>
              ${recognised ? html`<span class="badge warn">${t.unlinked}</span>` : nothing}
              ${pid && ctx.admin && identity && !ctx.member(pid)?.identity_links?.xiaomi_mi_fitness
                ? html`<button class="btn text" @click=${() => ctx.actions.openForm(pid, r.id,
                    { provider: "xiaomi_mi_fitness", identity, name: r.person_name || "" })}>${t.linkXiaomiMember}</button>` : nothing}
            </span>
            <span class="c-source"><span class="badge">${ctx.sourceLabel(r)}</span></span>
            <span class="c-weight num right">${fmt("weight", r.weight_kg)}</span>
            <span class="c-fat num right">${r.metrics.body_fat != null ? html`<span class="lbl">${t.metrics.body_fat} </span>${fmt("body_fat", r.metrics.body_fat)}` : ""}</span>
            <span class="c-note">${noteBadge(t, r)}</span>
            <span class="c-more"><button class="iconbtn" aria-label=${t.showDetails} title=${t.showDetails}
              @click=${() => ctx.actions.openDetails(r.id)}>${icon("info")}</button></span>
          </div>`;
        }) : html`<div class="empty muted">${t.noHistory}</div>`}
        ${rows.length > this.shown ? html`<div class="more"><button class="btn text" @click=${() => (this.shown += MORE)}>${t.more}</button></div>` : nothing}
      </div>`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-history-list": HistoryList } }
