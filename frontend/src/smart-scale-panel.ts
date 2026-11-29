// Smart Scale sidebar panel: household members, their trends, and weighings waiting for an owner.
// Data comes from the smart_scale.list_measurements / assign_measurement / *_member actions.
import { LitElement, css, html, nothing } from "lit";
import { customElement, state } from "lit/decorators.js";
import { repeat } from "lit/directives/repeat.js";
import { Ctx, type Actions } from "./context";
import "./confirm-dialog";
import "./details-dialog";
import { scaleStatus } from "./scale-status";
import { icon } from "./format";
import "./history-list";
import { languageOf, loadTexts } from "./i18n";
import "./member-card";
import "./member-form";
import "./pending-list";
import "./picker-dialog";
import "./directory-dialog";
import "./settings-dialog";
import { shared, tokens } from "./styles";
import type { Data, Hass, IdentityChoice, Texts } from "./types";

type Dialog =
  | { kind: "details" | "picker"; id: string; token: number }
  | { kind: "directory"; provider: string; action: string; entryId?:string; token: number }
  | { kind: "form"; weighingId?: string; choice?: IdentityChoice; memberId: string | null; token: number }
  | { kind: "confirm"; memberId: string; token: number };



const views = ["overview", "history", "review","settings"] as const;
type View = typeof views[number];

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

@customElement("smart-scale-panel")
export class SmartScalePanel extends LitElement implements Actions {
  static override styles = [tokens, shared, css`
    main { gap:12px }
    .view-tabs { display:flex; border-bottom:1px solid var(--divider-color); margin:0 }
    .view-tabs {overflow-x:auto} .view-tabs button {white-space:nowrap;flex-shrink:0; background:transparent; color:inherit; border:0; padding:0 16px; min-height:44px; font:inherit; cursor:pointer }
    .view-tabs [aria-selected=true] { color:var(--primary-color); box-shadow:inset 0 -3px var(--primary-color) }
    .overview {display:grid;grid-template-columns:minmax(0,1fr) minmax(195px,24%);gap:var(--gap);align-items:start}
    .overview:has(>section:only-child) {grid-template-columns:minmax(0,1fr)}
    .devices {border-top:1px solid var(--line);padding:4px 12px}
    .device {display:grid;gap:4px;padding:10px 0;overflow-wrap:anywhere}
    .device + .device {border-top:1px solid var(--line)}
    @media(max-width:900px){.overview {grid-template-columns:minmax(0,1fr)}}
  `];
  @state() private accessor view: View = "overview";

  private selectTab(view: View) {
    if(view !== "settings") this.settings=null;
    this.view = view;
    void this.updateComplete.then(() => this.shadowRoot?.querySelector<HTMLButtonElement>(`#tab-${view}`)?.focus());
  }

  private navigate(event: KeyboardEvent, index: number) {
    const count = this.ctx?.admin ? views.length : views.length-1;
    const next: Record<string, number> = { ArrowLeft: (index + count - 1) % count, ArrowRight: (index + 1) % count, Home: 0, End: count-1 };
    if (!(event.key in next)) return;
    event.preventDefault();
    this.selectTab(views[next[event.key]]);
  }

  @state() accessor data: Data | null = null;
  @state() accessor error = "";
  @state() accessor texts: Texts | null = null;
  @state() accessor narrow = false;
  @state() accessor dialog: Dialog | null = null;
  @state() accessor ctx: Ctx | null = null;

  private _hass?: Hass;
  private language = "";
  private marker = "";
  private seq = 0;
  private tokens = 0;
  private unsubscribe?: () => void;

