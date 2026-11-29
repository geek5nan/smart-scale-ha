import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type { Ctx } from "./context";
import { shared } from "./styles";
import type { Localize } from "./types";

const API = "config/config_entries/flow";
const POLL_MS = 1500;

/** One field of a step's form, as Home Assistant serialises a voluptuous schema. */
export interface FlowField {
  name: string;
  type?: string;
  required?: boolean;
  optional?: boolean;
  default?: unknown;
  options?: [string, string][] | Record<string, string>;
  selector?: Record<string, Record<string, unknown> | null>;
}

/** A config flow step as returned by Home Assistant's flow API. */
export interface Flow {
  flow_id: string;
  type: "form" | "menu" | "progress" | "progress_done" | "abort" | "create_entry" | "external" | string;
  step_id?: string;
  reason?: string;
  description?: string;
  errors?: Record<string, string> | null;
  data_schema?: FlowField[];
  description_placeholders?: Record<string, string> | null;
  menu_options?: string[] | Record<string, string>;
  progress_action?: string;
}

/** What a custom step renderer can do: submit input, and whether a request is in flight. */
export interface FlowApi { submit(input: Record<string, unknown>): void; busy: boolean }

/**
 * Runs a Smart Scale config flow (adding a scale, reconfiguring one, signing in again) inside the panel,
 * so no step sends the user to Home Assistant's integration page. Forms, menus, sign-in progress (the QR
 * code), errors and the final result are drawn from the integration's own translations, the same text
 * Home Assistant's dialog would show. Steps the panel draws its own way go through `custom`; menu steps
 * the caller already decided go through `auto`.
 */
@customElement("ss-flow")
export class FlowRunner extends LitElement {
  static override styles = [shared, css`
    :host { display:flex; flex-direction:column; gap:14px; }
    h4 { margin:0; font-size:16px; font-weight:500; }
    .desc p { margin:0 0 8px; line-height:1.5; color:var(--muted); }
    .desc a { color:var(--primary-color); }
    .desc img { display:block; width:min(240px, 100%); margin:8px auto; border-radius:12px; background:#fff; padding:8px; }
    .option { display:flex; align-items:flex-start; gap:12px; padding:10px 12px; margin:0 -12px; border-radius:14px; cursor:pointer; }
    .option:hover { background:var(--tint); }
    .option input { width:20px; height:20px; margin:1px 0 0; flex:none; accent-color:var(--primary-color); }
    .option .name { display:block; font-weight:500; }
    .option .hint, .field .hint { display:block; margin-top:2px; font-size:13px; line-height:1.45; color:var(--muted); }
    .actions { display:flex; gap:8px; justify-content:flex-end; align-items:center; }
    .result { line-height:1.5; }
  `];

  @property({ attribute: false }) accessor ctx!: Ctx;
  /** Body for starting a flow: {handler} to add, {handler, entry_id} to reconfigure. Ignored when flowId is set. */
  @property({ attribute: false }) accessor start: Record<string, unknown> | undefined = undefined;
  /** Continue a flow Home Assistant already opened (a re-authentication). */
  @property() accessor flowId = "";
  /** Menu choices made for the user: {step_id: option}. */
  @property({ attribute: false }) accessor auto: Record<string, string> = {};
  /** Steps drawn by the caller; return undefined to fall back to the generic form. */
  @property({ attribute: false }) accessor custom: ((flow: Flow, api: FlowApi) => TemplateResult | undefined) | undefined = undefined;
  /** Explicitly submitted edits, applied once to the defaults returned by HA. */
  @property({ attribute: false }) accessor sourceEdits: Record<string, boolean> | undefined = undefined;
  private editsSent = false;
  /** Called when the flow ends (abort or created entry). Return true when the caller shows the outcome itself. */
  @property({ attribute: false }) accessor finished: ((flow: Flow) => boolean | void) | undefined = undefined;
  /** The button under an outcome the runner shows; without it the button starts the flow again. */
  @property({ attribute: false }) accessor done: { label: string; action: () => void } | undefined = undefined;

  @state() accessor flow: Flow | undefined = undefined;
  @state() accessor busy = false;
  @state() accessor failure = "";
  @state() accessor values: Record<string, unknown> = {};
  private localize: Localize | undefined;
  private timer?: number;
  private live = "";   // the flow to cancel if the panel closes mid-way

  protected override firstUpdated() { void this.restart(); }

  override disconnectedCallback() {
    super.disconnectedCallback();
    clearTimeout(this.timer);
    const id = this.live;
    this.live = "";
    if (id && !this.flowId) this.ctx.hass.callApi("DELETE", `${API}/${encodeURIComponent(id)}`).catch(() => {});
  }

