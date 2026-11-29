import { css, html, nothing } from "lit";
import { customElement, property } from "lit/decorators.js";
import { fmt, icon, initial } from "./format";
import { shared } from "./styles";
import type { IdentityChoice, Weighing } from "./types";
import { ModalDialog } from "./widgets";

/**
 * "This weighing belongs to". A weighing is in one of three states, and the picker acts on that state:
 * - it belongs to a member: choosing someone else moves this weighing only;
 * - unconfirmed (no member, nothing recognised): choosing someone assigns this weighing only;
 * - the scale recognised one of its own people that no member is linked to: choosing someone opens that
 *   member's profile with the identity selected, so saving links it and every weighing of that identity follows.
 */
@customElement("ss-picker-dialog")
export class PickerDialog extends ModalDialog {
  static override styles = [shared, css`:host { display:contents; }`];

  @property() accessor weighingId = "";

  private pick(personId: string, current: string | null) {
    this.close();
    if (personId !== current) this.ctx.actions.assign(this.weighingId, personId || null);
  }

  /** The scale identity to link instead of assigning, when the weighing is recognised but not linked. */
  private unlinkedIdentity(record: Weighing): IdentityChoice | null {
    if (!this.ctx.admin || this.ctx.owner(record) || record.pending || !record.ms3001_identity) return null;
    return { provider: "xiaomi_mi_fitness", identity: record.ms3001_identity, name: record.person_name || "" };
  }

  protected body() {
    const ctx = this.ctx, t = ctx.t, record = ctx.data.measurements.find((r) => r.id === this.weighingId);
    if (!record) return nothing;
    const link = this.unlinkedIdentity(record);
    // Nothing is ticked for a recognised but unlinked weighing: it is neither a member's nor unconfirmed.
    const current = ctx.owner(record) || (record.pending ? "" : null), latest = ctx.latestWeights();
    const distance = (pid: string) => latest[pid] == null ? Infinity : Math.abs(latest[pid] - record.weight_kg);
    const people = Object.entries(ctx.people()).sort(([a], [b]) => distance(a) - distance(b));
    const choose = (pid: string) => (link ? ctx.actions.openForm(pid, this.weighingId, link) : this.pick(pid, current));
    const option = (pid: string, name: string, sub = "") => html`<button class="pick" aria-current=${String(pid === current)}
        @click=${() => choose(pid)}>
        ${pid ? html`<span class="avatar">${initial(name)}</span>` : html`<span class="avatar ghost">${icon("account")}</span>`}
        <span class="who">${name}${sub ? html`<div class="muted small">${sub}</div>` : nothing}</span>${pid === current ? icon("check") : nothing}</button>`;
    const hint = link ? t.linkScope(ctx.unlinkedGroups.get(link.identity)?.count ?? 1) : record.ms3001_identity ? t.singleAssignmentHint : "";
    return html`<div class="dlg">
      <div><h3 id="dialog-title">${link ? t.linkGroup : t.reassign}</h3><p class="small">${ctx.when(record.measured_at)} · ${fmt("weight", record.weight_kg)}</p></div>
      ${hint ? html`<p class="muted small">${hint}</p>` : nothing}
      <div class="picker">
        ${people.map(([pid, name], index) => option(pid, name, latest[pid] != null
          ? [fmt("weight", latest[pid]), index === 0 && distance(pid) <= 5 ? t.closest : ""].filter(Boolean).join(" · ") : ""))}
        ${link ? nothing : option("", t.unassigned)}
        ${ctx.admin ? html`<button class="pick" @click=${() => ctx.actions.openForm(null, this.weighingId, link || undefined)}>
          <span class="avatar ghost">${icon("plus")}</span><span class="who">${t.add}</span></button>` : nothing}
      </div>
      <div class="dlg-actions"><button class="btn text" @click=${() => this.close()}>${t.cancel}</button></div>
    </div>`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-picker-dialog": PickerDialog } }