  /** Home Assistant sets this on every state change; only a new weighing or a new language matters here. */
  set hass(hass: Hass) {
    const first = !this._hass;
    const oldStates = this._hass?.states;
    const statusChanged = this.data?.scales?.some(scale =>
      Object.values(scale.status || {}).some(id => id && oldStates?.[id]?.state !== hass.states[id]?.state));
    this._hass = hass;
    if (this.view === "settings" || statusChanged) this.requestUpdate();   // the settings dialog shows live scale states
    const language = languageOf(hass.language);
    if (language !== this.language) {
      this.language = language;
      loadTexts(language).then((texts) => { if (this.language === language) this.texts = texts; });
    }
    // Reload when any Smart Scale entity points at a different weighing (a new one, or members changed).
    const marker = Object.values(hass.states).map((s) => s.attributes?.measurement_id).filter(Boolean).sort().join();
    if (first || marker !== this.marker) {
      this.marker = marker;
      this.load();
    }
    // A weighing given to someone elsewhere (another browser, an automation). Only admins may subscribe; others rely on the marker.
    if (first) hass.connection.subscribeEvents(() => this.load(), "smart_scale_weighing").then((off) => (this.unsubscribe = off), () => {});
  }

  override disconnectedCallback() {
    super.disconnectedCallback();
    this.unsubscribe?.();
    this.unsubscribe = undefined;
    this._hass = undefined;   // a new hass on reconnect subscribes again
  }
  get hass(): Hass { return this._hass as Hass; }

  set panel(_: unknown) {}

  protected override willUpdate(changed: Map<PropertyKey, unknown>) {
    if ((changed.has("data") || changed.has("texts")) && this.data && this.texts && this._hass) {
      this.ctx = new Ctx(this._hass, this.texts, this.language === "zh", this.data, this);
    }
  }

  // ---- actions ----------------------------------------------------------------------------

  async call<T = unknown>(service: string, data: Record<string, unknown>, response = false): Promise<T> {
    const reply = await this.hass.callWS<{ response: T }>({ type: "call_service", domain: "smart_scale", service,
      service_data: data, ...(response ? { return_response: true } : {}) });
    return reply?.response;
  }

  /** Read everything again; retries cover the moment the household entry reloads after a member change. */
  async load(retries = 0) {
    const seq = ++this.seq;
    for (let attempt = 0; ; attempt++) {
      try {
        const data = await this.call<Data>("list_measurements", { limit: 500 }, true);
        if (seq !== this.seq) return;
        this.data = data;
        this.error = "";
        return;
      } catch (err) {
        if (seq !== this.seq) return;
        if (attempt < retries) { await sleep(500); continue; }
        this.error = (err as Error).message || String(err);
        return;
      }
    }
  }

  toast(message: string, undo?: () => void) {
    this.dispatchEvent(new CustomEvent("hass-notification", { bubbles: true, composed: true,
      detail: { message, duration: undo ? 6000 : 3000, ...(undo ? { action: { text: this.texts.undo, action: undo } } : {}) } }));
  }

  async assign(id: string, personId: string | null) {
    const record = this.data?.measurements.find((r) => r.id === id);
    const before = record && this.ctx ? this.ctx.owner(record) : null;
    try {
      await this.call("assign_measurement", { measurement_id: id, person_id: personId || null });
    } catch (err) {
      this.toast((err as Error).message || String(err));
      return;
    }
    await this.load();
    const name = personId ? this.data?.people[personId] : null;
    const undoable = record && before !== (personId || null);
    this.toast(name ? this.texts.assigned(name) : this.texts.unassignedToast, undoable ? () => this.assign(id, before) : undefined);
  }

  async ignore(id: string, ignored: boolean) {
    try {
      await this.call("ignore_measurement", { measurement_id: id, ignored });
    } catch (err) {
      this.toast((err as Error).message || String(err));
      return;
    }
    await this.load();
    this.toast(ignored ? this.texts.ignoredToast : this.texts.restored, ignored ? () => this.ignore(id, false) : undefined);
  }

  /** Throws so the form can show the error next to its fields. */
  async saveMember(memberId: string | null, data: Record<string, unknown>) {
    // Back to the picker after adding someone from it; a linked identity already decided the owner.
    const form = this.dialog?.kind === "form" ? this.dialog : undefined;
    const weighingId = form && !form.choice ? form.weighingId : undefined;
    if (memberId) await this.call("update_member", { member_id: memberId, ...data });
    else await this.call("add_member", data);
    this.dialog = null;
    this.toast(this.texts.saved);
    await this.load(8);
    if (weighingId) this.openPicker(weighingId);
  }

