import {LitElement, css, html, nothing} from "lit";
import {customElement, property, state} from "lit/decorators.js";
import type {Ctx} from "./context";
import {shared} from "./styles";

interface Flow {
  flow_id: string;
  type: string;
  step_id?: string;
  reason?: string;
  errors?: Record<string,string>;
  data_schema?: {name: string; default?: boolean}[];
  description_placeholders?: {image?: string; link?: string};
}
const api = "config/config_entries/flow";
const fields = ["ble_enabled", "cloud_enabled", "upload_to_mi_fitness", "read_directory_once"] as const;
type Field = typeof fields[number];

@customElement("ss-source-settings")
export class SourceSettings extends LitElement {
  static override styles = [shared, css`
    .dlg { gap:4px; }
    .option { display:flex; align-items:flex-start; gap:12px; padding:10px 12px; margin:0 -12px; border-radius:14px; cursor:pointer; }
    .option:hover { background:var(--tint); }
    .option input { width:20px; height:20px; margin:1px 0 0; flex:none; accent-color:var(--primary-color); cursor:pointer; }
    .option input:disabled { cursor:default; }
    .option input:disabled + span { opacity:.55; }
    .option .name { display:block; font-weight:500; }
    .option .hint { display:block; margin-top:2px; font-size:13px; line-height:1.45; color:var(--muted); }
    .btn.filled { margin-top:12px; }
    .import h4 { margin:0 0 8px; font-size:16px; font-weight:500; }
    .import p { margin:0; line-height:1.5; color:var(--muted); }
  `];
  @property({attribute:false}) accessor ctx!: Ctx;
  @property() accessor entryId = "";
  @property({type:Boolean}) accessor importOnce = false;
  @state() accessor flow: Flow | undefined = undefined;
  @state() accessor values: Partial<Record<Field, boolean>> = {};
  @state() accessor busy = true;
  @state() accessor failure = "";
  @state() private accessor directoryPending = false;
  /** Reading members once is an action, not a setting: it gets its own step instead of a pre-ticked box. */
  @state() private accessor importMode = false;
  private applied = false;
  private flowId = "";
  private timer?: number;
  protected override firstUpdated() { this.start(); }
  private start() {

    return this.run(async () => {
      const start = await this.ctx.hass.callApi<Flow>("POST", api, {handler:"smart_scale", entry_id:this.entryId});
      this.flowId = start.flow_id;
      if (!this.isConnected) { await this.cancelFlow(); return; }
      if (start.step_id !== "reconfigure") throw Error(this.ctx.t.settingsFallback);
      const form = await this.next({next_step_id:"sources"});
      if (!fields.every(key => form.data_schema?.some(f => f.name === key)))
        throw Error(this.ctx.t.settingsFallback);
      this.values = Object.fromEntries(form.data_schema!.map(f => [f.name, !!f.default]));
      if (this.importOnce && !this.applied) this.values.read_directory_once = true;
      await this.accept(form);
    });
  }
  private next(input?: Record<string, unknown>) {
    return this.ctx.hass.callApi<Flow>(input ? "POST" : "GET", api + "/" + encodeURIComponent(this.flowId), input);
  }
  private async run(action: () => Promise<void>) {
    this.busy = true;
    this.failure = "";
    try { await action(); }
    catch (e) { this.failure = (e as Error)?.message || this.ctx.t.settingsFallback; }
    finally { this.busy = false; }
  }
  private async accept(flow: Flow) {
    if (!this.isConnected) return;
    this.flow = flow;
    if (flow.type === "abort" && flow.reason === "reconfigure_successful") {
      this.flowId = "";
      this.applied = true;
      this.importMode = false;
      this.ctx.actions.toast(this.ctx.t.saved);
      if (this.values.read_directory_once) {
        this.flow = undefined;
        this.directoryPending = true;
        await this.showImportedDirectory();
        return;
      }
      await this.ctx.actions.load(8);
      this.flow = undefined;
      if (this.isConnected) await this.start();
    } else if (flow.type === "progress" || flow.type === "progress_done") {
      this.timer = window.setTimeout(() => void this.run(async () => this.accept(await this.next())), 1500);
    } else if (flow.step_id !== "sources" && flow.step_id !== "login_method") {
      this.failure = this.ctx.t.settingsFallback;
    }
  }
  private async showImportedDirectory() {
    for (let attempt = 0; attempt < 5 && this.isConnected; attempt++) {
      await this.ctx.actions.load();
      await this.updateComplete;
      if (!this.isConnected) return;
      const source = this.ctx.data.sources.ms3001;
      if (source?.directory_action && source.identity_provider && this.getClientRects().length) {
        this.ctx.actions.openDirectory(source.identity_provider, source.directory_action);
        this.directoryPending = false;
        await this.start();
        return;
      }
      if (attempt < 4) await new Promise(resolve => window.setTimeout(resolve, 500));
    }
  }

