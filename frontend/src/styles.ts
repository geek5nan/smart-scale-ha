import { css } from "lit";

/** Theme-derived tokens; set on the panel and inherited by every component inside it. */
export const tokens = css`
  :host {  display:block; min-height:100vh; background:var(--primary-background-color); color:var(--primary-text-color);
    font-family:var(--ha-font-family-body, var(--paper-font-body1_-_font-family, Roboto, system-ui, sans-serif));
    -webkit-font-smoothing:antialiased; --radius:var(--ha-card-border-radius, 12px); --gap:16px;
    --tint:color-mix(in srgb, var(--primary-color) 12%, transparent); --tint-strong:color-mix(in srgb, var(--primary-color) 22%, transparent);
    --muted:var(--secondary-text-color); --line:var(--divider-color); --surface:var(--card-background-color, var(--ha-card-background)); }
  @media (max-width:600px) { :host { --gap:12px; } }
`;

/** Classes shared by the panel's components (each component adopts the same stylesheet). */
export const shared = css`


  * { box-sizing:border-box; }
  .icon { width:20px; height:20px; fill:currentColor; flex:none; }
  header { position:sticky; top:0; z-index:2; display:flex; align-items:center; gap:8px; height:var(--header-height, 56px); padding:0 12px 0 16px;
    background:var(--app-header-background-color, var(--primary-color)); color:var(--app-header-text-color, var(--text-primary-color, #fff));
    border-bottom:var(--app-header-border-bottom, none); }
  header h1 { flex:1; margin:0; font-size:20px; font-weight:400; letter-spacing:.01em; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  header .iconbtn { color:inherit; }
  main { max-width:1180px; margin:0 auto; padding:var(--gap) var(--gap) 48px; display:flex; flex-direction:column; gap:28px; }
  .member-actions { display:flex; flex-wrap:wrap; justify-content:center; gap:8px; margin-top:8px; }
  a.btn { text-decoration:none; }
  .section-head { display:flex; align-items:center; gap:12px; margin:0 4px 12px; min-height:32px; }
  h2 { margin:0; font-size:15px; font-weight:500; color:var(--muted); letter-spacing:.02em; flex:1; }
  .card { background:var(--surface); border-radius:var(--radius); border:var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--line));
    box-shadow:var(--ha-card-box-shadow, none); }
  .muted { color:var(--muted); }
  .small { font-size:12px; }
  .num { font-variant-numeric:tabular-nums; }
  button { font:inherit; color:inherit; background:none; border:0; padding:0; cursor:pointer; -webkit-tap-highlight-color:transparent; }
  button:focus-visible, input:focus-visible, select:focus-visible { outline:2px solid var(--primary-color); outline-offset:2px; }
  button[disabled] { opacity:.5; cursor:default; }
  .iconbtn { display:inline-grid; place-items:center; width:40px; height:40px; border-radius:50%; color:var(--muted); transition:background .15s; }
  .iconbtn:hover { background:color-mix(in srgb, currentColor 10%, transparent); }
  .btn { display:inline-flex; align-items:center; justify-content:center; gap:6px; height:36px; padding:0 16px; border-radius:18px; font-weight:500; font-size:14px;
    transition:background .15s, box-shadow .15s, transform .1s; white-space:nowrap; }
  .btn:active:not([disabled]) { transform:scale(.97); }
  .btn.filled { background:var(--primary-color); color:var(--text-primary-color, #fff); }
  .btn.filled:hover { box-shadow:0 1px 3px rgba(0,0,0,.25); }
  .btn.tonal { background:var(--tint); color:var(--primary-color); }
  .btn.tonal:hover { background:var(--tint-strong); }
  .btn.text { color:var(--primary-color); padding:0 12px; }
  .btn.text:hover { background:var(--tint); }
  .btn.inline-action { align-self:flex-start; justify-self:start; margin-left:-12px; max-width:calc(100% + 12px);
    height:auto; min-height:36px; padding:6px 12px; white-space:normal; text-align:left; }
  .btn.danger { color:var(--error-color, #db4437); padding:0 12px; }
  .btn.danger:hover { background:color-mix(in srgb, var(--error-color, #db4437) 10%, transparent); }
  header .btn.tonal { background:color-mix(in srgb, currentColor 16%, transparent); color:inherit; }
  .busy { position:relative; color:transparent !important; pointer-events:none; }
  .busy::after { content:""; position:absolute; inset:0; margin:auto; width:16px; height:16px; border-radius:50%;
    border:2px solid var(--primary-color); border-right-color:transparent; animation:spin .7s linear infinite; }
  .btn.filled.busy::after { border-color:var(--text-primary-color, #fff); border-right-color:transparent; }
  @keyframes spin { to { transform:rotate(360deg); } }

  .avatar { display:inline-grid; place-items:center; width:40px; height:40px; border-radius:50%; flex:none; font-weight:500; font-size:17px;
    background:var(--tint-strong); color:var(--primary-color); }
  .avatar.sm { width:24px; height:24px; font-size:12px; }
  .avatar.ghost { background:color-mix(in srgb, var(--muted) 18%, transparent); color:var(--muted); }

  /* Pending weighings */
  .pending { border-color:color-mix(in srgb, var(--warning-color, #ffa600) 45%, var(--line)); overflow:hidden; }
  .pending-head { display:flex; gap:12px; align-items:center; padding:14px 16px; background:color-mix(in srgb, var(--warning-color, #ffa600) 10%, transparent); }
  .pending-head .icon { color:var(--warning-color, #ffa600); width:24px; height:24px; }
  .pending-head b { display:block; font-weight:500; }
  .pending-item { display:flex; flex-wrap:wrap; align-items:center; gap:12px 20px; padding:14px 16px; border-top:1px solid var(--line); }
  .pending-item .what { min-width:150px; flex:1; }
  .pending-item .kg { font-size:22px; font-weight:400; }
  .pending-item .identity { font-size:16px; font-weight:500; }
  .chips { display:flex; flex-wrap:wrap; gap:8px; }
  .chip { display:inline-flex; align-items:center; gap:6px; height:32px; padding:0 12px 0 4px; border-radius:16px; border:1px solid var(--line);
    font-size:14px; transition:background .15s, border-color .15s; }
  .chip:hover { background:var(--tint); border-color:transparent; }
  .chip.suggested { background:var(--tint); border-color:color-mix(in srgb, var(--primary-color) 50%, transparent); }
  .chip .hint { font-size:11px; color:var(--primary-color); }
  .chip.ignore { padding:0 12px 0 8px; color:var(--muted); border-style:dashed; }
  .chip.ignore .icon { width:16px; height:16px; }
  .badge { display:inline-flex; align-items:center; height:20px; padding:0 8px; border-radius:10px; font-size:11px; font-weight:500;
    background:color-mix(in srgb, var(--muted) 14%, transparent); color:var(--muted); white-space:nowrap; }
  .badge.warn { background:color-mix(in srgb, var(--warning-color, #ffa600) 16%, transparent); color:var(--primary-text-color); }

  /* Member cards */
  .members { display:grid; grid-template-columns:repeat(auto-fill, minmax(min(100%, 360px), 1fr)); gap:var(--gap); }
  .member { padding:16px; display:flex; flex-direction:column; gap:16px; }
  .member-head { display:flex; align-items:center; gap:12px; }
  .member-head .who { flex:1; min-width:0; }
  .member-head .name { font-size:17px; font-weight:500; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .member-head .iconbtn { margin:-8px -8px -8px 0; }
  .heroes { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
  .hero .label { font-size:12px; color:var(--muted); }
  .hero .value { font-size:34px; line-height:1.15; font-weight:400; letter-spacing:-.01em; }
  .hero .unit { font-size:15px; color:var(--muted); margin-left:3px; letter-spacing:0; }
  .delta { font-size:12px; color:var(--muted); margin-top:2px; }
  .tiles { display:grid; grid-template-columns:repeat(auto-fit, minmax(92px, 1fr)); gap:8px; }
  .tile { padding:8px 10px; border-radius:10px; background:color-mix(in srgb, var(--muted) 8%, transparent); }
  .tile .label { font-size:11px; line-height:1.3; color:var(--muted); }
  .tile .value { font-size:15px; margin-top:2px; }
  .chart-bar { display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap; }
  .seg { display:inline-flex; padding:2px; border-radius:18px; background:color-mix(in srgb, var(--muted) 10%, transparent); }
  .seg button { height:28px; padding:0 12px; border-radius:14px; font-size:13px; color:var(--muted); transition:background .15s, color .15s; }
  .seg button[aria-pressed=true] { background:var(--surface); color:var(--primary-text-color); box-shadow:0 1px 2px rgba(0,0,0,.18); }
  .seg.quiet { background:none; }
  .seg.quiet button[aria-pressed=true] { background:var(--tint); color:var(--primary-color); box-shadow:none; }
  .chart { position:relative; height:140px; margin-top:4px; touch-action:pan-y; }
  .chart .plot { position:absolute; top:0; bottom:0; left:40px; right:0; }
  .chart svg { position:absolute; inset:0; width:100%; height:100%; overflow:visible; }
  .chart .axis { position:absolute; left:0; width:34px; text-align:right; font-size:11px; color:var(--muted); line-height:1; transform:translateY(-50%); }
  .chart .dates { position:absolute; left:40px; right:0; bottom:-20px; display:flex; justify-content:space-between; font-size:11px; color:var(--muted); }
  .chart .cross { position:absolute; top:0; bottom:0; width:1px; background:var(--line); display:none; pointer-events:none; }
  .chart .dot { position:absolute; width:10px; height:10px; margin:-5px 0 0 -5px; border-radius:50%; background:var(--primary-color);
    box-shadow:0 0 0 2px var(--surface); display:none; pointer-events:none; }
  .chart .tip { position:absolute; top:-8px; transform:translate(-50%, -100%); padding:6px 10px; border-radius:8px; font-size:12px; white-space:nowrap;
    background:var(--primary-text-color); color:var(--surface); pointer-events:none; display:none; box-shadow:0 2px 8px rgba(0,0,0,.2); }
  .chart .tip b { font-size:14px; font-weight:500; display:block; }
  .chart-wrap { padding-bottom:20px; }
  .chart-empty { height:140px; display:grid; place-items:center; color:var(--muted); font-size:13px; border-radius:10px;
    background:repeating-linear-gradient(135deg, transparent 0 8px, color-mix(in srgb, var(--muted) 6%, transparent) 8px 9px); }

  /* History */
  .filters { display:flex; gap:8px; overflow-x:auto; scrollbar-width:none; margin:0 4px 12px; padding:2px 0; }
  .filter { flex:none; height:32px; padding:0 14px; border-radius:16px; border:1px solid var(--line); font-size:13px; color:var(--muted); transition:background .15s; }
  .filter:hover { background:var(--tint); }
  .filter[aria-pressed=true] { background:var(--tint-strong); border-color:transparent; color:var(--primary-color); font-weight:500; }
  .rows { overflow:hidden; }
  /* The owner track shrinks (min 0) so a long name never pushes the readings or the details action out of the row. */
  .row { display:grid; grid-template-columns:minmax(104px, max-content) minmax(0, 1fr) max-content 84px 64px minmax(0, max-content) 40px; align-items:center; gap:12px;
    padding:10px 16px; border-top:1px solid var(--line); font-size:14px; }
  .row:first-child { border-top:0; }
  .row:not(.head) { cursor:pointer; transition:background .15s; }
  .row:not(.head):hover { background:color-mix(in srgb, var(--muted) 6%, transparent); }
  .row.head { padding-top:8px; padding-bottom:8px; cursor:default; }
  .row .badge { flex:none; }
  .row .lbl { display:none; }
  .row .c-owner { display:flex; align-items:center; gap:4px; min-width:0; }
  .row .owner { justify-self:start; display:inline-flex; align-items:center; gap:8px; height:32px; padding:0 10px 0 4px; margin-left:-4px; border-radius:16px;
    transition:background .15s; max-width:100%; min-width:0; }
  .row .owner:hover { background:var(--tint); }
  .row .owner span { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .row .right { text-align:right; }
  .row .c-more .iconbtn { width:36px; height:36px; }
  .more { display:flex; justify-content:center; padding:8px; border-top:1px solid var(--line); }

  /* Empty and loading */
  .empty { padding:40px 24px; text-align:center; display:flex; flex-direction:column; align-items:center; gap:8px; }
  .empty > .icon { width:48px; height:48px; color:var(--muted); opacity:.6; }
  .empty b { font-weight:500; font-size:16px; }
  .skeleton { height:340px; border-radius:var(--radius); background:linear-gradient(90deg, var(--surface) 0%, color-mix(in srgb, var(--muted) 10%, var(--surface)) 50%, var(--surface) 100%);
    background-size:200% 100%; animation:shimmer 1.4s ease-in-out infinite; border:1px solid var(--line); }
  @keyframes shimmer { from { background-position:100% 0; } to { background-position:-100% 0; } }
  .error-card { padding:16px; display:flex; align-items:center; gap:12px; color:var(--error-color, #db4437); }
  .error-card span { flex:1; }

  /* Dialogs */
  dialog { border:0; padding:0; border-radius:28px; width:min(440px, calc(100vw - 32px)); max-height:calc(100vh - 48px);
    background:var(--surface); color:var(--primary-text-color); box-shadow:0 12px 40px rgba(0,0,0,.3); }
  dialog::backdrop { background:rgba(0,0,0,.45); }
  dialog:focus { outline:none; }
  dialog[open] { animation:pop .18s ease-out; }
  @keyframes pop { from { opacity:0; transform:translateY(8px) scale(.98); } }
  .dlg { padding:24px; display:flex; flex-direction:column; gap:20px; }
  .dlg h3 { margin:0; font-size:22px; font-weight:400; }
  .dlg p { margin:0; color:var(--muted); line-height:1.5; }
  .dlg-actions { display:flex; align-items:center; gap:8px; justify-content:flex-end; }
  .dlg-actions .spacer { flex:1; }
  .field { display:flex; flex-direction:column; gap:6px; }
  .field > .label { font-size:12px; color:var(--muted); font-weight:500; }
  .field .hint { font-size:12px; color:var(--muted); }
  .pair { display:grid; grid-template-columns:1fr 1fr; gap:12px; align-items:end; }
  .input { position:relative; display:flex; align-items:center; }
  .input input, .input select { width:100%; height:48px; padding:0 14px; border-radius:12px; font:inherit; font-size:16px; color:var(--primary-text-color);
    background:color-mix(in srgb, var(--muted) 8%, transparent); border:1px solid transparent; transition:border-color .15s, background .15s; appearance:none; -moz-appearance:textfield; }
  .input input::-webkit-inner-spin-button, .input input::-webkit-outer-spin-button { -webkit-appearance:none; margin:0; }
  .input input:hover, .input select:hover { border-color:var(--line); }
  .input input:focus, .input select:focus { outline:none; border-color:var(--primary-color); background:transparent; }
  .input .suffix { position:absolute; right:14px; color:var(--muted); pointer-events:none; }
  .input.has-suffix input { padding-right:44px; }
  .input select:disabled { opacity:.55; cursor:not-allowed; }
  .input select { padding-right:36px; background-image:linear-gradient(45deg, transparent 50%, var(--muted) 50%), linear-gradient(135deg, var(--muted) 50%, transparent 50%);
    background-position:calc(100% - 19px) 22px, calc(100% - 14px) 22px; background-size:5px 5px; background-repeat:no-repeat; }
  .radio { display:grid; grid-template-columns:1fr 1fr; padding:3px; border-radius:14px; background:color-mix(in srgb, var(--muted) 8%, transparent); }
  .radio input { position:absolute; opacity:0; pointer-events:none; }
  .radio label { height:42px; display:grid; place-items:center; border-radius:11px; cursor:pointer; color:var(--muted); transition:background .15s, color .15s; }
  .radio input:checked + label { background:var(--surface); color:var(--primary-text-color); font-weight:500; box-shadow:0 1px 3px rgba(0,0,0,.18); }
  .radio input:focus-visible + label { outline:2px solid var(--primary-color); }
  .form-error { color:var(--error-color, #db4437); font-size:13px; }
  .picker { display:flex; flex-direction:column; gap:4px; margin:0 -12px; }
  .pick { display:flex; align-items:center; gap:12px; padding:8px 12px; border-radius:14px; text-align:left; transition:background .15s; }
  .pick:hover { background:var(--tint); }
  .pick[aria-current=true] { background:var(--tint-strong); }
  .pick .who { flex:1; }
  .pick .icon { color:var(--primary-color); }
  dialog.wide { width:min(780px, calc(100vw - 32px)); }
  .tabs { align-self:flex-start; }
  .report { display:flex; flex-direction:column; gap:16px; }
  .rcard { border-radius:16px; padding:16px; background:color-mix(in srgb, var(--muted) 7%, transparent); }
  .rcard h4 { margin:0 0 12px; }
  .rgrid { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap:16px; }
  .summary { display:flex; align-items:center; gap:20px; flex-wrap:wrap; }
  .summary .big { font-size:48px; line-height:1; font-weight:300; }
  .summary .big small { font-size:14px; color:var(--muted); margin-left:4px; }
  .summary .text { flex:1; min-width:220px; display:flex; flex-direction:column; gap:6px; }
  .tone-low { --c:var(--info-color, #039be5); } .tone-ok { --c:var(--success-color, #43a047); }
  .tone-high { --c:var(--warning-color, #ffa600); } .tone-bad { --c:var(--error-color, #db4437); }
  .tone-none { --c:var(--secondary-text-color); }
  .ranges { display:grid; grid-template-columns:repeat(auto-fill, minmax(min(100%, 300px), 1fr)); gap:18px 28px; }
  .rng-head { display:flex; justify-content:space-between; align-items:baseline; font-size:13px; }
  .rng-head .num { font-size:17px; } .rng-head small { font-size:11px; color:var(--muted); margin-left:2px; }
  .rng-bar { position:relative; display:flex; gap:2px; height:8px; margin-top:12px; }
  .rng-bar i { flex:1; border-radius:4px; background:color-mix(in srgb, var(--c) 22%, transparent); }
  .rng-bar i.on { background:var(--c); }
  .rng-bar b { position:absolute; top:-9px; width:0; height:0; transform:translateX(-50%);
    border-left:5px solid transparent; border-right:5px solid transparent; border-top:7px solid var(--primary-text-color); }
  .rng-labels { display:flex; gap:2px; margin-top:4px; font-size:11px; color:var(--muted); }
  .rng-labels span { flex:1; text-align:center; } .rng-labels span.on { color:var(--primary-text-color); font-weight:500; }
  .matrix { display:grid; grid-template-columns:auto repeat(3, 1fr); gap:3px; font-size:11px; }
  .matrix .cell { min-height:42px; display:grid; place-items:center; text-align:center; padding:4px; border-radius:6px;
    background:color-mix(in srgb, var(--muted) 10%, transparent); color:var(--muted); }
  .matrix .cell.on { background:var(--primary-color); color:var(--text-primary-color, #fff); font-weight:500; }
  .matrix .axis { color:var(--muted); display:grid; place-items:center; padding:0 4px; }
  .matrix .corner { font-size:10px; }
  .figure-grid { display:grid; grid-template-columns:1fr 110px 1fr; grid-template-rows:auto auto auto; align-items:center; gap:8px 4px; }
  .figure-grid svg { grid-column:2; grid-row:1 / 4; width:110px; height:210px; }
  .figure-grid svg .part { fill:color-mix(in srgb, var(--c) 70%, transparent); }
  .figure-grid svg .head { fill:color-mix(in srgb, var(--muted) 30%, transparent); }
  .seg-label .num { font-size:18px; } .seg-label small { font-size:11px; color:var(--muted); }
  .seg-label .name { font-size:11px; color:var(--muted); } .seg-label .lvl { font-size:11px; color:var(--c); font-weight:500; }
  .seg-label.right { text-align:right; }
  .legend { display:flex; gap:12px; font-size:11px; color:var(--muted); margin:-4px 0 10px; }
  .legend span::before { content:""; display:inline-block; width:8px; height:8px; border-radius:50%; background:var(--c); margin-right:4px; }
  .balance { display:grid; grid-template-columns:repeat(3, 1fr); gap:8px; margin-top:12px; text-align:center; }
  .balance b { display:block; font-weight:500; font-size:14px; } .balance span { font-size:11px; color:var(--muted); }
  .ctl { display:grid; grid-template-columns:repeat(3, 1fr); gap:8px; }
  .ctl div { padding:10px; border-radius:12px; background:color-mix(in srgb, var(--muted) 8%, transparent); }
  .ctl b { display:block; font-size:18px; font-weight:400; } .ctl span { font-size:11px; color:var(--muted); }
  .note { font-size:13px; max-width:72ch; color:var(--muted); line-height:1.5; }
  dialog { overflow:auto; }
  .facts { display:grid; grid-template-columns:auto 1fr; gap:8px 16px; font-size:14px; }
  .facts dt { color:var(--muted); } .facts dd { margin:0; }
  .params { display:grid; grid-template-columns:repeat(auto-fill, minmax(170px, 1fr)); gap:6px 16px; font-size:13px; }
  .params div { display:flex; justify-content:space-between; gap:8px; padding:4px 0; border-bottom:1px solid var(--line); }
  .params span:first-child { color:var(--muted); }
  .dlg h4 { margin:0 0 8px; font-size:13px; font-weight:500; color:var(--muted); letter-spacing:.02em; }

  @media (max-width:600px) {
    main { gap:22px; }
    .hero .value { font-size:30px; }
    .row { grid-template-columns:minmax(0, 1fr) auto 40px; grid-template-areas:"owner weight more" "when fat more" "source note more"; row-gap:2px; }
    .row .c-more { grid-area:more; }
    .row .c-source { grid-area:source; }
    .row .c-owner { grid-area:owner; } .row .c-when { grid-area:when; font-size:12px; color:var(--muted); }
    .row .c-weight { grid-area:weight; } .row .c-fat { grid-area:fat; font-size:12px; color:var(--muted); }
    .row .c-note { grid-area:note; } .row .c-note:empty { display:none; }
    .row.head { display:none; } .row .lbl { display:inline; }
    .header-add-label { display:none; }
    dialog { border-radius:24px; }
  }
  @media (prefers-reduced-motion:reduce) { *, *::before, *::after { animation:none !important; transition:none !important; } }
`;