  async removeMember(memberId: string) {
    const name = this.data?.people[memberId] || "";
    try {
      await this.call("remove_member", { member_id: memberId });
    } catch (err) {
      this.toast((err as Error).message || String(err));
      return;
    }
    this.dialog = null;
    this.toast(this.texts.removed(name));
    await this.load(8);
  }

  openDetails(id: string) { this.dialog = { kind: "details", id, token: ++this.tokens }; }
  openPicker(id: string) { this.dialog = { kind: "picker", id, token: ++this.tokens }; }
  openForm(memberId: string | null, weighingId?: string, choice?: IdentityChoice) { this.dialog = { kind: "form", memberId, weighingId, choice, token: ++this.tokens }; }
  openConfirm(memberId: string) { this.dialog = { kind: "confirm", memberId, token: ++this.tokens }; }
  closeDialog(token: number) { if (this.dialog?.token === token) this.dialog = null;
    if (this.settings?.token === token) this.settings = null; }

  // ---- rendering --------------------------------------------------------------------------

  @state() private accessor settings: {token:number; importOnce:boolean; entryId?:string} | null = null;

  private openSettings(importOnce = false) { this.settings = {token:++this.tokens, importOnce}; this.selectTab("settings"); }
  readDirectory(entryId:string) { this.dialog=null; this.selectTab("settings"); this.settings={token:++this.tokens,importOnce:true,entryId}; }
  openDirectory(provider:string, action:string, entryId?:string) {
    this.dialog = {kind:"directory", provider, action, entryId, token:++this.tokens};
  }