  /** Start over: a fresh flow from `start`, or the given flow. */
  async restart() {
    clearTimeout(this.timer);
    this.flow = undefined;
    await this.run(async () => {
      const hass = this.ctx.hass;
      this.localize = (await hass.loadBackendTranslation?.("config", "smart_scale")) || hass.localize;
      if (!this.isConnected) return;
      const first = this.flowId
        ? await hass.callApi<Flow>("GET", `${API}/${encodeURIComponent(this.flowId)}`)
        : await hass.callApi<Flow>("POST", API, this.start || { handler: "smart_scale" });
      if (!this.isConnected && !this.flowId && first.type !== "abort" && first.type !== "create_entry") {
        await hass.callApi("DELETE", `${API}/${encodeURIComponent(first.flow_id)}`);
        return;
      }
      await this.accept(first);
    });
  }

  private async run(action: () => Promise<void>) {
    this.busy = true;
    this.failure = "";
    try { await action(); }
    catch (e) { this.failure = (e as Error)?.message || this.ctx.t.settingsFallback; }
    finally { this.busy = false; }
  }

  private step(input?: Record<string, unknown>) {
    const path = `${API}/${encodeURIComponent(this.flow!.flow_id)}`;
    return this.ctx.hass.callApi<Flow>(input ? "POST" : "GET", path, input);
  }

  /** Submit input for the current step (also what custom renderers call). */
  submit = (input: Record<string, unknown>) => { void this.run(async () => this.accept(await this.step(input))); };

  private async accept(flow: Flow) {
    if (!this.isConnected) return;
    this.flow = flow;
    this.live = flow.type === "abort" || flow.type === "create_entry" ? "" : flow.flow_id;
    if (flow.type === "form") this.values = Object.fromEntries((flow.data_schema || [])
      .filter((f) => f.default !== undefined).map((f) => [f.name, f.default]));
    if (flow.type === "form" && flow.step_id === "sources" && this.sourceEdits && !this.editsSent &&
        !Object.keys(flow.errors || {}).length &&
        ["ble_enabled","cloud_enabled","upload_to_mi_fitness","read_directory_once"].every(k => k in this.values)) {
      this.editsSent = true;
      await this.accept(await this.step({...this.values, ...this.sourceEdits, read_directory_once:false}));
    } else if (flow.type === "menu" && flow.step_id && this.auto[flow.step_id]) {
      await this.accept(await this.step({ next_step_id: this.auto[flow.step_id] }));
    } else if (flow.type === "progress") {
      // The sign-in finishes on the phone; ask again until Home Assistant moves the flow on.
      this.timer = window.setTimeout(() => void this.run(async () => this.accept(await this.step())), POLL_MS);
    } else if (flow.type === "progress_done") {
      await this.accept(await this.step());
    } else if (flow.type === "abort" || flow.type === "create_entry") {
      if (this.finished?.(flow)) this.flow = undefined;
    }
  }

  private text(key: string, values?: Record<string, unknown> | null) {
    const full = `component.smart_scale.config.${key}`;
    const out = this.localize?.(full, values || undefined);
    return out && out !== full ? out : "";
  }

