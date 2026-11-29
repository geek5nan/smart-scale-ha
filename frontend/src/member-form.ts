import { css, html, nothing } from "lit";
import { customElement, property, query, state } from "lit/decorators.js";
import { fmt, monthName } from "./format";
import { shared } from "./styles";
import type { IdentityChoice, Member } from "./types";
import { ModalDialog } from "./widgets";

/** Add or edit a household member: name, sex, birth, height, reference weight, and links to scales. */
@customElement("ss-member-form")
export class MemberForm extends ModalDialog {
  static override styles = [shared, css`:host { display:contents; }
    .suggestion { display:flex; flex-direction:column; gap:4px; margin:0; font-size:14px; line-height:1.5; color:var(--muted); }`];

  @property() accessor memberId = "";   // empty for a new member
  @property() accessor weighingId = "";
  @property({ attribute: false }) accessor choice: IdentityChoice | undefined = undefined;
  @state() accessor error = "";
  @state() accessor saving = false;
  @query("form") accessor form!: HTMLFormElement;

  private member(): Partial<Member> {
    const m: Partial<Member> = this.memberId ? { ...(this.ctx.data.members || {})[this.memberId] } : { male: this.choice ? undefined : true, ...this.choice?.profile, name: this.choice?.name };
    if (m.birth_date && !m.birth_year) {
      const [y, mo] = m.birth_date.split("-").map(Number);
      m.birth_year = y; m.birth_month = mo;
    }
    return m;
  }

  /** A select per scale that keeps its own people (Xiaomi 8-electrode scale -> Mi Fitness member). */
  private links(m: Partial<Member>) {
    const f = this.ctx.t.form;
    return [...this.ctx.identityProviders()].map(([field, s]) => {
      const choices = { ...(s.link_choices || {}) };
      const selected = this.choice?.provider === field ? this.choice : undefined;
      const current = selected?.identity || m.identity_links?.[field];
      if (selected) choices[selected.identity] = selected.name;
      if (current && !choices[current]) choices[current] = current;  // keep a link whose name is not known here
      const empty = !Object.keys(choices).length;
      return html`<div class="field"><label class="label" for=${field}>${this.ctx.t.providers?.[field] || s.label}</label>
        <div class="input"><select id=${field} name=${field} data-link ?disabled=${empty}>
          <option value="">${f.noLink}</option>
          ${Object.entries(choices).map(([id, name]) => html`<option value=${id} ?selected=${current === id}>${field === "xiaomi_mi_fitness" ? this.ctx.xiaomiName(id, name) : name}</option>`)}
        </select></div>
        ${empty ? html`<span class="hint">${f.noLinkChoices}</span>` : nothing}</div>`;
    });
  }

  private async submit(ev: Event) {
    ev.preventDefault();
    const form = this.form;
    this.error = "";
    // Indexed access only: the Home Assistant frontend replaces the iterator of form collections,
    // so spreading form.elements (or iterating FormData) throws "Method not implemented" there.
    const fields = form.querySelectorAll<HTMLInputElement | HTMLSelectElement>("input, select");
    for (let i = 0; i < fields.length; i++) {
      if (fields[i].willValidate && !fields[i].checkValidity()) { fields[i].focus(); fields[i].reportValidity(); return; }
    }
    const raw = (name: string) => form.querySelector<HTMLInputElement>(`[name=${name}]`)?.value ?? "";
    const number = (name: string) => (raw(name) === "" ? null : Number(raw(name)));
    const sex = form.querySelector<HTMLInputElement>("[name=sex]:checked");
    const data: Record<string, unknown> = { name: raw("name").trim(), sex: sex ? sex.value : "male", birth_year: number("birth_year"),
      birth_month: number("birth_month"), height_cm: number("height_cm"), reference_weight_kg: number("reference_weight_kg") };
    const links = form.querySelectorAll<HTMLSelectElement>("select[data-link]");
    const patch: Record<string, string | null> = {};
    for (let i = 0; i < links.length; i++) {
      const link = links[i];
      if (!link.disabled && (link.value || null) !== (this.member().identity_links?.[link.name] || null))
        patch[link.name] = link.value || null;
    }
    data.identity_links = patch;
    this.saving = true;
    try {
      await this.ctx.actions.saveMember(this.memberId || null, data);
    } catch (err) {
      this.error = (err as Error).message || String(err);
    } finally {
      this.saving = false;
    }
  }

