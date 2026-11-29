import {LitElement, css, html, nothing} from "lit";
import {customElement, property, state} from "lit/decorators.js";
import type {SourceInfo} from "./types";
import type {Ctx} from "./context";
import type {Flow, FlowApi} from "./flow";
import "./flow";
import {shared} from "./styles";

const fields = ["ble_enabled", "cloud_enabled", "upload_to_mi_fitness", "read_directory_once"] as const;
type Field = typeof fields[number];
/** The options shown in the checklist; reading members once is an action and lives with the members. */


/**
 * The Xiaomi scale's data sources, through Home Assistant's own reconfigure flow. The panel draws the
 * source checklist and the member import step; every other step (how to sign in, the QR code, an expired
 * code, the wrong account, choosing a scale) is drawn by the generic flow runner, so nothing ends in
 * "continue in the integration settings".
 */
@customElement("ss-source-settings")
export class SourceSettings extends LitElement {
  static override styles = [shared, css`
    :host { display:block; }
    fieldset { border:0; padding:0; margin:0; min-width:0; }
    fieldset + fieldset { margin-top:16px; border-top:1px solid var(--line); }
    legend { padding:0; font-weight:600; }
    .option { display:flex; align-items:flex-start; gap:12px; padding:10px 12px; margin:0 -12px; border-radius:14px; cursor:pointer; }
    .option:hover { background:var(--tint); }
    .option input { width:20px; height:20px; margin:1px 0 0; flex:none; accent-color:var(--primary-color); cursor:pointer; }
    .option input:disabled { cursor:default; }

    .option .name { display:block; font-weight:500; }
    .option .hint { display:block; margin-top:2px; font-size:13px; line-height:1.45; color:var(--muted); }
    .btn.filled { margin-top:12px; width:100%; }
    .draft {display:flex;justify-content:flex-end;gap:8px;margin-top:12px}
    .import h4 { margin:0 0 8px; font-size:16px; font-weight:500; }
    .import p { margin:0; line-height:1.5; color:var(--muted); }
  `];
  @property({attribute:false}) accessor ctx!: Ctx;
  @property() accessor entryId = "";
  /** Only the member import: what the Members tab shows. */
  @property({type:Boolean}) accessor importOnly = false;
  @property({attribute:false}) accessor onImportDone: (() => void) | undefined = undefined;
  @property({attribute:false}) accessor onSaved: (() => void) | undefined = undefined;
  @state() accessor values: Partial<Record<Field, boolean>> = {};
  @state() private accessor readingDirectory = false;
  @state() private accessor directoryPending = false;
  private formOf = "";   // the flow whose defaults `values` holds

  @property({attribute:false}) accessor source: SourceInfo | undefined = undefined;
  @state() private accessor edits: Partial<Record<Field, boolean>> = {};
  @state() private accessor submitting = false;

  @property() accessor scope: "bluetooth" | "cloud" = "cloud";

  private inlineEditor() {
    const t = this.ctx.t, cloud = this.source?.cloud;
    const saved = {ble_enabled: !!this.source?.ble_enabled, cloud_enabled: !!cloud?.enabled,
      upload_to_mi_fitness: !!cloud?.upload};
    const values = {...saved,...this.edits};
    const dirty = Object.entries(saved).some(([k,v]) => values[k as keyof typeof saved] !== v);
    return html`${(["ble_enabled","cloud_enabled","upload_to_mi_fitness"] as const).filter(k=>this.scope==="bluetooth" ? k==="ble_enabled" : k!=="ble_enabled").map(key => html`
      <label class="option"><input type="checkbox" .checked=${values[key]} ?disabled=${key==="upload_to_mi_fitness" && !values.cloud_enabled}
        @change=${(event:Event) => {
          const checked=(event.target as HTMLInputElement).checked;
          this.edits={...this.edits,[key]:checked};
          if(key==="cloud_enabled" && !checked) this.edits.upload_to_mi_fitness=false;
        }}><span><span class="name">${t.sourceFields[key]}</span>
        <span class="hint">${key==="upload_to_mi_fitness" && !values.cloud_enabled ? t.enableImportFirst : t.sourceHints[key]}</span></span></label>
      ${key==="cloud_enabled" ? html`<slot></slot>` : nothing}`)}
      ${dirty ? html`<div class="draft"><button class="btn text" @click=${()=>this.edits={}}>${t.cancel}</button>
        <button class="btn tonal" ?disabled=${!values.ble_enabled && !values.cloud_enabled} @click=${()=>this.submitting=true}>${t.save}</button></div>
        ${!values.ble_enabled && !values.cloud_enabled ? html`<p role="status">${t.sourceErrors.no_source}</p>` : nothing}` : nothing}`;
  }