  private header() {
    const t = this.texts;
    return html`<header>
      ${this.narrow ? html`<button class="iconbtn" aria-label="Menu"
        @click=${() => this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }))}>${icon("menu")}</button>` : nothing}
      <h1>${t.title}</h1>
    </header>`;
  }

  private body() {
    const t = this.texts, ctx = this.ctx;
    if (this.error && !this.data) {
      return html`<div class="card error-card">${icon("alert")}<span>${this.error}</span>
        <button class="btn text" @click=${() => { this.error = ""; this.load(2); }}>${t.retry}</button></div>`;
    }
    if (!ctx) return html`<section><div class="members"><div class="skeleton"></div><div class="skeleton"></div></div></section>`;
    const people = Object.keys(ctx.people());
    const singles = ctx.pendingWeighings.length, groups = ctx.unlinkedGroups.size;
    const scales = ctx.data.scales || [];
    const directoryButtons = ctx.admin ? [...ctx.identityProviders()].map(([provider, source]) => {
      const name = t.providers[provider] || source.label;
      if (source.directory_action && ctx.sourcesFor(provider).length===1) return html`<button class="btn tonal" @click=${() => {
        this.openDirectory(provider, source.directory_action!, source.config_entry_id);
      }}>${t.fromDirectory(name)}</button>`;
      return source.config_entry_id ? html`<button class="btn tonal" @click=${() => this.openSettings(true)}>${t.fromDirectory(name)}</button>` : nothing;
    }) : nothing;
    return html`<nav role="tablist" class="view-tabs" aria-label=${t.title}>
      ${views.filter(v=>v !== "settings" || ctx.admin).map((v,i) => html`<button role="tab" id="tab-${v}" aria-controls="view-${v}" aria-selected=${String(this.view === v)}
        tabindex=${this.view === v ? 0 : -1} @keydown=${(e:KeyboardEvent) => this.navigate(e,i)} @click=${() => this.selectTab(v)}>${v === "settings" ? t.settings : t.views[v]}${v === "review" && singles + groups > 0 ? ` (${singles + groups})` : ""}</button>`)}
      </nav>
      <div role="tabpanel" id="view-overview" aria-labelledby="tab-overview" ?hidden=${this.view !== "overview"}>
      <div class="overview">
      <section><div class="section-head"><h2>${t.members}</h2></div>
        ${people.length ? html`<div class="members">${repeat(people, (pid) => pid, (pid) =>
            html`<ss-member-card .ctx=${ctx} personId=${pid}></ss-member-card>`)}</div>`
          : html`<div class="card empty">${icon("account")}<b>${ctx.data.measurements.length ? t.recordsReady : t.noMembers}</b><span class="muted">${ctx.sourcesFor("xiaomi_mi_fitness").length > 0 && !ctx.data.measurements.length ? t.xiaomiFirstWeighing : ctx.data.measurements.at(-1)?.ms3001_identity ? t.linkFirstHint : t.noMembersHint}</span>
            ${ctx.admin ? html`<div class="member-actions"><button class="btn filled" @click=${() => this.openForm(null)}>${icon("plus")}${t.addFirst}</button>${directoryButtons}</div>` : nothing}</div>`}
      </section>
      ${scales.length ? html`<aside><div class="section-head"><h2>${t.scaleStatusTitle}</h2>
        ${ctx.admin ? html`<button class="btn text" @click=${() => this.openSettings()}>${t.manageDevices}</button>` : nothing}</div>
        <div class="devices">${repeat(scales,s=>s.id,s=>html`<div class="device"><strong>${s.name}</strong>
          <span class="small muted">${scaleStatus(ctx,this.hass,s)}</span></div>`)}</div></aside>` : nothing}
      </div></div>
      <div role="tabpanel" id="view-history" aria-labelledby="tab-history" ?hidden=${this.view !== "history"}>
        ${this.view === "history" ? html`<ss-history-list .ctx=${ctx}></ss-history-list>` : nothing}</div>
      <div role="tabpanel" id="view-review" aria-labelledby="tab-review" ?hidden=${this.view !== "review"}>
        ${ctx.data.measurements.length >= 500 ? html`<p class="muted small">${t.queueRange}</p>` : nothing}
        ${this.view !== "review" ? nothing : singles || groups || (ctx.admin && ctx.data.dismissed_identities?.length) ? html`<ss-pending-list .ctx=${ctx}></ss-pending-list>` : html`<p class="muted">${t.queueEmpty}</p>`}
      </div>
      ${ctx.admin ? html`<div role="tabpanel" id="view-settings" aria-labelledby="tab-settings" ?hidden=${this.view!=="settings"}>
        ${this.view==="settings" ? html`<ss-settings-page .ctx=${ctx} .hass=${this._hass}
          .initialEntry=${this.settings?.entryId || ""} .shortcut=${!!this.settings} .initialTab=${this.settings?.importOnce?"members":"devices"} .importOnce=${!!this.settings?.importOnce}></ss-settings-page>` : nothing}</div>` : nothing}`;
  }

  private dialogs() {
    const d = this.dialog, ctx = this.ctx;
    if (!d || !ctx) return nothing;
    switch (d.kind) {
      case "details": return html`<ss-details-dialog .ctx=${ctx} .token=${d.token} weighingId=${d.id}></ss-details-dialog>`;
      case "picker": return html`<ss-picker-dialog .ctx=${ctx} .token=${d.token} weighingId=${d.id}></ss-picker-dialog>`;
      case "directory": return html`<ss-directory-dialog .ctx=${ctx} .token=${d.token} provider=${d.provider} action=${d.action} .entryId=${d.entryId}></ss-directory-dialog>`;
      case "form": return html`<ss-member-form .choice=${d.choice} weighingId=${d.weighingId || ""} .ctx=${ctx} .token=${d.token} memberId=${d.memberId || ""}></ss-member-form>`;
      case "confirm": return html`<ss-confirm-dialog .ctx=${ctx} .token=${d.token} memberId=${d.memberId}></ss-confirm-dialog>`;
    }
  }

  protected override render() {
    if (!this.texts) return nothing;
    // Keyed by token: a new dialog is a new element, so it opens itself and starts from scratch.
    return html`${this.header()}<main>${this.body()}</main>${repeat(this.dialog ? [this.dialog] : [], (d) => d.token, () => this.dialogs())}`;
  }
}

declare global { interface HTMLElementTagNameMap { "smart-scale-panel": SmartScalePanel } }
