import {LitElement, html, nothing} from "lit";
import {customElement, property, state} from "lit/decorators.js";
import type {Ctx} from "./context";
import {shared} from "./styles";

interface Person {id:string; name:string; current_name:string}
type Mode = "list"|"add"|"rename"|"remove";
@customElement("ss-virtual-members")
export class VirtualMembers extends LitElement {
  static override styles = shared;
  @property({attribute:false}) accessor ctx!: Ctx;
  @property() accessor entryId = "";
  @state() private accessor people:Person[]=[];
  @state() private accessor mode:Mode="list";
  @state() private accessor person:Person | undefined;
  @state() private accessor busy=false;
  @state() private accessor error="";
  protected override firstUpdated(){void this.refresh();}
  private async refresh(){
    this.busy=true; this.error="";
    try {this.people=(await this.ctx.actions.call<{members:Person[]}>("list_virtual_members",{entry_id:this.entryId},true)).members;}
    catch(e){this.error=(e as Error).message || this.ctx.t.settingsFallback;}
    finally{this.busy=false;}
  }
  private edit(mode:Mode,person?:Person){this.mode=mode;this.person=person;this.error="";}
  private async save(e:SubmitEvent){
    e.preventDefault();
    if(this.busy || this.mode==="list")return;
    this.busy=true;this.error="";
    try{
      const form=e.currentTarget as HTMLFormElement;
      const fields=form.querySelectorAll<HTMLInputElement | HTMLSelectElement>("input[name], select[name]");
      const data:Record<string,unknown>={};
      // HA's form iterators are unavailable in some frontend versions.
      for(let i=0;i<fields.length;i++){
        const field=fields[i];
        data[field.name]=field.name==="sex" || field.type==="number" ? Number(field.value) : field.value;
      }
      if(this.person) Object.assign(data,{person_id:this.person.id,expected_name:this.person.current_name});
      const result=await this.ctx.actions.call<{verified:boolean}>(this.mode+"_virtual_member",{...data,entry_id:this.entryId},true);
      if(!result.verified) throw Error(this.ctx.t.settingsFallback);
      this.ctx.actions.toast(this.ctx.t.saved);
      this.edit("list");await this.refresh();await this.ctx.actions.load();
    }catch(err){this.error=(err as Error).message || this.ctx.t.settingsFallback;}
    finally{this.busy=false;}
  }
  protected override render(){
    const t=this.ctx.t, f=t.form;
    return html`<h4>${t.cloudPeople}</h4>
      ${this.error?html`<p role="alert">${this.error}</p>`:nothing}
      ${this.mode==="list"?html`
        ${!this.busy&&!this.error&&!this.people.length?html`<p>${t.emptyDirectory}</p>`:nothing}
        ${this.people.map(p=>html`<div>${p.name} <button class="btn text" ?disabled=${this.busy} @click=${()=>this.edit("rename",p)}>${t.renameCloud}</button>
          <button class="btn text" ?disabled=${this.busy} @click=${()=>this.edit("remove",p)}>${t.remove}</button></div>`)}
        <button class="btn tonal" ?disabled=${this.busy} @click=${()=>this.edit("add")}>${t.addCloud}</button>
        <button class="btn text" ?disabled=${this.busy} @click=${()=>this.refresh()}>${t.refreshCloud}</button>`:
        html`<form class="dlg" @submit=${this.save}>
        ${this.mode==="remove"?html`<p>${t.confirmCloudRemove(this.person?.name)}</p>`:
        html`<label>${f.name}<div class="input"><input name="name" required .value=${this.person?.current_name||""}></div></label>`}
        ${this.mode==="add"?html`
          <label>${f.sex}<div class="input"><select name="sex" required><option value=""></option><option value="1">${f.male}</option><option value="2">${f.female}</option></select></div></label>
          <label>${t.birthday}<div class="input"><input name="birthday" type="date" required></div></label>
          <label>${f.height_cm} (cm)<div class="input"><input name="height" type="number" min="1" required></div></label>
          <label>${t.targetKg}<div class="input"><input name="target_kg" type="number" min="0.1" step="0.1" required></div></label>`:nothing}
        <div class="dlg-actions"><button type="button" class="btn text" ?disabled=${this.busy} @click=${()=>this.edit("list")}>${t.cancel}</button>
        <button class="btn filled" ?disabled=${this.busy}>${this.mode==="remove"?t.confirmRemoveCloud:t.save}</button></div></form>`}`;
  }
}
