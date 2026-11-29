import {LitElement, css, html, nothing} from "lit";
import {customElement, property, state} from "lit/decorators.js";
import type {Ctx} from "./context";
import {shared} from "./styles";

declare const SMART_SCALE_MODEL_NAMES: Record<"en"|"zh-Hans",Record<string,string>>;
const names = SMART_SCALE_MODEL_NAMES;
type Model = string;
const requestUrl = "https://github.com/geek5nan/smart-scale-ha/issues/new?template=new_scale.yml";

@customElement("ss-scale-picker")
export class ScalePicker extends LitElement {
  static override styles = [shared, css`
    :host {display:block}
    label {display:block;margin-bottom:6px}
    [role=listbox] {display:grid}
    [role=option] {text-align:start;padding:10px;border-radius:8px}
    [aria-selected=true], [role=option]:hover {background:var(--tint)}
    a {color:var(--primary-color)}
  `];
  @property({attribute:false}) accessor ctx!: Ctx;
  @property({attribute:false}) accessor choose!: (model:Model)=>void;
  @state() private accessor open = false;
  @state() private accessor query = "";
  @state() private accessor active = -1;

  protected override render() {
    const t = this.ctx.t;
    const words = this.query.toLowerCase().trim().split(/\s+/);
    const labels = this.ctx.zh ? names["zh-Hans"] : names.en;
    const matches = (Object.keys(labels) as Model[]).filter(k => words.every(w =>
      (k+" "+names.en[k]+" "+names["zh-Hans"][k]).toLowerCase().includes(w)));
    const close = () => { this.active = -1; this.open = false; };
    return html`<div @focusout=${(e:FocusEvent) => { if (!(e.relatedTarget instanceof Node && this.renderRoot.contains(e.relatedTarget))) close(); }}>
      <label for="model-query">${t.addScale}</label>
      <div class="input"><input id="model-query" role="combobox" aria-autocomplete="list" aria-controls="models"
        aria-expanded=${this.open} aria-activedescendant=${this.open && matches[this.active] ? "model-"+matches[this.active] : nothing}
        autocomplete="off" placeholder=${t.searchScale} .value=${this.query}
        @click=${()=>this.open=true} @focus=${()=>this.open=true}
        @input=${(e:Event)=>{this.query=(e.target as HTMLInputElement).value;this.active=-1;this.open=true;}}
        @keydown=${(e:KeyboardEvent)=>{
          if (e.isComposing) return;
          if (e.key==="Escape" && this.open) { e.preventDefault(); e.stopPropagation(); close(); }
          if (e.key==="ArrowDown" || e.key==="ArrowUp") {
            e.preventDefault(); this.open=true;
            if(matches.length) this.active=(this.active<0 ? (e.key==="ArrowDown"?0:matches.length-1) : (this.active+(e.key==="ArrowDown"?1:-1)+matches.length)%matches.length);
          }
          if(e.key==="Enter" && this.open && (matches[this.active] || matches.length===1)) {
            e.preventDefault(); this.choose(matches[this.active] || matches[0]);
          }
        }}></div>
      <div id="models" role="listbox" aria-label=${t.addScale} ?hidden=${!this.open}>
        ${this.open ? matches.map((k,i)=>html`<button tabindex="-1" role="option" id=${"model-"+k} aria-selected=${this.active===i}
          @mousedown=${(e:Event)=>e.preventDefault()} @click=${()=>this.choose(k)}>${labels[k]}</button>`) : nothing}
      </div>
      ${this.open && !matches.length ? html`<p role="status">${t.noModel}</p><a href=${requestUrl} target="_blank" rel="noopener noreferrer">${t.requestModel}</a>` : nothing}
    </div>`;
  }
}
