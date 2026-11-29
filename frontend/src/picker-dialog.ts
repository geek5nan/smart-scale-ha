import { css, html, nothing } from "lit";
import { customElement, property } from "lit/decorators.js";
import { fmt, icon, initial } from "./format";
import { shared } from "./styles";
import { ModalDialog } from "./widgets";

/** "This weighing belongs to": any member, or back to "to confirm". */
@customElement("ss-picker-dialog")
export class PickerDialog extends ModalDialog {
  static override styles = [shared, css`:host { display:contents; }`];

  @property() accessor weighingId = "";

  private pick(personId: string, current: string) {
    this.close();
    if (personId !== current) this.ctx.actions.assign(this.weighingId, personId || null);
  }

  protected body() {
    const ctx = this.ctx, t = ctx.t, record = ctx.data.measurements.find((r) => r.id === this.weighingId);
    if (!record) return nothing;
    const current = ctx.owner(record) || "", latest = ctx.latestWeights();
    const option = (pid: string, name: string, sub = "") => html`<button class="pick" aria-current=${String(pid === current)}
        @click=${() => this.pick(pid, current)}>
        ${pid ? html`<span class="avatar">${initial(name)}</span>` : html`<span class="avatar ghost">${icon("account")}</span>`}
        <span class="who">${name}${sub ? html`<div class="muted small">${sub}</div>` : nothing}</span>${pid === current ? icon("check") : nothing}</button>`;
    return html`<div class="dlg">
      <div><h3 id="dialog-title">${t.reassign}</h3><p class="small">${ctx.when(record.measured_at)} · ${fmt("weight", record.weight_kg)}</p></div>
      ${record.ms3001_identity ? html`<p class="muted small">${t.singleAssignmentHint}</p>` : nothing}
      <div class="picker">
        ${Object.entries(ctx.people()).map(([pid, name]) => option(pid, name, latest[pid] != null ? fmt("weight", latest[pid]) : ""))}
        ${ctx.admin ? html`<button class="pick" @click=${() => ctx.actions.openForm(null, this.weighingId)}>${icon("plus")}${t.add}</button>` : nothing}
        ${option("", t.unassigned)}
      </div>
      <div class="dlg-actions"><button class="btn text" @click=${() => this.close()}>${t.cancel}</button></div>
    </div>`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-picker-dialog": PickerDialog } }
