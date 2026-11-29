import { html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type { IdentityChoice } from "./types";
import { shared } from "./styles";
import { ModalDialog } from "./widgets";

type Entry = {identity: string; name: string; owner?: boolean; profile?: IdentityChoice["profile"]};

@customElement("ss-directory-dialog")
export class DirectoryDialog extends ModalDialog {
  static override styles = shared;
  @property() accessor provider = "";
  @property() accessor action = "";
  @state() accessor entries: Entry[] | undefined = undefined;
  @state() accessor selected: Entry | undefined = undefined;
  @state() accessor error = "";

  @state() accessor saving = false;

  private async link(memberId: string, entry: Entry) {
    if (this.saving) return;
    this.saving = true;
    try {
      await this.ctx.actions.call("link_member_identity", {member_id: memberId, provider: this.provider, identity: entry.identity});
      this.close();
      this.ctx.actions.toast(this.ctx.t.saved);
      await this.ctx.actions.load(8);
    } catch (e) {
      this.error = (e as Error).message || String(e);
    } finally {
      this.saving = false;
    }
  }

  override firstUpdated() {
    super.firstUpdated();
    void this.refresh();
  }

  private async refresh() {
    this.error = "";
    this.selected = undefined;
    this.entries = undefined;
    try {
      this.entries = (await this.ctx.actions.call<{ members: Entry[] }>(this.action, {}, true)).members;
    } catch (e) {
      this.error = (e as Error).message || String(e);
    }
  }

  protected body() {
    const {t, data, actions} = this.ctx;
    const people = Object.entries(data.members);
    const choice = this.selected;
    const label = (e: Entry) => e.name || (e.owner ? t.accountOwner : e.identity);
    const display = (e: Entry) => this.entries?.some(other => other !== e && label(e) === label(other))
      ? `${label(e)} · ${e.identity.slice(-4)}` : label(e);
    const open = (local: string | null) => actions.openForm(local, undefined, {
      provider: this.provider, identity: choice!.identity, name: label(choice!), profile: choice!.profile,
    });
    return html`<div class="dlg"><h3 id="dialog-title">${choice ? display(choice) : t.pickCloud}</h3>
      ${this.error ? html`<p class="form-error" role="alert">${this.error}</p><button class="btn text" @click=${() => this.refresh()}>${t.retry}</button>` :
        !this.entries ? t.loadingDirectory : choice ? html`<p>${t.pickLocal}</p>
          ${people.filter(([,m]) => !m.identity_links?.[this.provider]).map(([id,m]) =>
            html`<button class="pick" ?disabled=${this.saving} @click=${() => this.link(id, choice)}>${t.linkTo(m.name)}</button>`)}
          <button class="btn tonal" @click=${() => open(null)}>${t.add}</button>` :
        this.entries.length ? this.entries.map(entry => {
          const linked = people.find(([,m]) => m.identity_links?.[this.provider] === entry.identity);
          return html`<button class="pick" ?disabled=${!!linked} @click=${() => { this.selected = entry; }}>
            ${display(entry)} ${linked ? html`<small>${t.linked} · ${linked[1].name}</small>` : nothing}</button>`;
        }) : t.emptyDirectory}
      <div class="dlg-actions"><button class="btn text" @click=${() => this.close()}>${t.cancel}</button></div></div>`;
  }
}
