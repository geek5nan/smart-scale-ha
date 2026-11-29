import {LitElement, html, nothing} from "lit";
import {customElement, property, state} from "lit/decorators.js";
import type {Ctx} from "./context";
import type {SourceInfo} from "./types";
import {shared} from "./styles";

type Status = {signed_in:boolean; account_suffix?:string; can_renew?:boolean};
@customElement("ss-account-settings")
export class AccountSettings extends LitElement {
  static override styles = shared;
  @property({attribute:false}) accessor ctx!: Ctx;
  @property({attribute:false}) accessor account!: NonNullable<SourceInfo["account_settings"]>;
  @property({attribute:false}) accessor onLogin!: () => void;
  @property({attribute:false}) accessor cloud: SourceInfo["cloud"] = undefined;
  @property() accessor scaleName = "";
  @property() accessor entryId = "";
  @state() private accessor status: Status | undefined = undefined;
  @state() private accessor confirming = false;
  @state() private accessor busy = false;
  @state() private accessor error = "";
  private request = 0;

  protected override updated(changed:Map<PropertyKey, unknown>) {
    if (changed.has("entryId") || changed.has("account") &&
        (changed.get("account") as typeof this.account | undefined)?.provider !== this.account.provider) {
      this.status = undefined;
      this.confirming = false;
      void this.updateAccount(false);
    }
  }

  private async updateAccount(logout:boolean) {
    const request = ++this.request;
    const data = {entry_id:this.entryId};
    this.busy = true;
    this.error = "";
    try {
      if (logout) await this.ctx.actions.call(this.account.logout_action, data, true);
      if (request !== this.request) return;
      const status = await this.ctx.actions.call<Status>(this.account.status_action, data, true);
      if (request !== this.request) return;
      this.status = status;
      this.confirming = false;
      if (logout) await this.ctx.actions.load();
    } catch (err) {
      if (request === this.request) this.error = (err as Error).message || this.ctx.t.settingsFallback;
    } finally {
      if (request === this.request) this.busy = false;
    }
  }

  protected override render() {
    const t = this.ctx.t, status = this.status;
    const needsLogin = this.cloud?.enabled && (this.cloud.reauth || !status?.signed_in);
    const description = !status ? nothing : needsLogin ? t.accountNeedsLogin
      : status.signed_in ? (status.account_suffix ? t.st.account(status.account_suffix) : t.st.signedIn)
      : this.cloud?.directory_saved ? t.accountLocalDirectory : t.accountSyncOff;
    return html`<strong>${t.providers[this.account.provider] || this.account.provider}</strong>
      <p role="status">${description}
        ${!needsLogin && status?.signed_in && status.can_renew ? t.accountRenewable : nothing}</p>
      ${this.error ? html`<p role="alert">${this.error}</p><button class="btn text" ?disabled=${this.busy}
        @click=${()=>this.updateAccount(false)}>${t.retry}</button>` : nothing}
      ${status && this.account.login_step && !this.confirming ? html`<button class="btn text" ?disabled=${this.busy}
        @click=${()=>this.onLogin()}>${status.signed_in || needsLogin ? t.accountReLogin : t.accountLogin}</button>` : nothing}
      ${status?.signed_in ? html`${this.confirming ? html`<p>${t.logoutScaleHint(this.scaleName)}</p>
        <button class="btn text" @click=${()=>this.confirming=false}>${t.cancel}</button>` : nothing}
        <button class="btn tonal" ?disabled=${this.busy} @click=${()=>this.confirming ? this.updateAccount(true) : this.confirming=true}>${t.accountLogout}</button>` : nothing}`;
  }
}
