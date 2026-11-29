import {LitElement, css, html, nothing} from "lit";
import {customElement, property, state} from "lit/decorators.js";
import type {Ctx} from "./context";
import {shared} from "./styles";
import {icon, initial} from "./format";
import {scaleStatus} from "./scale-status";
import type {Hass} from "./types";
import "./flow";
import "./scale-picker";
import "./scale-management";
import {keyed} from "lit/directives/keyed.js";
import {repeat} from "lit/directives/repeat.js";
import "./account-settings";
import "./binding-settings";
import "./virtual-members";
import "./source-settings";

const tabs = ["devices", "accounts", "members"] as const;
type Tab = typeof tabs[number];
/** A config flow the Devices or Data sources tab is running in place of its list. */
interface Running { start?: Record<string, unknown>; flowId?: string; auto?: Record<string, string> }

/**
 * Everything an administrator sets up, without leaving the panel: scales and their state (Devices),
 * where weighings come from and the Mi Fitness sign-in (Data sources), and household members with the
 * one place to import them from Mi Fitness (Members).
 */
@customElement("ss-settings-page")
export class SettingsPage extends LitElement {
  static override styles = [shared, css`
    :host{display:block}
    .layout{display:grid;grid-template-columns:minmax(145px,20%) minmax(0,720px);gap:24px;align-items:start}
    .tabs,.panels,[role=tabpanel]:not([hidden]){display:grid;gap:10px;min-width:0}
    [role=tab]{min-height:44px;text-align:start;padding:8px 12px;border-radius:8px}
    [role=tab][aria-selected=true]{background:var(--tint);color:var(--primary-color)}
    h3{margin:8px 0}
    a{color:var(--primary-color)}
    .mobile-back{display:none}
    @media(max-width:600px){.layout{display:block}.layout.index .panels,.layout.detail .tabs{display:none}
      .mobile-back{display:inline-flex}.tabs button{border-bottom:1px solid var(--line)}}
    .item {display:grid; grid-template-columns:minmax(0,1fr) auto; gap:2px 12px; align-items:center; padding:12px 14px;
      border:1px solid var(--line); border-radius:16px}
    .item .name {font-weight:500;overflow-wrap:anywhere}
    .item .model {display:block;color:var(--muted);font-size:13px} .cloud-tools {padding-left:32px;font-size:13px} .member-cloud {border-top:1px solid var(--line);padding-top:10px;display:grid;gap:4px}
    .item .sub {grid-column:1; font-size:13px; color:var(--muted); line-height:1.45}
    .item .acts {grid-column:2; grid-row:1 / span 2; display:flex; gap:4px; align-items:center}
    .dot {display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; background:var(--muted); vertical-align:1px}
    .dot.on {background:var(--success-color, #43a047)} .dot.warn {background:var(--warning-color, #ffa600)}
    .foot {font-size:13px; color:var(--muted)}
    .back {align-self:start; margin-left:-12px}
  `];
  /** The live Home Assistant object, for scale states while the dialog is open. */
  @property({attribute:false}) accessor hass: Hass | undefined = undefined;
  @property({attribute:false}) accessor ctx!: Ctx;
  @property({type:Boolean}) accessor shortcut=false;
  @state() private accessor detail=false;
  @property() accessor initialEntry = "";
  @property() accessor initialTab: Tab = "devices";
  @property({type:Boolean}) accessor importOnce = false;
  @state() private accessor tab: Tab = "devices";
  @state() private accessor importing = false;
  @state() private accessor deviceFlow: Running | null = null;
  @state() private accessor signIn: Running | null = null;
  @state() private accessor cloudPeople = false;
  @state() private accessor bindingEntry = "";
  @state() private accessor syncing = false;

