import {css, html, nothing} from "lit";
import {customElement, property, state} from "lit/decorators.js";
import {ModalDialog} from "./widgets";
import {shared} from "./styles";
import {icon} from "./format";
import {SourceSettings} from "./source-settings";
import "./source-settings";

const tabs = ["devices", "data", "members"] as const;
type Tab = typeof tabs[number];

@customElement("ss-settings-dialog")
export class SettingsDialog extends ModalDialog {
  static override styles = [shared, css`
    .tabs {display:flex; align-self:stretch; border-bottom:1px solid var(--line)}
    [role=tab] {flex:1; padding:12px 8px; color:var(--muted); border-bottom:2px solid transparent; white-space:nowrap}
    /* One frame for every tab, sized for the tallest, so switching tabs never moves the dialog. */
    .panels {min-height:400px; display:grid; align-content:start}
    @media (max-width:600px) {.panels {min-height:500px}}
    [role=tab][aria-selected=true] {color:var(--primary-color);border-color:currentColor}
    [role=tabpanel]:not([hidden]) {display:grid;gap:12px}
    a {color:var(--primary-color);text-underline-offset:3px}
    .row-link {display:flex; align-items:center; gap:12px; padding:10px 12px; margin:0 -12px; border-radius:14px;
      color:var(--primary-text-color); text-decoration:none}
    .row-link:hover {background:var(--tint)}
    .row-link .icon {color:var(--muted)}
    .dialog-header {display:flex;align-items:center;justify-content:space-between}
  `];
  @property() accessor initialTab: Tab = "devices";
  @property({type:Boolean}) accessor importOnce = false;
  @state() private accessor tab: Tab = "devices";
  @state() private accessor dataOpened = false;
  @state() private accessor readOnce = false;

  protected override willUpdate(changed: Map<PropertyKey,unknown>) {
    if (changed.has("initialTab") || changed.has("importOnce")) {
      this.readOnce = this.importOnce;
      this.select(this.initialTab);
    }
  }
  private select(tab: Tab) {
    this.tab = tab;
    if (tab === "data") this.dataOpened = true;
  }
  private navigate(event: KeyboardEvent) {
    const index = tabs.indexOf(this.tab);
    const next = ({ArrowRight:(index+1)%3, ArrowLeft:(index+2)%3, Home:0, End:2} as Record<string,number>)[event.key];
    if (next === undefined) return;
    event.preventDefault();
    this.select(tabs[next]);
    this.renderRoot.querySelector<HTMLElement>("#tab-"+tabs[next])?.focus();
  }
  protected body() {
    const {t, data, actions} = this.ctx;
    const entry = data.sources.ms3001?.config_entry_id;
    const panel = (id: Tab, content: unknown) => html`<section role="tabpanel" id=${"panel-"+id}
      aria-labelledby=${"tab-"+id} ?hidden=${this.tab !== id}>${content}</section>`;
    return html`<div class="dlg"><div class="dialog-header"><h3 id="dialog-title">${t.settings}</h3><button class="btn text" @click=${() => this.close()}>${t.close}</button></div>
      <div class="tabs" role="tablist" aria-label=${t.settings} @keydown=${this.navigate}>${tabs.map(id => html`
        <button role="tab" id=${"tab-"+id} aria-selected=${this.tab===id} aria-controls=${"panel-"+id}
          tabindex=${this.tab===id ? 0 : -1} @click=${() => this.select(id)}>${t.settingsTabs[id]}</button>`)}</div>
      <div class="panels">
      ${panel("devices",html`${(data.scales || []).map(s=>html`<a class="row-link" href=${"/config/devices/device/"+encodeURIComponent(s.id)}>
          <span style="flex:1">${s.name}</span>${icon("chevron")}</a>`)}
        <a class="btn tonal" href="/config/integrations/dashboard/add?domain=smart_scale">${t.addScale}</a>
        <a href="/config/integrations/integration/smart_scale">${t.integrationSettings}</a>`)}
      ${panel("data",entry ? this.dataOpened ? html`<ss-source-settings .ctx=${this.ctx} .entryId=${entry} .importOnce=${this.readOnce}></ss-source-settings>` : nothing :
        html`<p>${t.noSourceSettings}</p>`)}
      ${panel("members",html`${Object.entries(this.ctx.people()).map(([id,name])=>html`<button class="pick" @click=${()=>actions.openForm(id)}>${name}</button>`)}
        <button class="btn tonal" @click=${()=>actions.openForm(null)}>${t.add}</button>
        ${[...this.ctx.identityProviders()].map(([provider,source])=>html`<button class="btn text" @click=${()=>{
          if(source.directory_action) actions.openDirectory(provider,source.directory_action);
          else {
            this.readOnce=true;
            this.select("data");
            this.renderRoot.querySelector<SourceSettings>("ss-source-settings")?.selectImport();
          }
        }}>${t.fromDirectory(t.providers[provider] || source.label)}</button>`)}`)}
      </div>
    </div>`;
  }
}
