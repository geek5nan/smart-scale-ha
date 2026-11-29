import { css, html } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { shared } from "./styles";
import { ModalDialog } from "./widgets";

/** "Remove <name>?" for a household member; Cancel goes back to their form. */
@customElement("ss-confirm-dialog")
export class ConfirmDialog extends ModalDialog {
  static override styles = [shared, css`:host { display:contents; }`];

  @property() accessor memberId = "";
  @state() accessor busy = false;

  private async confirmRemove() {
    this.busy = true;
    try { await this.ctx.actions.removeMember(this.memberId); } finally { this.busy = false; }
  }

  protected body() {
    const t = this.ctx.t, name = this.ctx.people()[this.memberId] || "";
    return html`<div class="dlg"><h3 id="dialog-title">${t.confirmTitle(name)}</h3><p>${t.confirmBody}</p>
      <div class="dlg-actions">
        <button class="btn text" @click=${() => this.ctx.actions.openForm(this.memberId)}>${t.cancel}</button>
        <button class="btn filled ${this.busy ? "busy" : ""}" autofocus @click=${() => this.confirmRemove()}>${t.remove}</button>
      </div></div>`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-confirm-dialog": ConfirmDialog } }