  protected override willUpdate(changed: Map<PropertyKey,unknown>) {
    if (changed.has("initialTab") || changed.has("importOnce") || changed.has("initialEntry")) {
      if (this.initialEntry) this.selectedEntry=this.initialEntry;
      this.tab=this.initialTab; this.detail=this.shortcut;
      if (this.importOnce && (this.initialEntry || this.scaleSources.length===1)) this.startImport();
    }
  }
  @state() private accessor selectedEntry = "";
  private get scaleSources() {return this.ctx.sourcesFor("xiaomi_mi_fitness");}
  private get source() {return this.scaleSources.find(s=>s.config_entry_id===this.selectedEntry) || this.scaleSources[0];}
  private scaleSelector() {
    if(this.scaleSources.length<2) return nothing;
    return html`<label>${this.ctx.t.chooseScale}<div class="input"><select @change=${(e:Event)=>{
      this.selectedEntry=(e.target as HTMLSelectElement).value;
      this.importing=false;this.signIn=null;this.cloudPeople=false;
    }}>${this.scaleSources.map(s=>html`<option value=${s.config_entry_id!} ?selected=${s===this.source}>${this.ctx.data.scales?.find(d=>d.entry_id===s.config_entry_id)?.name || s.label}</option>`)}</select></div></label>`;
  }

  @state() private accessor visitedAccounts=false;
  private select(tab: Tab) {
    if(tab==="accounts") this.visitedAccounts=true;
    if(tab !== "devices") this.bindingEntry = "";
    this.tab = tab; this.detail=true;
    if (window.matchMedia("(max-width:600px)").matches) {
      void this.updateComplete.then(()=>this.renderRoot.querySelector<HTMLElement>(".panels h3")?.focus());
    }
  }
  private navigate(event: KeyboardEvent) {
    const index = tabs.indexOf(this.tab);
    const next = ({ArrowRight:(index+1)%tabs.length, ArrowUp:(index+tabs.length-1)%tabs.length, ArrowDown:(index+1)%tabs.length, ArrowLeft:(index+tabs.length-1)%tabs.length, Home:0, End:tabs.length-1} as Record<string,number>)[event.key];
    if (next === undefined) return;
    event.preventDefault();
    this.select(tabs[next]);
    if (!window.matchMedia("(max-width:600px)").matches) this.renderRoot.querySelector<HTMLElement>("#tab-"+tabs[next])?.focus();
  }
  /** One reconfigure flow at a time: the import replaces the open Data sources form. */
  private startImport() {
    this.importing = true;
    this.select("members");
  }

  private runner(run: Running, close: () => void) {
    const t = this.ctx.t;
    const done = () => { close(); void this.ctx.actions.load(8); };
    return html`<button class="btn text back" @click=${close}>${t.back}</button>
      <ss-flow .ctx=${this.ctx} .start=${run.start} flowId=${run.flowId || ""} .auto=${run.auto || {}}
        .done=${{label:t.done, action:done}}></ss-flow>`;
  }

  private devices() {
    const {t, data} = this.ctx;
    if (this.deviceFlow) return this.runner(this.deviceFlow, () => (this.deviceFlow = null));
    if (this.bindingEntry) return html`<button class="btn text back" @click=${()=>this.bindingEntry=""}>${t.back}</button>
      <ss-binding-settings .ctx=${this.ctx} .entryId=${this.bindingEntry}></ss-binding-settings>
      <button class="btn text" @click=${()=>{this.deviceFlow={start:{handler:"smart_scale",entry_id:this.bindingEntry},auto:{reconfigure:"update_binding"}};this.bindingEntry="";}}>${t.updateKey}</button>`;
    return html`${repeat(data.scales || [], s=>s.id, s => html`<div class="item">
        <span class="name">${s.name}${s.model ? html` <span class="model">${s.model}</span>` : nothing}</span>
        <span class="sub">${scaleStatus(this.ctx,this.hass || this.ctx.hass,s)}</span>
        ${this.scaleSources.find(src=>src.config_entry_id===s.entry_id && s.entry_id) ? html`<div style="grid-column:1/-1"><ss-source-settings scope="bluetooth" .ctx=${this.ctx} .entryId=${s.entry_id!} .source=${this.scaleSources.find(src=>src.config_entry_id===s.entry_id)}></ss-source-settings>
          <button class="btn text" @click=${()=>{this.selectedEntry=s.entry_id!;this.accountLogin=null;this.signIn=null;this.select("accounts");}}>${t.cloudSettings} ›</button></div>` : nothing}
        <ss-scale-management style="grid-column:1/-1" .ctx=${this.ctx} .scale=${s}>
          ${s.reconfigurable && s.entry_id ? html`<button class="btn text" @click=${() => this.bindingEntry=s.entry_id!}>${t.bindingTitle}</button>` : nothing}
          <a class="btn text" href=${"/config/devices/device/"+encodeURIComponent(s.id)}>${t.deviceDetails}</a>
        </ss-scale-management></div>`)}
      <ss-scale-picker .ctx=${this.ctx} .choose=${(model: string) => {
        this.deviceFlow = {start:{handler:"smart_scale"}, auto:{user:model}};
      }}></ss-scale-picker>
      <span class="foot"><a href="/config/integrations/integration/smart_scale">${t.integrationSettings}</a></span>`;
  }