  /** The translations' Markdown, as far as they use it: paragraphs, links and images. */
  private markdown(source: string): TemplateResult {
    const inline = (line: string) => {
      const parts: unknown[] = [];
      let rest = line;
      for (let m = rest.match(/(!?)\[([^\]]*)\]\(([^)]+)\)/); m; m = rest.match(/(!?)\[([^\]]*)\]\(([^)]+)\)/)) {
        parts.push(rest.slice(0, m.index));
        parts.push(m[1] ? html`<img alt=${m[2]} src=${m[3]}>` : html`<a href=${m[3]} target=${m[3].startsWith("/") ? "" : "_blank"} rel="noreferrer">${m[2]}</a>`);
        rest = rest.slice((m.index || 0) + m[0].length);
      }
      parts.push(rest);
      return parts;
    };
    return html`<div class="desc">${source.split(/\n{2,}/).filter((p) => p.trim()).map((p) => html`<p>${inline(p.trim())}</p>`)}</div>`;
  }

  private field(step: string, f: FlowField) {
    const label = this.text(`step.${step}.data.${f.name}`) || f.name;
    const hint = this.text(`step.${step}.data_description.${f.name}`);
    const code = this.flow?.errors?.[f.name];
    const errorId = `error-${f.name}`;
    const error = code ? html`<span class="form-error" role="alert" id=${errorId}>${this.text(`error.${code}`) || code}</span>` : nothing;
    const set = (v: unknown) => { this.values = { ...this.values, [f.name]: v }; };
    const selector = f.selector ? Object.keys(f.selector)[0] : "";
    if (f.type === "boolean" || selector === "boolean") {
      return html`<label class="option"><input type="checkbox" aria-invalid=${code ? "true" : nothing} aria-describedby=${code ? errorId : nothing} .checked=${!!this.values[f.name]}
          @change=${(e: Event) => set((e.target as HTMLInputElement).checked)}>
        <span><span class="name">${label}</span>${hint ? html`<span class="hint">${hint}</span>` : nothing}${error}</span></label>`;
    }
    const options = f.type === "select" ? (Array.isArray(f.options) ? f.options : Object.entries(f.options || {}))
      : selector === "select" ? ((f.selector!.select?.options as (string | { value: string; label: string })[]) || [])
        .map((o) => (typeof o === "string" ? [o, o] : [o.value, o.label]) as [string, string]) : null;
    const control = options
      ? html`<select id=${f.name} aria-invalid=${code ? "true" : nothing} aria-describedby=${code ? errorId : nothing} @change=${(e: Event) => set((e.target as HTMLSelectElement).value)}>
          ${f.required && this.values[f.name] === undefined ? html`<option value="" selected disabled></option>` : nothing}
          ${options.map(([v, l]) => html`<option value=${v} ?selected=${this.values[f.name] === v}>${l}</option>`)}</select>`
      : html`<input id=${f.name} aria-invalid=${code ? "true" : nothing} aria-describedby=${code ? errorId : nothing} type=${selector === "text" && f.selector!.text?.type === "password" ? "password"
            : f.type === "integer" || f.type === "float" || selector === "number" ? "number" : "text"}
          .value=${String(this.values[f.name] ?? "")} ?required=${!!f.required} autocomplete="off"
          @input=${(e: Event) => set((e.target as HTMLInputElement).value)}>`;
    return html`<div class="field"><label class="label" for=${f.name}>${label}</label><div class="input">${control}</div>
      ${hint ? html`<span class="hint">${hint}</span>` : nothing}${error}</div>`;
  }

  protected override render() {
    const t = this.ctx.t, flow = this.flow;
    if (!flow) return this.failure ? html`<p class="form-error" role="alert">${this.failure}</p>
        <div class="actions"><button class="btn text" @click=${() => this.restart()}>${t.retry}</button></div>`
      : html`<p class="muted" role="status">${t.loadingDirectory}</p>`;
    const step = flow.step_id || "", values = flow.description_placeholders;
    const custom = this.custom?.(flow, { submit: this.submit, busy: this.busy });
    if (custom) return html`${custom}${this.failure ? html`<p class="form-error" role="alert">${this.failure}</p>` : nothing}`;
    const title = this.text(`step.${step}.title`, values), desc = this.text(`step.${step}.description`, values);
    const head = html`${title ? html`<h4>${title}</h4>` : nothing}${desc ? this.markdown(desc) : nothing}`;
    const error = [flow.errors?.base ? this.text(`error.${flow.errors.base}`) || flow.errors.base : "", this.failure]
      .filter(Boolean).map((e) => html`<p class="form-error" role="alert">${e}</p>`);
    if (flow.type === "menu") {
      const options = Array.isArray(flow.menu_options) ? flow.menu_options : Object.keys(flow.menu_options || {});
      return html`${head}<div class="picker">${options.map((o) => html`<button class="pick" ?disabled=${this.busy}
          @click=${() => this.submit({ next_step_id: o })}><span class="who">${this.text(`step.${step}.menu_options.${o}`, values) || o}</span></button>`)}</div>${error}`;
    }
    if (flow.type === "progress") {
      const progress = this.text(`progress.${flow.progress_action}`, values);
      return html`${title ? html`<h4>${title}</h4>` : nothing}${progress ? this.markdown(progress) : nothing}
        ${values?.image && !progress.includes(values.image) ? html`<div class="desc"><img alt="" src=${values.image}></div>` : nothing}${error}`;
    }
    if (flow.type === "abort" || flow.type === "create_entry") {
      const message = flow.type === "abort" ? this.text(`abort.${flow.reason}`, values) || flow.reason
        : this.text(`create_entry.${flow.description || "default"}`, values) || t.saved;
      return html`<div class="result">${this.markdown(message || "")}</div>
        <div class="actions"><button class="btn tonal" @click=${() => (this.done ? this.done.action() : this.restart())}>
          ${this.done?.label || t.flowAgain}</button></div>`;
    }
    if (flow.type === "form") {
      return html`${head}<form @submit=${(e: Event) => { e.preventDefault(); this.submit(this.values); }}>
          <div class="dlg" style="padding:0;gap:12px">${(flow.data_schema || []).map((f) => this.field(step, f))}</div>
          ${error}
          <div class="actions" style="margin-top:12px"><button class="btn filled" ?disabled=${this.busy}>${t.flowNext}</button></div>
        </form>`;
    }
    return html`${head}${error}`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-flow": FlowRunner } }
