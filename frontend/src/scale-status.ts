import type { Ctx } from "./context";
import type { Hass, Scale } from "./types";

export function scaleStatus(ctx: Ctx, hass: Hass, scale: Scale): string {
  const t = ctx.t.st;
  const read = (id?: string) => id ? hass.states[id]?.state : undefined;
  const status = scale.status;
  const parts: string[] = [];
  if (status?.connected) {
    const value = read(status.connected);
    parts.push(value === "on" ? t.connected : value === "off" ? t.disconnected : t.unavailable);
  }
  const seen = read(status?.last_seen);
  if (seen && Number.isFinite(Date.parse(seen))) parts.push(t.seen(ctx.when(seen)));
  const battery = read(status?.battery);
  if (battery?.trim() && Number.isFinite(Number(battery))) parts.push(t.battery(battery));
  return parts.join(" · ") || t.noStatus;
}
