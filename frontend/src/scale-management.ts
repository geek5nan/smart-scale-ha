import {LitElement, html, nothing} from "lit";
import {customElement, property, state} from "lit/decorators.js";
import type {Ctx} from "./context";
import type {Scale} from "./types";
import {shared} from "./styles";

@customElement("ss-scale-management")
export class ScaleManagement extends LitElement {
  static override styles = shared;
  @property({attribute:false}) accessor ctx!:Ctx;
  @property({attribute:false}) accessor scale!:Scale;
  @state() private accessor mode:"closed"|"menu"|"rename"|"remove" = "closed";
  @state() private accessor name = "";
  @state() private accessor busy = false;
  @state() private accessor error = "";

  private async save() {
    if (this.busy) return;
    const {id, entry_id, removal} = this.scale;
    this.busy = true;
    this.error = "";
    try {
      if (this.mode === "rename" && this.name.trim()) {
        await this.ctx.hass.callWS({type:"config/device_registry/update", device_id:id, name_by_user:this.name.trim()});
      } else if (this.mode === "remove" && removal === "device") {
        await this.ctx.hass.callWS({type:"config/device_registry/remove", device_id:id});
      } else if (this.mode === "remove" && removal === "entry" && entry_id) {
        await this.ctx.hass.callApi("DELETE", "config/config_entries/entry/"+encodeURIComponent(entry_id));
      } else return;
      this.mode = "closed";
      await this.ctx.actions.load();
    } catch (e) {
      this.error = (e as Error).message || this.ctx.t.settingsFallback;
    } finally {
      this.busy = false;
    }
  }

  protected override render() {
    const t=this.ctx.t;
    if (!this.ctx.admin) return nothing;
    if (this.mode === "closed") return html`<button class="btn text" aria-label=${t.manageScale(this.scale.name)}
      @click=${()=>{this.mode="menu";this.error="";}}>${t.deviceActions}</button>`;
    const cancel = html`<button class="btn text" ?disabled=${this.busy} @click=${()=>this.mode="closed"}>${t.cancel}</button>`;
    if (this.mode === "menu") return html`<slot></slot><button class="btn text" @click=${()=>{this.name=this.scale.name;this.mode="rename";}}>${t.renameScale}</button>
      ${this.scale.removal ? html`<button class="btn text" @click=${()=>this.mode="remove"}>${t.removeScale}</button>` : nothing}${cancel}`;
    return html`<form @submit=${(e:Event)=>{e.preventDefault();void this.save();}}>
      ${this.mode==="rename" ? html`<label>${t.scaleName}<input .value=${this.name} required @input=${(e:Event)=>this.name=(e.target as HTMLInputElement).value}></label>`
      : html`<strong>${t.confirmRemoveScale(this.scale.name)}</strong><p>${this.scale.removal==="entry" ? t.removeScaleEntryHint : t.removeScaleDeviceHint}</p>`}
      ${this.error ? html`<p role="alert">${this.error}</p>` : nothing}
      <button type="submit" class="btn tonal" ?disabled=${this.busy || (this.mode==="rename" && !this.name.trim())}>${this.mode==="rename"?t.save:t.removeScale}</button>
      <button type="button" class="btn text" ?disabled=${this.busy} @click=${()=>this.mode="closed"}>${t.cancel}</button>
    </form>`;
  }
}