  private sources(flow: Flow, api: FlowApi) {
    if (flow.step_id !== "sources") return undefined;
    const t = this.ctx.t;
    if (this.formOf !== flow.flow_id) {
      this.formOf = flow.flow_id;
      this.values = Object.fromEntries((flow.data_schema || []).map(f => [f.name, !!f.default]));
    }
    if (!fields.every(key => flow.data_schema?.some(f => f.name === key))) return html`<p class="form-error">${t.settingsFallback}</p>`;
    const error = flow.errors?.base ? html`<p class="form-error" role="alert">${t.sourceErrors[flow.errors.base] || t.settingsFallback}</p>` : nothing;
    if (this.importOnly) {
      return html`<div class="import"><h4>${t.importTitle}</h4><p>${t.importIntro}</p></div>${error}
        <button class="btn filled" ?disabled=${api.busy}
          @click=${() => api.submit({...this.values, read_directory_once:true})}>${t.importStart}</button>`;
    }
    const v = this.values;
    const option = (key: Field) => html`<label class="option"><input type="checkbox" .checked=${!!v[key]}
        ?disabled=${api.busy || (key === "upload_to_mi_fitness" && !v.cloud_enabled)}
        @change=${(e: Event) => { const next = {...this.values, [key]:(e.target as HTMLInputElement).checked};
          if (!next.cloud_enabled) next.upload_to_mi_fitness = false;
          this.values = next; }}>
        <span><span class="name">${t.sourceFields[key]}</span><span class="hint">${key === "upload_to_mi_fitness" && !v.cloud_enabled ? t.enableImportFirst : t.sourceHints[key]}</span></span></label>`;
    return html`<fieldset><legend>${t.receiveGroup}</legend>${option("ble_enabled")}${option("cloud_enabled")}</fieldset>
      <fieldset><legend>${t.appGroup}</legend>${option("upload_to_mi_fitness")}</fieldset>
      ${!v.ble_enabled && !v.cloud_enabled && !flow.errors?.base ? html`<p role="status">${t.sourceErrors.no_source}</p>` : nothing}
      ${error}
      <button class="btn filled" ?disabled=${api.busy || (!v.ble_enabled && !v.cloud_enabled)}
        @click=${() => api.submit({...this.values, read_directory_once:false})}>${t.save}</button>`;
  }

  private finished = (flow: Flow) => {
    if (flow.type !== "abort" || flow.reason !== "reconfigure_successful") return false;
    this.ctx.actions.toast(this.ctx.t.saved);
    if (this.importOnly) void this.showImportedDirectory();
    else { void this.ctx.actions.load(8).then(() => { this.edits={}; this.submitting=false; this.onSaved?.(); }); }
    return true;
  };

  /** After a one-time read the member list is in the scale's entry: open it once the panel has reloaded. */
  private async showImportedDirectory() {
    this.readingDirectory = true;
    for (let attempt = 0; attempt < 5 && this.isConnected; attempt++) {
      await this.ctx.actions.load();
      if (!this.isConnected) return;
      const source = Object.values(this.ctx.data.sources).find(s => s.config_entry_id === this.entryId);
      if (source?.directory_action && source.identity_provider && !this.closest("[hidden]")) {
        this.readingDirectory = false;
        this.onImportDone?.();
        this.ctx.actions.openDirectory(source.identity_provider, source.directory_action, this.entryId);
        return;
      }
      await new Promise(resolve => window.setTimeout(resolve, 500));
    }
    this.readingDirectory = false;
    this.directoryPending = true;
  }

  protected override render() {
    if (this.readingDirectory) return html`<p class="muted" role="status">${this.ctx.t.loadingDirectory}</p>`;
    if (this.directoryPending) return html`<button class="btn tonal" @click=${() => this.showImportedDirectory()}>${this.ctx.t.pickCloud}</button>`;
    if (!this.importOnly && !this.submitting) return this.inlineEditor();
    return html`${this.submitting ? html`<button class="btn text" @click=${()=>this.submitting=false}>${this.ctx.t.back}</button>` : nothing}<ss-flow .sourceEdits=${this.submitting ? this.edits : undefined} .ctx=${this.ctx} .start=${{handler:"smart_scale", entry_id:this.entryId}}
      .auto=${{reconfigure:"sources"}} .custom=${(flow: Flow, api: FlowApi) => this.sources(flow, api)}
      .finished=${this.finished}></ss-flow>`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-source-settings": SourceSettings } }
