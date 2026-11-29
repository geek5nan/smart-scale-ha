import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { repeat } from "lit/directives/repeat.js";
import { fmt, icon } from "./format";
import type { Ctx } from "./context";

import { shared } from "./styles";
import { noteBadge } from "./widgets";

const PENDING_SHOWN = 5;
@customElement("ss-pending-list")
export class PendingList extends LitElement {
  static override styles = [shared, css`:host { display:block; }`];

  @property({ attribute: false }) accessor ctx!: Ctx;
  @state() accessor shown = PENDING_SHOWN;
  @state() accessor busy = "";   // "<weighing id>:<person or 'ignore'>" while that click is in flight

  private async run(key: string, action: () => Promise<void>) {
    this.busy = key;
    try { await action(); } finally { this.busy = ""; }
  }

  private async setReminder(identity: string, dismissed: boolean) {
    await this.run(identity, async () => {
      try {
        await this.ctx.actions.call("dismiss_identity", { identity, dismissed });
        await this.ctx.actions.load();
      } catch (err) {
        this.ctx.actions.toast((err as Error).message || String(err));
      }
    });
  }

  private dismissed() {
    const { data, admin, t } = this.ctx;
    if (!admin || !data.dismissed_identities?.length) return nothing;
    return html`<details><summary>${t.dismissedReminders(data.dismissed_identities.length)}</summary>
      ${data.dismissed_identities.map(identity => {
        const record = data.measurements.find(r => r.ms3001_identity === identity);
        const [account, member] = identity.split(":");
        const fallback = member === "0" ? t.identityOwner(account.slice(-4)) : t.identityMember((member || identity).slice(-4));
        return html`<div class="pending-item"><span>${this.ctx.xiaomiName(identity, record?.person_name || fallback)}</span>
          <button class="btn text" ?disabled=${!!this.busy} @click=${() => this.setReminder(identity,false)}>${t.restoreReminder}</button></div>`;
      })}</details>`;
  }

  private identities() {
    const ctx = this.ctx, t = ctx.t;
    const groups = [...ctx.unlinkedGroups.entries()].reverse();
    if (!groups.length) return nothing;
    return html`<div class="card pending">
      <div class="pending-head">${icon("account")}<div>
        <b>${t.unlinkedTitle(groups.length)}</b><span class="muted small">${t.unlinkedHint}</span></div></div>
      ${groups.map(([identity, { latest: r, count }]) => {
        return html`<div class="pending-item">
          <div class="what"><div class="identity">${ctx.xiaomiName(identity, r.person_name || "")}</div>
            <div class="muted small">${t.unlinkedLatest(count, ctx.when(r.measured_at), fmt("weight", r.weight_kg))}</div></div>
          <div class="chips">
            <button class="btn tonal" @click=${() => ctx.actions.openPicker(r.id)}>${t.linkGroup}</button>
            <button class="btn text" ?disabled=${!!this.busy} @click=${() => this.setReminder(identity,true)}>${t.dismissReminder}</button>
          </div>
        </div>`;
      })}
    </div>`;
  }

  protected override render() {
    const ctx = this.ctx, t = ctx.t;
    const pending = ctx.pendingWeighings;
    if (!pending.length) return html`${this.identities()}${this.dismissed()}`;
    const shown = pending.slice(0, this.shown);
    return html`${this.identities()}<div class="card pending">
      <div class="pending-head">${icon("alert")}<div>
        <b>${(pending.length === 1 ? t.pendingOne : t.pending)(pending.length)}</b><span class="muted small">${t.pendingHint}</span></div></div>
      ${repeat(shown, (r) => r.id, (r) => {
        const reason = r.match && t.reasons[r.match.reason];
        return html`<div class="pending-item">
          <div class="what"><div class="kg num">${fmt("weight", r.weight_kg)}</div>
            <div class="muted small"><span class="badge">${ctx.sourceLabel(r)}</span> ${ctx.when(r.measured_at)}${reason ? ` · ${reason}` : ""} ${noteBadge(t, r)}</div></div>
          <div class="chips">
            <button class="btn tonal" aria-label=${t.assignAt(ctx.when(r.measured_at), fmt("weight", r.weight_kg))}
              @click=${() => ctx.actions.openPicker(r.id)}>${t.assignOne}</button>
            <button class="chip ignore ${this.busy === `${r.id}:ignore` ? "busy" : ""}" title=${t.ignoredToast}
              @click=${() => this.run(`${r.id}:ignore`, () => ctx.actions.ignore(r.id, true))}>${icon("close")}${t.ignore}</button>
          </div>
        </div>`;
      })}
      ${pending.length > this.shown ? html`<div class="more"><button class="btn text" @click=${() => (this.shown += 10)}>
        ${t.pendingMore(Math.min(10, pending.length - this.shown))}</button></div>` : nothing}
    </div>${this.dismissed()}`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-pending-list": PendingList } }
