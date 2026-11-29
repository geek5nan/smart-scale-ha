// Smart Scale sidebar panel: household members, their trends, and weighings waiting for an owner.
// Data comes from the smart_scale.list_measurements / assign_measurement / *_member actions.
import { LitElement, html, nothing } from "lit";
import { customElement, state } from "lit/decorators.js";
import { repeat } from "lit/directives/repeat.js";
import { Ctx, type Actions } from "./context";
import "./confirm-dialog";
import "./details-dialog";
import { icon } from "./format";
import "./history-list";
import { languageOf, loadTexts } from "./i18n";
import "./member-card";
import "./member-form";
import "./pending-list";
import "./picker-dialog";
import "./directory-dialog";
import "./source-settings";
import { shared, tokens } from "./styles";
import type { Data, Hass, IdentityChoice, Texts } from "./types";

type Dialog =
  | { kind: "details" | "picker"; id: string; token: number }
  | { kind: "settings"; entry: string; importOnce: boolean; token: number }
  | { kind: "directory"; provider: string; action: string; token: number }
  | { kind: "form"; weighingId?: string; choice?: IdentityChoice; memberId: string | null; token: number }
  | { kind: "confirm"; memberId: string; token: number };

const integrationPath = "/config/integrations/integration/smart_scale";

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

@customElement("smart-scale-panel")
export class SmartScalePanel extends LitElement implements Actions {
  static override styles = [tokens, shared];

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
    this._hass = hass;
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
    const weighingId = this.dialog?.kind === "form" ? this.dialog.weighingId : undefined;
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
  closeDialog(token: number) { if (this.dialog?.token === token) this.dialog = null; }

  // ---- rendering --------------------------------------------------------------------------

  private openSettings(entry: string, importOnce = false) {
    this.dialog = {kind:"settings", entry, importOnce, token:++this.tokens};
  }

  private header() {
    const t = this.texts;
    return html`<header>
      ${this.narrow ? html`<button class="iconbtn" aria-label="Menu"
        @click=${() => this.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }))}>${icon("menu")}</button>` : nothing}
      <h1>${t.title}</h1>
      ${this.ctx?.admin ? html`<button class="btn tonal" popovertarget="scale-settings">${t.settings}</button>
        <nav id="scale-settings" popover aria-label=${t.settings}>
          ${this.ctx.data.sources.ms3001?.config_entry_id ? html`<button @click=${() => {
            this.shadowRoot?.querySelector<HTMLElement>("#scale-settings")?.hidePopover();
            this.openSettings(this.ctx!.data.sources.ms3001.config_entry_id!);
          }}>${t.sourceSettings}</button>` : nothing}
          <a href=${integrationPath}>${t.integrationSettings}</a>
          ${(this.ctx.data.scales || []).map(scale => html`<a href=${`/config/devices/device/${encodeURIComponent(scale.id)}`}>${scale.name}</a>`)}
        </nav>` : nothing}
      ${this.ctx?.admin && Object.keys(this.ctx.people()).length ? html`<button class="btn tonal" @click=${() => this.openForm(null)}>${icon("plus")}<span class="header-add-label">${t.add}</span></button>` : nothing}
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
    const pending = people.length && ctx.data.measurements.some((r) => r.pending && !r.ignored);
    const directoryButtons = ctx.admin ? [...ctx.identityProviders()].map(([provider, source]) => {
      const name = t.providers[provider] || source.label;
      if (source.directory_action) return html`<button class="btn tonal" @click=${() => {
        this.dialog = {kind: "directory", provider, action: source.directory_action!, token: ++this.tokens};
      }}>${t.fromDirectory(name)}</button>`;
      return source.config_entry_id ? html`<button class="btn tonal" @click=${() => this.openSettings(source.config_entry_id!, true)}>${t.fromDirectory(name)}</button>` : nothing;
    }) : nothing;
    return html`${pending ? html`<section><ss-pending-list .ctx=${ctx}></ss-pending-list></section>` : nothing}
      <section><div class="section-head"><h2>${t.members}</h2>${people.length ? directoryButtons : nothing}</div>
        ${people.length ? html`<div class="members">${repeat(people, (pid) => pid, (pid) =>
            html`<ss-member-card .ctx=${ctx} personId=${pid}></ss-member-card>`)}</div>`
          : html`<div class="card empty">${icon("account")}<b>${ctx.data.measurements.length ? t.recordsReady : t.noMembers}</b><span class="muted">${ctx.data.sources?.ms3001 && !ctx.data.measurements.length ? t.xiaomiFirstWeighing : ctx.data.measurements.at(-1)?.ms3001_identity ? t.linkFirstHint : t.noMembersHint}</span>
            ${ctx.admin ? html`<div class="member-actions"><button class="btn filled" @click=${() => this.openForm(null)}>${icon("plus")}${t.addFirst}</button>${directoryButtons}</div>` : nothing}</div>`}
      </section>
      <section><ss-history-list .ctx=${ctx}></ss-history-list></section>`;
  }

  private dialogs() {
    const d = this.dialog, ctx = this.ctx;
    if (!d || !ctx) return nothing;
    switch (d.kind) {
      case "details": return html`<ss-details-dialog .ctx=${ctx} .token=${d.token} weighingId=${d.id}></ss-details-dialog>`;
      case "picker": return html`<ss-picker-dialog .ctx=${ctx} .token=${d.token} weighingId=${d.id}></ss-picker-dialog>`;
      case "settings": return html`<ss-source-settings .ctx=${ctx} .token=${d.token} .entryId=${d.entry} .importOnce=${d.importOnce}></ss-source-settings>`;
      case "directory": return html`<ss-directory-dialog .ctx=${ctx} .token=${d.token} provider=${d.provider} action=${d.action}></ss-directory-dialog>`;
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