  private async cancelFlow() {
    const id = this.flowId;
    this.flowId = "";
    if (id) await this.ctx.hass.callApi("DELETE", api + "/" + encodeURIComponent(id)).catch(() => {});
  }
  override disconnectedCallback() {
    super.disconnectedCallback();
    clearTimeout(this.timer);
    void this.cancelFlow();
  }
  selectImport() { this.values = {...this.values, read_directory_once:true}; this.importMode = true; }
  protected override updated(changed: Map<PropertyKey, unknown>) {
    if (changed.has("importOnce") && this.importOnce) this.selectImport();
  }
  protected override render() {
    const t = this.ctx.t, flow = this.flow;
    return html`<div class="dlg" style="padding:0">
      ${this.busy && !flow ? html`<p role="status">${t.loadingDirectory}</p>` : nothing}
      ${this.directoryPending && !this.busy ? html`<button class="btn tonal" @click=${() => this.run(() => this.showImportedDirectory())}>${t.pickCloud}</button>` : nothing}
      ${flow?.step_id === "sources" && this.importMode ? html`<div class="import">
        <h4>${t.importTitle}</h4><p>${t.importIntro}</p></div>
        <button class="btn filled" ?disabled=${this.busy}
          @click=${() => this.run(async () => this.accept(await this.next({...this.values, read_directory_once:true})))}>${t.importStart}</button>
        <button class="btn text inline-action" ?disabled=${this.busy}
          @click=${() => { this.importMode = false; this.values = {...this.values, read_directory_once:false}; }}>${t.importBack}</button>`
      : flow?.step_id === "sources" ? html`
        ${fields.map(key => html`<label class="option"><input type="checkbox" .checked=${!!this.values[key]}
          ?disabled=${this.busy || (key === "upload_to_mi_fitness" && !this.values.cloud_enabled)}
          @change=${(e: Event) => { this.values = {...this.values,[key]:(e.target as HTMLInputElement).checked};
            if (!this.values.cloud_enabled) this.values.upload_to_mi_fitness = false; }}>
          <span><span class="name">${t.sourceFields[key]}</span><span class="hint">${t.sourceHints[key]}</span></span></label>`)}
        ${flow.errors?.base ? html`<p class="form-error" role="alert">${t.sourceErrors[flow.errors.base] || t.settingsFallback}</p>` : nothing}
        <button class="btn filled" ?disabled=${this.busy || (!this.values.ble_enabled && !this.values.cloud_enabled)}
          @click=${() => this.run(async () => this.accept(await this.next(this.values)))}>${this.values.read_directory_once ? t.saveAndRead : t.save}</button>` : nothing}
      ${flow?.step_id === "login_method" ? html`<button class="btn filled" ?disabled=${this.busy}
        @click=${() => this.run(async () => this.accept(await this.next({next_step_id:"qr"})))}>${t.signInXiaomi}</button>` : nothing}
      ${flow?.description_placeholders?.image ? html`<img style="width:min(240px,100%);align-self:center" alt=${t.signInXiaomi} src=${flow.description_placeholders.image}>
        <p>${t.scanForSettings}</p>` : nothing}
      ${this.failure ? html`<p class="form-error" role="alert">${this.failure}</p><a href=${"/config/integrations/integration/smart_scale#config_entry="+encodeURIComponent(this.entryId)}>${t.integrationSettings}</a>` : nothing}
      </div>`;
  }
}
