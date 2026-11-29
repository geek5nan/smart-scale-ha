import { age, when } from "./format";
import type { Data, Hass, IdentityChoice, Member, SourceInfo, Texts, Weighing } from "./types";

/** What the panel's components read, and the actions they ask the panel to take. */
export interface Actions {
  load(retries?: number): Promise<void>;
  assign(id: string, personId: string | null): Promise<void>;
  ignore(id: string, ignored: boolean): Promise<void>;
  readDirectory(entryId:string): void;
  openDirectory(provider:string, action:string, entryId?:string): void;
  openDetails(id: string): void;
  openPicker(id: string): void;
  openForm(memberId: string | null, weighingId?: string, choice?: IdentityChoice): void;
  openConfirm(memberId: string): void;
  removeMember(memberId: string): Promise<void>;
  saveMember(memberId: string | null, data: Record<string, unknown>): Promise<void>;
  closeDialog(token: number): void;
  call<T = unknown>(service: string, data: Record<string, unknown>, response?: boolean): Promise<T>;
  toast(message: string): void;
}

/**
 * A snapshot handed to every component. The panel makes a new one whenever the data or the
 * language changes, so components re-render exactly then and not on every Home Assistant update.
 */
export class Ctx {
  constructor(
    readonly hass: Hass,
    readonly t: Texts,
    readonly zh: boolean,
    readonly data: Data,
    readonly actions: Actions,
  ) {}

  get admin(): boolean { return !!this.hass.user?.is_admin; }

  identityProviders(): Map<string, SourceInfo> {
    const providers = new Map<string, SourceInfo>();
    for (const source of Object.values(this.data.sources)) {
      if (!source.identity_provider) continue;
      const previous = providers.get(source.identity_provider);
      const directory = source.directory_action || !previous?.directory_action ? source : previous;
      providers.set(source.identity_provider, { ...directory,
        link_choices: { ...previous?.link_choices, ...source.link_choices } });
    }
    return providers;
  }

  sourcesFor(provider: string) {
    return Object.values(this.data.sources).filter(s => s.identity_provider === provider);
  }

  people(): Record<string, string> { return this.data.people || {}; }

  member(personId: string | null | undefined): Member | undefined {
    return personId ? (this.data.members || {})[personId] : undefined;
  }

  /** The household member a weighing belongs to, if that member still exists. */
  owner(r: Weighing): string | null { return r.person && this.people()[r.person] ? r.person : null; }

  get pendingWeighings() { return this.data.measurements.filter(r => r.pending && !r.ignored).reverse(); }

  get unlinkedGroups() {
    const groups = new Map<string, { latest: Weighing; count: number }>();
    if (!this.admin) return groups;
    const dismissed = new Set(this.data.dismissed_identities);
    for (const r of this.data.measurements) {
      if (r.ms3001_identity && dismissed.has(r.ms3001_identity)) continue;
      if (r.pending || r.ignored || this.owner(r) || !r.ms3001_identity) continue;
      groups.set(r.ms3001_identity, { latest: r, count: (groups.get(r.ms3001_identity)?.count ?? 0) + 1 });
    }
    return groups;
  }

  xiaomiName(identity?: string | null, fallback = ""): string {
    if (!identity || !this.sourcesFor("xiaomi_mi_fitness").some(s=>s.unnamed_identities?.includes(identity))) return fallback;
    const [account, member] = identity.split(":");
    return member === "0" ? this.t.identityOwner(account.slice(-4)) : this.t.identityMember(member.slice(-4));
  }

  sourceLabel(r: Weighing): string {
    return this.t.sources[r.source] || this.data.sources?.[r.source]?.label || r.source || "";
  }

  when(iso: string, dateOnly = false): string { return when(iso, this.hass.language, this.t, dateOnly); }

  age(member: Member | null | undefined): number | null { return age(member); }

  weighingsOf(personId: string): Weighing[] { return this.data.measurements.filter((r) => this.owner(r) === personId); }

  /** Each member's latest weight on any scale, or their reference weight before the first weighing. */
  latestWeights(): Record<string, number> {
    const out: Record<string, number> = {};
    for (const [pid, m] of Object.entries(this.data.members || {})) if (m.reference_weight_kg) out[pid] = m.reference_weight_kg;
    for (const r of this.data.measurements) { const pid = this.owner(r); if (pid) out[pid] = r.weight_kg; }
    return out;
  }
}