  protected body() {
    const t = this.ctx.t, f = t.form, m = this.member(), year = new Date().getFullYear();
    const latest = this.weighingId ? this.ctx.data.measurements.find(r => r.id === this.weighingId) : this.ctx.data.measurements.at(-1);
    const identity = latest?.ms3001_identity;
    const suggest = !this.choice && !this.memberId && latest && identity && !latest.ignored && !latest.person &&
      identity in (this.ctx.data.sources?.ms3001?.link_choices || {}) &&
      !Object.values(this.ctx.data.members).some(person => person.identity_links?.xiaomi_mi_fitness === identity);
    const sex = (value: string, label: string) => html`<input type="radio" name="sex" id=${`sex-${value}`} value=${value}
        required ?checked=${m.male !== undefined && (value === "male") === m.male}><label for=${`sex-${value}`}>${label}</label>`;
    return html`<form class="dlg" novalidate @submit=${(ev: Event) => this.submit(ev)}>
      <h3 id="dialog-title">${this.memberId ? t.edit : t.add}</h3>
      <div class="field"><label class="label" for="name">${f.name}</label>
        <div class="input"><input id="name" name="name" required maxlength="40" autocomplete="off" .value=${m.name || ""} ?autofocus=${!this.memberId}></div></div>
      <div class="field"><span class="label">${f.sex}</span><div class="radio" role="radiogroup" aria-label=${f.sex}>${sex("male", f.male)}${sex("female", f.female)}</div></div>
      <div class="pair">
        <div class="field"><label class="label" for="birth_year">${t.birthYearLabel}</label>
          <div class="input"><input id="birth_year" name="birth_year" type="number" inputmode="numeric" min="1900" max=${year} required
            placeholder=${f.year} .value=${String(m.birth_year ?? "")}></div></div>
        <div class="field"><label class="label" for="birth_month">${f.monthOptional}</label>
          <div class="input"><select id="birth_month" name="birth_month">
            <option value="">${f.monthNone}</option>
            ${[...Array(12).keys()].map((i) => html`<option value=${i + 1} ?selected=${m.birth_month === i + 1}>${monthName(i + 1, this.ctx.hass.language)}</option>`)}
          </select></div></div>
      </div>
      <div class="pair">
        <div class="field"><label class="label" for="height_cm">${f.height_cm}</label>
          <div class="input has-suffix"><input id="height_cm" name="height_cm" type="number" inputmode="decimal" step="0.5" min="50" max="250" required
            .value=${String(m.height_cm ?? "")}><span class="suffix">cm</span></div></div>
        <div class="field"><label class="label" for="reference_weight_kg">${f.reference_weight_kg}</label>
          <div class="input has-suffix"><input id="reference_weight_kg" name="reference_weight_kg" type="number" inputmode="decimal" step="0.1" min="2" max="300"
            .value=${String(m.reference_weight_kg ?? "")}><span class="suffix">kg</span></div></div>
      </div>
      <div class="hint muted small">${f.referenceHint}</div>
      ${!this.choice && !this.memberId && latest && !latest.person && !latest.ignored && latest.weight_kg >= 2 && latest.weight_kg <= 300
        ? html`<button type="button" class="btn text inline-action" @click=${() => {
          const input = this.form.querySelector<HTMLInputElement>('[name="reference_weight_kg"]');
          if (input) input.value = String(latest.weight_kg);
        }}>${t.useLatestWeight(fmt("weight", latest.weight_kg))}</button>` : nothing}
      ${this.links(m)}
      ${suggest ? html`<div class="suggestion"><span>${t.suggestIdentity(this.ctx.when(latest.measured_at), fmt("weight", latest.weight_kg), this.ctx.xiaomiName(identity, latest.person_name || ""))}</span>
        <button class="btn text inline-action" type="button" @click=${() => {
          const field = this.form.querySelector<HTMLSelectElement>('[name="xiaomi_mi_fitness"]');
          if (field) field.value = identity;
        }}>${t.useIdentity}</button></div>` : nothing}
      ${this.error ? html`<div class="form-error" role="alert">${this.error}</div>` : nothing}
      <div class="dlg-actions">
        ${this.memberId ? html`<button type="button" class="btn danger" @click=${() => this.ctx.actions.openConfirm(this.memberId)}>${t.remove}</button>` : nothing}
        <span class="spacer"></span>
        <button type="button" class="btn text" @click=${() => this.close()}>${t.cancel}</button>
        <button type="submit" class="btn filled ${this.saving ? "busy" : ""}">${t.save}</button>
      </div>
    </form>`;
  }
}

declare global { interface HTMLElementTagNameMap { "ss-member-form": MemberForm } }
