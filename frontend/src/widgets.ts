import { LitElement, html, nothing } from "lit";
import { property, query } from "lit/decorators.js";
import type { Ctx } from "./context";
import type { Texts, Weighing } from "./types";

/** "Ignored", "Impedance suspicious" or "Weight only" next to a weighing. */
export function noteBadge(t: Texts, r: Weighing) {
  if (r.ignored) return html`<span class="badge">${t.ignored}</span>`;
  if (r.quality === "suspicious") return html`<span class="badge warn">${t.suspicious}</span>`;
  if (r.quality === "missing") return html`<span class="badge">${t.weightOnly}</span>`;
  return nothing;
}

/**
 * A modal built on the native <dialog>: it opens when it is first rendered, and closing it
 * (Escape, the backdrop, or a button) tells the panel, which then removes it.
 */
export abstract class ModalDialog extends LitElement {
  @property({ attribute: false }) accessor ctx!: Ctx;
  /** Which dialog this is to the panel: a late close of a replaced dialog must not close its successor. */
  @property({ type: Number }) accessor token = 0;
  @query("dialog") accessor dialog!: HTMLDialogElement;

  protected wide = false;

  protected abstract body(): unknown;

  protected override firstUpdated() {
    this.dialog.showModal();
    // Focus the marked field, else the dialog itself so no option looks pre-selected.
    (this.dialog.querySelector<HTMLElement>("[autofocus]") || this.dialog).focus();
  }

  close() { this.dialog?.close(); }

  protected override render() {
    return html`<dialog aria-labelledby="dialog-title" tabindex="-1" class=${this.wide ? "wide" : ""}
        @close=${() => this.ctx.actions.closeDialog(this.token)}
        @click=${(ev: Event) => { if (ev.target === this.dialog) this.close(); }}>${this.body()}</dialog>`;
  }
}