  /** Open the sign-in Home Assistant started when the saved one stopped working. */
  private async continueSignIn(entry: string) {
    const flows = await this.ctx.hass.callWS<{flow_id:string; handler:string; context:{source:string; entry_id?:string}}[]>(
      {type:"config_entries/flow/progress"});
    const reauth = flows.find(f => f.handler === "smart_scale" && f.context.source === "reauth" && f.context.entry_id === entry);
    this.signIn = reauth ? {flowId:reauth.flow_id} : {start:{handler:"smart_scale", entry_id:entry}, auto:{reconfigure:"sources"}};
  }

  private async syncNow() {
    const t = this.ctx.t;
    this.syncing = true;
    try {
      const result = await this.ctx.actions.call<{changed?: number}>("sync_mi_fitness", {entry_id:this.source?.config_entry_id}, true);
      this.ctx.actions.toast(result?.changed ? t.syncedSome(result.changed) : t.syncedNone);
      await this.ctx.actions.load();
    } catch (err) {
      this.ctx.actions.toast((err as Error).message || String(err));
    } finally {
      this.syncing = false;
    }
  }

  /** Where weighings come from right now, above the switches that change it. */
  private sourceStatus() {
    const t = this.ctx.t, source = this.source;
    if (!source?.config_entry_id) return nothing;
    const cloud = source.cloud;
    if (!cloud?.enabled) return nothing;
    let cloudText: unknown = cloud ? t.st.off : t.st.noStatus, action: unknown = nothing;
    if (cloud?.enabled && cloud.reauth) {
      cloudText = html`<i class="dot warn"></i>${t.st.signInAgain}`;
      action = html`<button class="btn text" @click=${() => this.continueSignIn(source.config_entry_id!)}>${t.signInXiaomi}</button>`;
    } else if (cloud?.enabled) {
      const last = cloud.error ? t.st.syncFailed(cloud.error) : cloud.last_sync ? t.st.synced(this.ctx.when(cloud.last_sync)) : t.st.notSynced;
      cloudText = html`<i class="dot ${cloud.error ? "warn" : "on"}"></i>${cloud.account ? t.st.account(cloud.account) : t.st.signedIn} · ${last}`;
      action = html`<button class="btn text" ?disabled=${this.syncing} @click=${() => this.syncNow()}>${this.syncing ? t.st.syncing : t.st.syncNow}</button>`;
    }
    return html`<div class="cloud-tools">${cloudText} ${action}</div>`;
  }

  private dataSources(entry: string | undefined) {
    const t = this.ctx.t;
    if (!entry) return html`<p>${t.noSourceSettings}</p>`;
    if (this.signIn) return this.runner(this.signIn, () => (this.signIn = null));
    return keyed(entry, html`<ss-source-settings .ctx=${this.ctx} .entryId=${entry} .source=${this.source}>
      ${this.sourceStatus()}</ss-source-settings>`);
  }

