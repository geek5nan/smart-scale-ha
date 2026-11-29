/** The slice of Home Assistant's frontend object the panel uses. */
export interface Hass {
  language: string;
  user?: { is_admin: boolean };
  states: Record<string, { state: string; last_changed?: string; attributes: Record<string, unknown> }>;
  /** Loads an integration's backend translations and resolves to a localize function that has them. */
  loadBackendTranslation?(category: string, integration?: string, configFlow?: boolean): Promise<Localize>;
  localize?: Localize;
  callApi<T>(method: string, path: string, data?: Record<string,unknown>): Promise<T>;
  callWS<T>(message: Record<string, unknown>): Promise<T>;
  connection: { subscribeEvents(callback: (event: unknown) => void, eventType: string): Promise<() => void> };
}

export type Localize = (key: string, values?: Record<string, unknown>) => string;

export type Metrics = Record<string, number | undefined>;

/** One weighing from any scale, as smart_scale.list_measurements returns it. */
export interface Weighing {
  id: string;
  source: string;
  measured_at: string;
  weight_kg: number;
  person: string | null;
  person_name?: string | null;
  ms3001_identity?: string | null;
  pending: boolean;
  ignored?: boolean;
  stored?: boolean;            // kept in Home Assistant's own store (scales without on-device identity)
  quality?: "ok" | "suspicious" | "missing";
  metrics: Metrics & { method?: string };
  match?: { reason: string; distance_kg?: number | null };
}

export interface Member {
  name: string;
  male: boolean;
  birth_date?: string;
  birth_year?: number;
  birth_month?: number;
  height_cm?: number;
  reference_weight_kg?: number;
  identity_links?: Record<string, string>;
  [link: string]: unknown;     // e.g. ms3001_person: the member's identity on a scale
}

/** What a weighing source tells the panel: how members link to it. */
export interface IdentityChoice {
  provider: string;
  identity: string;
  name: string;
  profile?: Partial<Pick<Member, "male" | "birth_year" | "birth_month" | "height_cm" | "reference_weight_kg">>;
}

export interface SourceInfo {
  label?: string;
  identity_provider?: string;
  directory_action?: string;
  account_settings?: {provider:string; status_action:string; logout_action:string; login_step?:string};
  config_entry_id?: string;
  unnamed_identities?: string[];
  link_choices?: Record<string, string>;
  claim?: boolean;
  ble_enabled?: boolean;
  /** The Mi Fitness side: on or off, the account in use (last four digits), the last sync, and a pending sign-in. */
  cloud?: { directory_saved?: boolean; enabled: boolean; upload: boolean; account?: string | null; last_sync?: string | null; error?: string | null; reauth: boolean };
}

/** A scale device and the entities its state is read from. */
export interface Scale {
  id: string;
  name: string;
  model?: string;
  entry_id?: string;
  reconfigurable?: boolean;
  removal?: "device" | "entry" | null;
  status?: { connected?: string; last_seen?: string; battery?: string };
}

export interface Data {
  dismissed_identities?: string[];
  scales?: Scale[];
  measurements: Weighing[];
  people: Record<string, string>;
  members: Record<string, Member>;
  sources: Record<string, SourceInfo>;
}

/** Everything the scale reported for one weighing (smart_scale.get_measurement). */
export interface Details {
  parameters?: Record<string, number>;
  report_source?: string;
  impedance?: number[];
  quality?: string;
  match?: { reason: string; distance_kg?: number | null };
  profile_written?: string;
  battery?: number;
}

/** Text from i18n/<language>.json; strings with "{0}" become functions of their arguments. */
export type Texts = any;
