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
  @property() accessor entryId:string | undefined = undefined;
  @property() accessor action = "";
  @state() accessor entries: Entry[] | undefined = undefined;
  @state() accessor selected: Entry | undefined = undefined;
  @state() accessor error = "";

  @state() private accessor picked = new Set<string>();
  @state() private accessor reviewing = false;

  private toggle(identity:string) {
    const picked = new Set(this.picked);
    if (picked.has(identity)) picked.delete(identity); else picked.add(identity);
    this.picked = picked;
  }

  private async submitBatch(event:SubmitEvent) {
    event.preventDefault();
    if (this.saving) return;
    const form = event.currentTarget as HTMLFormElement;
    const members = Array.from(form.querySelectorAll<HTMLFieldSetElement>("fieldset")).map(group=>{
      const read = (name:string)=>(group.elements.namedItem(name) as HTMLInputElement).value;
      return {identity:group.dataset.identity, name:read("name").trim(), sex:read("sex"),
        height_cm:Number(read("height")), birth_year:Number(read("year")),
        reference_weight_kg:read("weight") ? Number(read("weight")) : null,
        birth_month:read("month") ? Number(read("month")) : null};
    });
    this.saving=true; this.error="";
    try {
      const result = await this.ctx.actions.call<{created:number;skipped:number}>("import_members", {provider:this.provider,members},true);
      this.ctx.actions.toast(this.ctx.t.importResult(result.created,result.skipped));
      this.close();
      await this.ctx.actions.load(8);
    } catch(e) {this.error=(e as Error).message || String(e);}
    finally {this.saving=false;}
  }

  private review() {
    const t=this.ctx.t, f=t.form;
    return html`<form class="dlg" @submit=${this.submitBatch}><h3 id="dialog-title">${t.reviewProfiles}</h3>
      ${this.entries?.filter(e=>this.picked.has(e.identity)).map(e=>{
        const p=e.profile, name=e.name || (e.owner?t.accountOwner:"");
        return html`<fieldset data-identity=${e.identity} ?disabled=${this.saving}><legend>${name || e.identity}</legend>
          <label>${f.name}<div class="input"><input required maxlength="40" name="name" .value=${name}></div></label>
          <label>${f.sex}<div class="input"><select required name="sex">
            <option value="" ?selected=${p?.male===undefined}>—</option>
            <option value="male" ?selected=${p?.male===true}>${f.male}</option><option value="female" ?selected=${p?.male===false}>${f.female}</option>
          </select></div></label>
          <div class="pair"><label>${t.birthYearLabel}<div class="input"><input name="year" required type="number" min="1900" max=${new Date().getFullYear()} .value=${String(p?.birth_year ?? "")}></div></label>
          <label>${f.monthOptional}<div class="input"><input name="month" type="number" min="1" max="12" .value=${String(p?.birth_month ?? "")}></div></label></div>
          <label>${f.height_cm} (cm)<div class="input"><input name="height" required type="number" min="50" max="250" step="any" .value=${String(p?.height_cm ?? "")}></div></label>
          <label>${f.reference_weight_kg} (kg)<div class="input"><input name="weight" type="number" min="2" max="300" step="0.1" .value=${String(p?.reference_weight_kg ?? "")}></div></label>
        </fieldset>`;})}
      ${this.error ? html`<p class="form-error" role="alert">${this.error}</p>` : nothing}
      <div class="dlg-actions"><button type="button" class="btn text" ?disabled=${this.saving} @click=${()=>{this.reviewing=false;this.error="";}}>${t.back}</button>
        <button class="btn filled" type="submit" ?disabled=${this.saving}>${t.importCount(this.picked.size)}</button></div></form>`;
  }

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
      this.entries = (await this.ctx.actions.call<{ members: Entry[] }>(this.action, this.entryId ? {entry_id:this.entryId} : {}, true)).members;
    } catch (e) {
      this.error = (e as Error).message || String(e);
    }
  }

  protected body() {
    const {t, data, actions} = this.ctx;
    if (this.reviewing) return this.review();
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
          return html`<div><label class="pick"><input type="checkbox" ?disabled=${!!linked} .checked=${this.picked.has(entry.identity)}
            @change=${()=>this.toggle(entry.identity)}>${display(entry)} ${linked ? html`<small>${t.linked} · ${linked[1].name}</small>` : nothing}</label>
            ${!linked && people.length ? html`<button class="btn text" @click=${()=>this.selected=entry}>${t.linkExisting}</button>` : nothing}</div>`;
        }) : t.emptyDirectory}
      <div class="dlg-actions">${!choice && this.entries?.length ? html`<button class="btn filled" ?disabled=${!this.picked.size}
        @click=${()=>{this.reviewing=true;this.error="";}}>${t.reviewCount(this.picked.size)}</button>` : nothing}<button class="btn text" @click=${() => this.close()}>${t.cancel}</button></div></div>`;
  }
}