  @state() private accessor accountLogin: Running | null = null;
  private accounts() {
    if (this.accountLogin) {
      const scale=this.ctx.data.scales?.find(s=>s.entry_id===this.accountLogin?.start?.entry_id);
      return html`<strong>${scale?.name}</strong>${this.runner(this.accountLogin, ()=>this.accountLogin=null)}`;
    }
    const sources = Object.values(this.ctx.data.sources).filter(s=>s.account_settings && s.config_entry_id);
    if (!sources.length) return html`<p>${this.ctx.t.noCloudAccounts}</p>`;
    const active=sources.find(s=>s.config_entry_id===this.selectedEntry) || sources[0];
    return html`${sources.length>1 ? html`<label>${this.ctx.t.chooseScale}<div class="input"><select .value=${active.config_entry_id!} @change=${(e:Event)=>{this.selectedEntry=(e.target as HTMLSelectElement).value;this.signIn=null;}}>
      ${sources.map(s=>html`<option value=${s.config_entry_id!} ?selected=${s===active}>${this.ctx.data.scales?.find(d=>d.entry_id===s.config_entry_id)?.name || s.label}</option>`)}</select></div></label>` : nothing}
      ${repeat([active],s=>s.config_entry_id!,source=>{
      const name = this.ctx.data.scales?.find(s=>s.entry_id===source.config_entry_id)?.name || source.label;
      return html`<section class="item">${sources.length===1 ? html`<span class="name">${name}</span>` : nothing}<ss-account-settings style="grid-column:1/-1"
        .ctx=${this.ctx} .entryId=${source.config_entry_id!} .scaleName=${name} .account=${source.account_settings!} .cloud=${source.cloud}
        .onLogin=${()=>{
          this.accountLogin={start:{handler:"smart_scale",entry_id:source.config_entry_id},auto:{reconfigure:source.account_settings!.login_step!}};
        }}></ss-account-settings></section>
        ${source.identity_provider==="xiaomi_mi_fitness" ? this.dataSources(source.config_entry_id) : nothing}`;
    })}`;
  }

  private members(entry: string | undefined) {
    const {t, actions} = this.ctx;
    if(this.cloudPeople && this.source?.cloud?.enabled) return html`${this.scaleSelector()}
      <button class="btn text back" @click=${()=>this.cloudPeople=false}>${t.back}</button>
      <ss-virtual-members .ctx=${this.ctx} .entryId=${entry!}></ss-virtual-members>`;
    if (this.importing && entry) return html`${this.scaleSelector()}<button class="btn text back" @click=${() => (this.importing = false)}>${t.back}</button>
      <ss-source-settings .ctx=${this.ctx} .entryId=${entry} importOnly .onImportDone=${() => (this.importing = false)}></ss-source-settings>`;
    return html`<div class="picker">${Object.entries(this.ctx.people()).map(([id, name]) => html`<button class="pick" @click=${() => actions.openForm(id)}>
        <span class="avatar">${initial(name)}</span><span class="who">${name}</span>${icon("pencil")}</button>`)}</div>
      <button class="btn filled" @click=${() => actions.openForm(null)}>${icon("plus")}${t.add}</button>
      ${this.ctx.identityProviders().size ? html`<div class="member-cloud">${this.scaleSelector()}
      ${[...this.ctx.identityProviders()].map(([provider, fallback]) => { const source = provider==="xiaomi_mi_fitness" ? this.source! : fallback; return html`<button class="btn tonal" @click=${() => {
        if (source.directory_action) actions.openDirectory(provider, source.directory_action, source.config_entry_id);
        else this.startImport();
      }}>${t.fromDirectory(t.providers[provider] || source.label)}</button>`;})}
      ${this.source?.cloud?.enabled ? html`<button class="btn text" @click=${()=>this.cloudPeople=true}>${t.cloudPeople}</button>` : nothing}</div>` : nothing}`;
  }

  protected override render() {
    const {t} = this.ctx;
    const entry = this.source?.config_entry_id;
    const panel = (id: Tab, content: unknown) => html`<section role="tabpanel" id=${"panel-"+id}
      aria-labelledby=${"tab-"+id} ?hidden=${this.tab !== id}>${content}</section>`;
    return html`<div class="layout ${this.detail?"detail":"index"}">
      <div class="tabs" role="tablist" aria-orientation="vertical" aria-label=${t.settings} @keydown=${this.navigate}>${tabs.map(id => html`
        <button role="tab" id=${"tab-"+id} aria-selected=${this.tab===id} aria-controls=${"panel-"+id}
          tabindex=${this.tab===id ? 0 : -1} @click=${() => this.select(id)}>${t.settingsTabs[id]}</button>`)}</div>
      <div class="panels"><div><button class="btn text mobile-back" @click=${async()=>{this.detail=false;await this.updateComplete;this.renderRoot.querySelector<HTMLElement>("#tab-"+this.tab)?.focus();}}>‹ ${t.settings}</button><h3 tabindex="-1">${t.settingsTabs[this.tab]}</h3></div>
        ${panel("devices", this.devices())}
        ${panel("accounts", this.visitedAccounts ? this.accounts() : nothing)}
        ${panel("members", this.members(entry))}
      </div>
    </div>`;
  }
}
