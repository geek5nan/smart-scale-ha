import {LitElement, html, nothing} from "lit";
import {customElement, property, state} from "lit/decorators.js";
import type {Ctx} from "./context";
import {shared} from "./styles";

type Binding = {key:string; device_id:string; mac:string; uid:string};
@customElement("ss-binding-settings")
export class BindingSettings extends LitElement {
  static override styles = shared;
  @property({attribute:false}) accessor ctx!: Ctx;
  @property() accessor entryId = "";
  @state() private accessor configured:boolean | undefined;
  @state() private accessor key = "";
  @state() private accessor busy = false;
  @state() private accessor error = "";
  protected override firstUpdated() { void this.read("status"); }
  private async read(mode:"status"|"show"|"export") {
    if (this.busy) return;
    this.busy=true; this.error="";
    try {
      const result=await this.ctx.actions.call<{configured:boolean; binding?:Binding}>("read_bluetooth_binding",{entry_id:this.entryId,reveal:mode!=="status"},true);
      if (!this.isConnected) return;
      this.configured=result.configured;
      if (!result.binding) { this.key=""; return; }
      if (mode==="show") this.key=result.binding.key;
      if (mode==="export") {
        const url=URL.createObjectURL(new Blob([JSON.stringify(result.binding,null,2)],{type:"application/json"}));
        const a=document.createElement("a"); a.href=url; a.download="smart-scale-bluetooth.json"; a.click();
        setTimeout(()=>URL.revokeObjectURL(url),1000);
      }
    } catch(e) { this.error=(e as Error).message || this.ctx.t.settingsFallback; }
    finally { this.busy=false; }
  }
  protected override render() {
    const t=this.ctx.t;
    return html`<p role="status">${this.configured===undefined ? (this.error ? nothing : t.loadingDirectory) : this.configured?t.bindingSaved:t.bindingMissing}</p>
      ${this.configured ? html`<p>${t.bindingPrivate}</p><button class="btn tonal" ?disabled=${this.busy} @click=${()=>this.key ? this.key="" : this.read("show")}>${this.key?t.hideKey:t.showKey}</button>
      <button class="btn text" ?disabled=${this.busy} @click=${()=>this.read("export")}>${t.exportKey}</button>
      ${this.key ? html`<p style="overflow-wrap:anywhere"><code>${this.key}</code></p>` : nothing}` : nothing}
      ${this.error ? html`<p role="alert">${this.error}</p><button class="btn text" @click=${()=>this.read("status")}>${t.retry}</button>` : nothing}`;
  }
}
