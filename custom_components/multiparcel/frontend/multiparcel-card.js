// MultiParcel card. No dependencies: everything comes from one sensor. Only the logos are loaded, from the addresses in it.
const SENSOR = "sensor.multiparcel_incoming_parcels";

const WORDS = {
  en: {
    title: "Parcels",
    today: "Arriving today",
    pickup: "Ready for pickup",
    way: "On the way",
    done: "Delivered",
    empty: "No parcels on the way",
    missing: "MultiParcel is not set up",
    code: "Code",
    until: "until",
    allday: "during the day",
    delayed: "delayed",
    ai: "Read from the mail by AI",
    track: "Open tracking page",
    received: "I have it",
    problem: "Problem with the delivery",
    returning: "On its way back",
    registered: "Announced",
    in_transit: "In transit",
    more: "more",
    came: "I have these",
    fetch: "Pick up by",
    overdue: "The deadline has passed",
    coming: "Coming today",
    later: "Later",
    courier_code: "Code for the courier",
    number: "Number",
    follow: "Track",
    st_registered: "Announced",
    st_way: "On the way",
    st_pickup: "Pickup",
    st_done: "Yours",
    cfg_layout: "Layout",
    cfg_l_code: "Code first",
    cfg_l_calendar: "Calendar",
    cfg_l_route: "Route",
    cfg_l_locker: "Parcel locker",
    cfg_l_list: "Simple list",
    cfg_title: "Title",
    cfg_design: "Colours",
    cfg_color: "Coloured",
    cfg_theme: "Theme",
    cfg_logos: "Logos of the carriers (from 17TRACK)",
    cfg_hide: "Hide when there is no parcel",
    cfg_max: "Most rows",
    cfg_boxes: "Only these mailboxes",
    cfg_add: "Button to add a parcel",
    add: "Add a parcel",
    add_number: "Tracking number",
    add_name: "Name",
    add_name_help: "What is in it, or who has sent it",
    add_carrier: "Carrier (optional)",
    add_carrier_help: "17TRACK finds it if you leave this empty",
    add_save: "Add",
    add_cancel: "Cancel",
    add_bad_number: "This does not look like a tracking number.",
    add_bad_carrier: "Unknown carrier. Leave it empty and 17TRACK will find it.",
    add_failed: "The parcel could not be added. Try again.",
  },
  hu: {
    title: "Csomagok",
    today: "Ma érkezik",
    pickup: "Átvehető",
    way: "Úton",
    done: "Kézbesítve",
    empty: "Nincs úton csomag",
    missing: "A MultiParcel nincs beállítva",
    code: "Kód",
    until: "eddig:",
    allday: "a nap folyamán",
    delayed: "késik",
    ai: "AI olvasta ki a levélből",
    track: "Nyomkövető oldal megnyitása",
    received: "Átvettem",
    problem: "Gond van a kézbesítéssel",
    returning: "Visszafelé tart",
    registered: "Bejelentve",
    in_transit: "Szállítás alatt",
    more: "további",
    came: "Már nálad van",
    fetch: "Elvihető eddig:",
    overdue: "Lejárt a határidő",
    coming: "Ma jön",
    later: "Később",
    courier_code: "Kód a futárnak",
    number: "Csomagszám",
    follow: "Követés",
    st_registered: "Feladva",
    st_way: "Úton",
    st_pickup: "Átvehető",
    st_done: "Nálad",
    cfg_layout: "Elrendezés",
    cfg_l_code: "A kód az első",
    cfg_l_calendar: "Naptár",
    cfg_l_route: "Útvonal",
    cfg_l_locker: "Csomagautomata",
    cfg_l_list: "Egyszerű lista",
    cfg_title: "Cím",
    cfg_design: "Színek",
    cfg_color: "Színes",
    cfg_theme: "Téma",
    cfg_logos: "Szállítók logói (a 17TRACK-től)",
    cfg_hide: "Elrejtés, ha nincs csomag",
    cfg_max: "Legtöbb sor",
    cfg_boxes: "Csak ezek a postafiókok",
    cfg_add: "Gomb csomag hozzáadásához",
    add: "Csomag hozzáadása",
    add_number: "Csomagszám",
    add_name: "Név",
    add_name_help: "Mi van benne, vagy ki küldte",
    add_carrier: "Futár (nem kötelező)",
    add_carrier_help: "Ha üresen hagyod, a 17TRACK megkeresi",
    add_save: "Hozzáadás",
    add_cancel: "Mégse",
    add_bad_number: "Ez nem tűnik csomagszámnak.",
    add_bad_carrier: "Ismeretlen futár. Hagyd üresen, és a 17TRACK megkeresi.",
    add_failed: "Nem sikerült hozzáadni a csomagot. Próbáld újra.",
  },
};

const COLORS = { today: "#1e88e5", pickup: "#43a047", way: "#8e6cc9", done: "#78909c" };
const LAYOUTS = ["code", "calendar", "route", "locker", "list"];
const ICONS = { today: "mdi:truck-delivery", pickup: "mdi:locker", way: "mdi:package-variant-closed", done: "mdi:check" };

const esc = (value) =>
  String(value ?? "").replace(/[&<>"'`]/g, (c) => `&#${c.charCodeAt(0)};`);
const wordsOf = (hass) => WORDS[(hass?.locale?.language || hass?.language || "en").slice(0, 2)] || WORDS.en;
const langOf = (hass) => hass?.locale?.language || hass?.language || "en";

const CSS = `
  ha-card { padding: 16px; }
  h2 { margin: 0 0 12px; font-size: 1.25rem; font-weight: 500; line-height: 1.3; color: var(--ha-card-header-color, var(--primary-text-color)); }
  h3 { margin: 16px 0 4px; font-size: .875rem; font-weight: 500; color: var(--tone); }
  h2 + h3 { margin-top: 0; }
  ul { list-style: none; margin: 0; padding: 0; }
  li { display: flex; align-items: center; gap: 12px; padding: 8px 0; min-width: 0; }
  li + li { border-top: 1px solid var(--divider-color); }
  .icon { flex: none; display: grid; place-items: center; width: 40px; height: 40px; border-radius: 50%; color: var(--tone);
    background: color-mix(in srgb, var(--tone) 16%, transparent); }
  .icon img { width: 40px; height: 40px; border-radius: 10px; object-fit: contain; }
  .icon.logo { border-radius: 10px; background: none; }
  .body { flex: 1; min-width: 0; }
  .who { font-weight: 500; overflow-wrap: anywhere; }
  .what { font-size: .875rem; color: var(--secondary-text-color); overflow-wrap: anywhere; }
  .time { color: var(--primary-text-color); font-variant-numeric: tabular-nums; }
  .code { display: inline-block; white-space: nowrap; margin-top: 4px; padding: 2px 8px; border-radius: 6px; font-weight: 500; letter-spacing: .06em;
    color: var(--primary-text-color); background: color-mix(in srgb, var(--tone) 16%, transparent); }
  .bad { color: var(--error-color); }
  .ai { margin-left: 6px; padding: 0 5px; border: 1px solid var(--divider-color); border-radius: 4px; font-size: .75rem;
    font-weight: 400; color: var(--secondary-text-color); }
  .acts { flex: none; display: flex; }
  .acts a, .acts button { display: grid; place-items: center; width: 40px; height: 40px; padding: 0; border: 0; border-radius: 50%;
    background: none; color: var(--secondary-text-color); cursor: pointer; }
  .acts a:hover, .acts button:hover { background: color-mix(in srgb, var(--primary-text-color) 8%, transparent); }
  .acts :focus-visible { outline: 2px solid var(--primary-color); }
  .note { color: var(--secondary-text-color); }
`;

// everything but the simple list
const CSS2 = `
  ha-card.new { padding: 0; overflow: hidden; --ready: #0a7f73; --on-ready: #fff; --soon: #ffb52e; --soft: color-mix(in srgb, var(--primary-text-color) 7%, transparent);
    --readysoft: color-mix(in srgb, #0fb5a3 22%, transparent); --soonsoft: color-mix(in srgb, #ffb52e 24%, transparent);
    --soontext: color-mix(in srgb, #ffb52e 38%, var(--primary-text-color)); font-size: .875rem; line-height: 1.4; color: var(--primary-text-color); }
  ha-card.theme { --ready: var(--primary-color); --on-ready: var(--text-primary-color, #fff); --soon: var(--primary-color);
    --readysoft: color-mix(in srgb, var(--primary-color) 18%, transparent); --soonsoft: var(--readysoft); --soontext: var(--primary-text-color); }
  .new h2 { margin: 0; padding: 16px 16px 0; }
  .new .note { padding: 16px; }
  .new .icon { --tone: var(--secondary-text-color); }
  .new .icon.logo, .new .icon.logo img { width: var(--size, 36px); height: var(--size, 36px); border-radius: calc(var(--size, 36px) / 4); }
  .new .icon { width: var(--size, 36px); height: var(--size, 36px); --mdc-icon-size: calc(var(--size, 36px) * .6); }
  .new .icon.logo { box-shadow: 0 0 0 1px var(--divider-color); overflow: hidden; }
  b { font-weight: 500; overflow-wrap: anywhere; }
  .sub { color: var(--secondary-text-color); overflow-wrap: anywhere; }
  .num { font-variant-numeric: tabular-nums; }
  .span { white-space: nowrap; }
  b a { color: inherit; text-decoration: none; }
  b a:hover { text-decoration: underline; }
  .btn { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 0 16px 0 12px; border: 0; border-radius: 18px; font: inherit; font-weight: 500;
    cursor: pointer; text-decoration: none; color: var(--primary-text-color); background: var(--soft); --mdc-icon-size: 20px; }
  .btn:disabled { opacity: .5; }
  .btn:focus-visible, summary:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .chip { display: inline-block; white-space: nowrap; border-radius: 7px; padding: 3px 8px; font-weight: 500; background: var(--readysoft); }
  .chip.soon { background: var(--soonsoft); color: var(--soontext); }
  .chip.large { font-size: 1.25rem; }
  .hero { padding: 16px; background: var(--ready); color: var(--on-ready); }
  .hero.soon { background: var(--soonsoft); color: var(--primary-text-color); }
  .hero .top { display: flex; gap: 12px; align-items: center; --size: 44px; }
  .hero:not(.soon) .icon:not(.logo), .door.open .icon:not(.logo) { --tone: currentColor; background: color-mix(in srgb, currentColor 18%, transparent); }
  .hero .top b { font-size: 1rem; }
  .hero .top .ai { color: inherit; border-color: currentColor; }
  .hero .big { margin: 14px 0 4px; font-size: 2.6rem; line-height: 1.1; font-weight: 500; overflow-wrap: anywhere; }
  .hero .big.text { font-size: 1.5rem; }
  .hero .foot { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: space-between; margin-top: 14px; }
  .hero:not(.soon) .btn { background: var(--on-ready); color: var(--ready); }
  .hero + details, .hero + .fold { border-top: 0; }
  details { border-top: 1px solid var(--divider-color); }
  .new > details:first-child { border-top: 0; }
  summary { list-style: none; cursor: pointer; padding: 12px 16px; }
  summary::-webkit-details-marker { display: none; }
  summary.row { display: grid; grid-template-columns: 36px minmax(0, 1fr) auto; gap: 12px; align-items: center; }
  .when { flex: none; text-align: right; font-weight: 500; }
  .more { padding: 0 16px 14px; }
  .more .acts2 { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
  .fold > summary { display: flex; align-items: center; gap: 10px; color: var(--secondary-text-color); padding: 10px 16px; }
  .fold > summary > ha-icon { margin-left: auto; }
  .fold[open] > summary > ha-icon { transform: rotate(180deg); }
  .stack { display: flex; --size: 24px; }
  .stack .icon + .icon { margin-left: -8px; }
  .stack .icon, .stack .icon.logo { box-shadow: 0 0 0 2px var(--ha-card-background, var(--card-background-color, #fff)); background: var(--ha-card-background, var(--card-background-color, #fff)); }
  .gone { display: grid; grid-template-columns: 24px minmax(0, 1fr) auto; gap: 12px; align-items: center; padding: 4px 6px 4px 16px; --size: 24px; }
  .gone:last-child { padding-bottom: 10px; }

  .due { padding: 14px 16px 0; }
  .due + .ag { margin-top: 12px; }
  .due .line { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .due .line > div { min-width: 0; font-size: 1.125rem; }
  .ax { position: relative; margin: 10px 8px 4px; }
  .ax i { position: absolute; }
  .ax .tick { top: 0; bottom: 20px; width: 1px; background: var(--divider-color); }
  .ax .hour { bottom: 0; transform: translateX(-50%); font-style: normal; font-size: .75rem; color: var(--secondary-text-color); }
  .ax .band { left: 0; right: 0; height: 12px; border-radius: 6px; background: var(--soft); }
  .ax .slot { height: 12px; min-width: 12px; border-radius: 6px; background: var(--soon); }
  .ax .at { position: absolute; transform: translateX(-50%); --size: 32px; background: var(--ha-card-background, var(--card-background-color, #fff)); border-radius: 8px; }
  .ax .now { bottom: 20px; top: 6px; width: 2px; margin-left: -1px; background: var(--error-color); }
  .ax .now::before { content: ""; position: absolute; left: -4px; top: -4px; width: 10px; height: 10px; border-radius: 50%; background: var(--error-color); }
  .ag { display: grid; grid-template-columns: 66px minmax(0, 1fr); margin: 0 6px 0 16px; padding: 10px 0; }
  .ag + .ag, .due + .ag { border-top: 1px solid var(--divider-color); }
  .ag .date { font-size: 1.6rem; line-height: 1.1; }
  .ag .date small { display: block; font-size: .75rem; line-height: 1.4; color: var(--secondary-text-color); }
  .ag .date.word { font-size: .875rem; padding-top: 8px; color: var(--secondary-text-color); }
  .it { display: grid; grid-template-columns: 36px minmax(0, 1fr) auto; gap: 12px; align-items: start; }
  .it + .it { margin-top: 12px; }
  .it .chip { margin: 6px -36px 0 0; }
  .fold { margin-top: 0; }

  .cols { display: grid; grid-template-columns: repeat(4, 1fr); padding: 12px 8px 0; font-size: .75rem; text-align: center; color: var(--secondary-text-color); }
  .cols + details { border-top: 0; }
  .rail { position: relative; height: 36px; margin: 0 calc(12.5% - 14px) 6px; color: var(--secondary-text-color); }
  .rail.pickup { color: var(--ready); }
  .rail.today { color: var(--soon); }
  .rail.bad { color: var(--error-color); }
  .rail i { position: absolute; top: 16px; left: 0; right: 0; height: 4px; border-radius: 2px; background: var(--divider-color); }
  .rail i.gone2 { right: auto; background: currentColor; }
  .rail s { position: absolute; top: 13px; width: 10px; height: 10px; margin-left: -5px; box-sizing: border-box; border-radius: 50%; border: 2px solid var(--divider-color);
    background: var(--ha-card-background, var(--card-background-color, #fff)); }
  .rail s.on { border-color: currentColor; background: currentColor; }
  .rail .at { position: absolute; top: 0; margin-left: -18px; border-radius: 9px; background: var(--ha-card-background, var(--card-background-color, #fff)); box-shadow: 0 0 0 4px var(--ha-card-background, var(--card-background-color, #fff)); }
  .pair { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }
  .pair > div { min-width: 0; }

  .wall { display: grid; grid-template-columns: repeat(auto-fill, minmax(128px, 1fr)); gap: 6px; padding: 12px; background: var(--soft); }
  h2 + .wall { margin-top: 12px; }
  .door { position: relative; min-width: 0; padding: 10px 12px 12px; border-radius: 5px; border: 1px solid var(--divider-color); border-top-width: 4px;
    background: var(--ha-card-background, var(--card-background-color, #fff)); --size: 32px; }
  .door.today { border-top-color: var(--soon); }
  .door .pair { margin-bottom: 8px; align-items: center; }
  .door .acts { margin: -4px -8px -4px 0; }
  .door.open { grid-column: 1 / -1; padding: 14px 14px 14px 28px; border: 0; background: var(--ready); color: var(--on-ready); --size: 40px; }
  .door.open::before { content: ""; position: absolute; inset: 0 auto 0 0; width: 14px; border-radius: 5px 0 0 5px; background: rgba(0, 0, 0, .24); }
  .door.open .pair { align-items: flex-start; margin: 0; }
  .door.open .big { margin: 8px 0 4px; font-size: 2.25rem; line-height: 1.15; font-weight: 500; overflow-wrap: anywhere; }
  .door.open .btn { margin-top: 10px; background: var(--on-ready); color: var(--ready); }
  .new .hero .bad, .door.open .bad { color: inherit; font-weight: 500; text-decoration: underline; }
  .wall + .fold { border-top: 1px solid var(--divider-color); }
  @media (prefers-reduced-motion: no-preference) { .fold > summary > ha-icon { transition: transform .15s; } }
`;

// adding a parcel by hand, in every layout
const CSS3 = `
  .add { display: flex; align-items: center; gap: 8px; box-sizing: border-box; min-height: 44px; padding: 0 16px; border: 0; border-top: 1px solid var(--divider-color);
    font: inherit; font-size: .875rem; font-weight: 500; cursor: pointer; color: var(--secondary-text-color); background: none; --mdc-icon-size: 20px; width: 100%; }
  .add.list { width: calc(100% + 32px); margin: 12px -16px -16px; }
  .add:hover { background: color-mix(in srgb, var(--primary-text-color) 5%, transparent); }
  .add:focus-visible { outline: 2px solid var(--primary-color); outline-offset: -2px; }
`;
const CSS_DIALOG = `
  dialog { box-sizing: border-box; width: min(400px, calc(100vw - 32px)); padding: 24px; border: 0; border-radius: var(--ha-dialog-border-radius, 24px); font-size: 1rem; line-height: 1.4;
    color: var(--primary-text-color); background: var(--ha-dialog-surface-background, var(--card-background-color, #fff)); box-shadow: 0 8px 32px rgba(0, 0, 0, .3); }
  dialog::backdrop { background: rgba(0, 0, 0, .5); }
  dialog h2 { margin: 0 0 16px; font-size: 1.375rem; font-weight: 500; line-height: 1.3; }
  dialog label { display: block; margin-bottom: 16px; font-size: .875rem; font-weight: 500; }
  dialog input { display: block; box-sizing: border-box; width: 100%; height: 44px; margin-top: 4px; padding: 0 12px; border: 1px solid var(--secondary-text-color); border-radius: 8px;
    font: inherit; font-size: 1rem; font-weight: 400; color: inherit; background: transparent; }
  dialog input:focus { outline: 2px solid var(--primary-color); outline-offset: -1px; }
  dialog small { display: block; margin-top: 4px; font-size: .75rem; font-weight: 400; color: var(--secondary-text-color); }
  dialog .error { margin: 0 0 16px; font-size: .875rem; color: var(--error-color); }
  dialog .error:empty { display: none; }
  dialog .foot { display: flex; justify-content: flex-end; gap: 8px; }
  dialog button { min-height: 40px; padding: 0 16px; border: 0; border-radius: 20px; font: inherit; font-size: .875rem; font-weight: 500; cursor: pointer;
    color: var(--primary-text-color); background: none; }
  dialog button[type=submit] { color: var(--text-primary-color, #fff); background: var(--primary-color); }
  dialog button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  dialog button:disabled { opacity: .5; }
`;

class MultiParcelCard extends HTMLElement {
  static getStubConfig() {
    return { layout: "code" };
  }

  static getConfigElement() {
    return document.createElement("multiparcel-card-editor");
  }

  setConfig(config) {
    // a card from before the layouts stays the list it has always been
    if (config.layout && !LAYOUTS.includes(config.layout)) throw new Error(`Unknown layout: ${config.layout}`);
    this._config = { layout: "list", design: "color", hide_empty: false, logos: true, add: true, max: 10, ...config };
    this._shown = undefined;
    if (this._hass) this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 2 + this._parcels().length;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  _parcels() {
    const all = this._hass?.states?.[SENSOR]?.attributes?.parcels || [];
    const boxes = this._config?.mailboxes || [];
    // one that was added by hand belongs to no mailbox, and must not get lost
    return boxes.length ? all.filter((p) => p.source === "manual" || (p.mailboxes || []).some((m) => boxes.includes(m))) : all;
  }

  _section(p) {
    if (p.delivered) return "done";
    if (p.status === "at_pickup_point") return "pickup";
    if (p.status === "out_for_delivery") return "today";
    if (p.planned_from && new Date(p.planned_from).toDateString() === new Date().toDateString()) return "today";
    return "way";
  }

  _render() {
    if (!this._config || !this._hass) return;
    const state = this._hass.states[SENSOR];
    // the state object is replaced only when something has changed; the minute keeps "today" honest
    const key = `${langOf(this._hass)}|${new Date().toDateString()}|${Math.floor(Date.now() / 6e4)}`;
    if (this._shown && this._shown.state === state && this._shown.key === key) return;
    this._shown = { state, key };

    const w = wordsOf(this._hass);
    const all = this._parcels();
    const hidden = Boolean(this._config.hide_empty && state && !all.length);
    this.hidden = hidden;
    this.style.display = hidden ? "none" : "";
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      // the card is drawn again and again, the dialog beside it must not lose what is typed into it
      this._root = this.shadowRoot.appendChild(document.createElement("div"));
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
      // what is unfolded stays so when the card is drawn again; "toggle" does not bubble either
      this._unfolded = new Set();
      this.shadowRoot.addEventListener("toggle", (ev) => {
        const id = ev.target.dataset?.id;
        if (id) this._unfolded[ev.target.open ? "add" : "delete"](id);
      }, true);
      // a logo that does not load gives way to the usual icon; "error" does not bubble
      this.shadowRoot.addEventListener("error", (ev) => {
        const box = ev.target.closest?.(".logo");
        if (!box) return;
        box.classList.remove("logo");
        box.innerHTML = `<ha-icon icon="${esc(box.dataset.icon)}"></ha-icon>`;
      }, true);
    }

    const groups = { today: [], pickup: [], way: [], done: [] };
    for (const p of all) groups[this._section(p)].push(p);
    const by = (field) => (a, b) => String(a[field] || "~").localeCompare(String(b[field] || "~"));
    groups.today.sort(by("planned_from"));
    groups.pickup.sort(by("pickup_deadline"));

    if (this._config.layout !== "list") {
      this._draw(groups, all.length, state, w);
      return;
    }

    let left = Math.max(1, Number(this._config.max) || 10);
    let html = "";
    for (const [name, list] of Object.entries(groups)) {
      const rows = list.slice(0, left);
      left -= rows.length;
      if (!rows.length) continue;
      const tone = this._config.design === "theme" ? "var(--primary-color)" : COLORS[name];
      html += `<div style="--tone:${tone}"><h3>${w[name]}</h3><ul>${rows.map((p) => this._row(p, name, w)).join("")}</ul></div>`;
    }
    const shown = Math.min(all.length, Math.max(1, Number(this._config.max) || 10));
    if (all.length > shown) html += `<div class="note">+${all.length - shown} ${w.more}</div>`;
    if (!html) html = `<div class="note">${state ? w.empty : w.missing}</div>`;
    html += this._add(state, w, "add list");
    const title = this._config.title ?? w.title;
    this._root.innerHTML =
      `<style>${CSS}${CSS3}</style><ha-card>${title ? `<h2>${esc(title)}</h2>` : ""}${html}</ha-card>`;
  }

  _row(p, section, w) {
    const who = [p.carrier, p.sender].filter(Boolean).map(esc).join(" · ");
    const ai = p.source === "ai" ? `<span class="ai" title="${esc(w.ai)}">AI</span>` : "";
    // only addresses made by the integration, never from a mail
    const link = /^https:\/\//.test(p.url || "")
      ? `<a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer" title="${esc(w.track)}" aria-label="${esc(w.track)}"><ha-icon icon="mdi:map-marker-path"></ha-icon></a>`
      : "";
    return `<li>${this._logo(p, section)}
      <div class="body"><div class="who">${who}${ai}</div><div class="what">${this._what(p, section, w)}</div></div>
      <div class="acts">${link}<button type="button" data-barcode="${esc(p.barcode)}" title="${esc(w.received)}" aria-label="${esc(`${w.received}: ${p.carrier} ${p.sender || ""}`)}"><ha-icon icon="mdi:check"></ha-icon></button></div></li>`;
  }

  _logo(p, section) {
    return this._config.logos && /^https:\/\//.test(p.carrier_logo || "")
      ? `<span class="icon logo" data-icon="${ICONS[section]}"><img src="${esc(p.carrier_logo)}" alt="" referrerpolicy="no-referrer"></span>`
      : `<span class="icon"><ha-icon icon="${ICONS[section]}"></ha-icon></span>`;
  }

  // the new layouts: pieces that all of them share

  _draw(groups, count, state, w) {
    const layout = this._config.layout;
    const most = Math.max(1, Number(this._config.max) || 10);
    const active = [];
    for (const name of ["pickup", "today", "way"]) for (const p of groups[name]) active.push([p, name]);
    const rest = active.length - most;
    const list = active.slice(0, most);
    const title = this._config.title ?? (["route", "locker"].includes(layout) ? w.title : "");
    let html = list.length ? this[`_${layout}_layout`](list, w) : `<div class="note">${state ? w.empty : w.missing}</div>`;
    if (rest > 0) html += `<div class="note">+${rest} ${w.more}</div>`;
    if (groups.done.length) html += this._fold(groups.done, w);
    html += this._add(state, w, "add");
    const look = this._config.design === "theme" ? "new theme" : "new";
    this._root.innerHTML =
      `<style>${CSS}${CSS2}${CSS3}</style><ha-card class="${look}">${title ? `<h2>${esc(title)}</h2>` : ""}${html}</ha-card>`;
  }

  // linked where there is nothing to unfold
  _who(p, w, linked = false) {
    const name = esc(p.sender || p.carrier);
    const link = linked && /^https:\/\//.test(p.url || "");
    return `<b>${link ? `<a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer" title="${esc(w.track)}">${name}</a>` : name}</b>${p.source === "ai" ? `<span class="ai" title="${esc(w.ai)}">AI</span>` : ""}`;
  }

  // the carrier has to be in the text too: not every one of them has a logo
  _sub(p, ...parts) {
    return [p.sender ? esc(p.carrier) : "", ...parts].filter(Boolean).join(", ");
  }

  // our own words, in the middle of a line
  _low(word) {
    return word.charAt(0).toLocaleLowerCase(langOf(this._hass)) + word.slice(1);
  }

  _code(p) {
    const code = String(p.pickup_code || "").trim();
    return esc(/^\d{6}$|^\d{9}$/.test(code) ? code.replace(/(\d{3})(?=\d)/g, "$1 ") : code);
  }

  _place(p) {
    return esc(String(p.pickup_point || "").split(",")[0].trim());
  }

  // "today", "tomorrow", the name of the day, or a date
  _when(date) {
    const day = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
    const days = Math.round((day(date) - day(new Date())) / 864e5);
    if (days === 0 || days === 1) return new Intl.RelativeTimeFormat(langOf(this._hass), { numeric: "auto" }).format(days, "day");
    if (days > 1 && days < 7) return date.toLocaleDateString(langOf(this._hass), { weekday: "long" });
    return date.toLocaleDateString(langOf(this._hass), { month: "short", day: "numeric" });
  }

  _due(p, w, dated = false) {
    if (!p.pickup_deadline) return "";
    const wholeDay = p.pickup_deadline.length === 10;
    const date = new Date(wholeDay ? `${p.pickup_deadline}T23:59:59` : p.pickup_deadline);
    if (date < new Date()) return `<span class="bad">${w.overdue}</span>`;
    if (dated) return wholeDay ? "" : `${w.fetch} <span class="num">${esc(this._time(date))}</span>`; // the day stands beside it
    return `${w.fetch} <span class="num">${esc(this._when(date))}${wholeDay ? "" : ` ${esc(this._time(date))}`}</span>`;
  }

  _news(p, w) {
    if (p.status === "problem") return `<span class="bad">${this._low(w.problem)}</span>`;
    return esc(p.last_event || this._low(w[p.status] || w.in_transit));
  }

  _have(p, w, text = true) {
    const label = esc(`${w.received}: ${p.carrier} ${p.sender || ""}`);
    return text
      ? `<button type="button" class="btn" data-barcode="${esc(p.barcode)}" aria-label="${label}"><ha-icon icon="mdi:check"></ha-icon>${w.received}</button>`
      : `<div class="acts"><button type="button" data-barcode="${esc(p.barcode)}" title="${esc(w.received)}" aria-label="${label}"><ha-icon icon="mdi:check"></ha-icon></button></div>`;
  }

  _more(p, w) {
    const link = /^https:\/\//.test(p.url || "")
      ? `<a class="btn" href="${esc(p.url)}" target="_blank" rel="noopener noreferrer"><ha-icon icon="mdi:map-marker-path"></ha-icon>${w.follow}</a>` : "";
    const event = p.last_event ? `<div class="sub">${esc(p.last_event)}</div>` : "";
    return `<div class="more">${event}<div class="sub">${w.number}: <span class="num">${esc(p.barcode)}</span></div><div class="acts2">${link}${this._have(p, w)}</div></div>`;
  }

  _open(id) {
    return `data-id="${esc(id)}"${this._unfolded.has(id) ? " open" : ""}`;
  }

  _fold(done, w) {
    const rows = done.map((p) => `<div class="gone">${this._logo(p, "done")}<div>${this._who(p, w, true)}<div class="sub">${this._sub(p, p.delivered_at ? esc(this._ago(p.delivered_at)) : "")}</div></div>${this._have(p, w, false)}</div>`);
    const logos = done.filter((p) => this._config.logos && p.carrier_logo).slice(0, 3);
    const stack = logos.length ? `<span class="stack">${logos.map((p) => this._logo(p, "done")).join("")}</span>` : "";
    return `<details class="fold" ${this._open("done")}><summary>${stack}${w.came}: ${done.length}<ha-icon icon="mdi:chevron-down"></ha-icon></summary>${rows.join("")}</details>`;
  }

  _axis(list) {
    const timed = list.filter((p) => p.planned_from && new Date(p.planned_to) - new Date(p.planned_from) < 82799999);
    if (!timed.length) return "";
    const hour = (d) => d.getHours() + d.getMinutes() / 60;
    const slots = timed.map((p) => {
      const from = hour(new Date(p.planned_from));
      return { p, from, to: Math.min(24, Math.max(from + .25, hour(new Date(p.planned_to)) || 24)) };
    });
    const first = Math.min(8, ...slots.map((x) => Math.floor(x.from)));
    const last = Math.max(20, ...slots.map((x) => Math.ceil(x.to)));
    const at = (h) => ((h - first) / (last - first)) * 100;
    // logos that would cover each other go one floor higher
    const floors = [];
    for (const x of slots) {
      x.mid = Math.min(93, Math.max(7, at((x.from + x.to) / 2)));
      x.floor = 0;
      while (floors.some((o) => o.floor === x.floor && Math.abs(o.mid - x.mid) < 15)) x.floor += 1;
      floors.push(x);
    }
    const high = Math.max(...slots.map((x) => x.floor)) + 1;
    const step = (last - first) / 4;
    let html = "";
    for (let k = 0; k <= 4; k += 1) {
      const h = first + k * step;
      const label = Number.isInteger(h) ? `<i class="hour num" style="left:${at(h)}%">${h}</i>` : "";
      html += `<i class="tick" style="left:${at(h)}%"></i>${label}`;
    }
    html += '<i class="band" style="bottom:24px"></i>';
    for (const x of slots) {
      html += `<i class="slot" style="bottom:24px;left:${at(x.from)}%;width:${at(x.to) - at(x.from)}%"></i>`;
      html += `<span class="at" style="bottom:${42 + x.floor * 38}px;left:${x.mid}%">${this._logo(x.p, "today")}</span>`;
    }
    const now = hour(new Date());
    if (now >= first && now <= last) html += `<i class="now" style="left:${at(now)}%"></i>`;
    return `<div class="ax" aria-hidden="true" style="height:${46 + high * 38}px">${html}</div>`;
  }

  // layout: the code first

  _code_hero(p, name, w) {
    const top = `<div class="top">${this._logo(p, name)}<div>${this._who(p, w, true)}<div>${this._sub(p, this._low(name === "pickup" ? w.pickup : w.today))}</div></div></div>`;
    if (name === "pickup") {
      const big = p.pickup_code ? `<div class="big num">${this._code(p)}</div><div>${esc(p.pickup_point || "")}</div>` : `<div class="big text">${esc(p.pickup_point || w.pickup)}</div>`;
      return `<div class="hero">${top}${big}<div class="foot"><b>${this._due(p, w)}</b>${this._have(p, w)}</div></div>`;
    }
    const code = p.pickup_code ? `${w.courier_code}: <b class="num">${this._code(p)}</b>` : "";
    const late = p.delayed ? ` <span class="bad">${w.delayed}</span>` : "";
    return `<div class="hero soon">${top}<div class="big text num">${this._window(p, w)}${late}</div>${this._axis([p])}<div class="foot"><span>${code}</span>${this._have(p, w)}</div></div>`;
  }

  _layout_row(p, name, w) {
    let when = "";
    let sub = this._sub(p, p.status === "problem" || !p.last_event ? this._news(p, w) : esc(p.last_event));
    if (name === "pickup") {
      when = p.pickup_code ? `<span class="chip num">${this._code(p)}</span>` : "";
      sub = this._sub(p, this._place(p));
      if (p.pickup_deadline) sub += `<br>${this._due(p, w)}`;
    } else if (name === "today") {
      when = `<span class="chip soon num">${this._window(p, w)}</span>`;
      sub = this._sub(p, p.pickup_code ? `${this._low(w.code)}: <span class="num">${this._code(p)}</span>` : "", p.delayed ? `<span class="bad">${w.delayed}</span>` : "");
    } else if (p.planned_from) {
      when = esc(this._when(new Date(p.planned_from)));
    }
    return { when, sub };
  }

  _codeRow(p, name, w) {
    const { when, sub } = this._layout_row(p, name, w);
    return `<details ${this._open(p.barcode)}><summary class="row">${this._logo(p, name)}<div>${this._who(p, w)}<div class="sub">${sub}</div></div><div class="when">${when}</div></summary>${this._more(p, w)}</details>`;
  }

  _code_layout(list, w) {
    const [first, ...others] = list;
    if (first[1] === "way") return list.map(([p, name]) => this._codeRow(p, name, w)).join("");
    return this._code_hero(...first, w) + others.map(([p, name]) => this._codeRow(p, name, w)).join("");
  }

  // layout: calendar

  _calendar_layout(list, w) {
    const today = list.filter(([, name]) => name === "today").map(([p]) => p);
    let html = "";
    if (today.length) {
      const lines = today.map((p) => {
        const code = p.pickup_code ? `<div class="sub" style="font-size:.875rem">${w.courier_code}: <span class="num">${this._code(p)}</span></div>` : "";
        return `<div class="line"><div>${this._who(p, w, true)}, <span class="num span">${this._window(p, w)}</span>${p.delayed ? ` <span class="bad">${w.delayed}</span>` : ""}${code}</div>${this._have(p, w, false)}</div>`;
      });
      html += `<div class="due"><div class="sub">${w.coming}</div>${lines.join("")}${this._axis(today)}</div>`;
    }
    const days = new Map();
    for (const [p, name] of list) {
      if (name === "today") continue;
      const value = name === "pickup" ? p.pickup_deadline : p.planned_from;
      const date = value ? new Date(value.length === 10 ? `${value}T12:00:00` : value) : null;
      const key = date ? `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}` : name === "pickup" ? "0" : "9";
      if (!days.has(key)) days.set(key, { date, name, items: [] });
      days.get(key).items.push([p, name]);
    }
    for (const [, day] of [...days].sort(([a], [b]) => a.localeCompare(b))) {
      const date = day.date
        ? `<div class="date num">${day.date.getDate()}<small>${esc(day.date.toLocaleDateString(langOf(this._hass), { weekday: "long" }))}</small></div>`
        : `<div class="date word">${day.name === "pickup" ? w.st_pickup : w.later}</div>`;
      const items = day.items.map(([p, name]) => {
        const text = name === "pickup"
          ? `<div class="sub">${this._sub(p, this._place(p))}</div><div>${this._due(p, w, true)}</div>${p.pickup_code ? `<span class="chip large num">${this._code(p)}</span>` : ""}`
          : `<div class="sub">${this._sub(p, p.planned_from && p.status !== "problem" ? this._window(p, w) : this._news(p, w))}</div>`;
        return `<div class="it">${this._logo(p, name)}<div>${this._who(p, w, true)}${text}</div>${this._have(p, w, false)}</div>`;
      });
      html += `<div class="ag">${date}<div>${items.join("")}</div></div>`;
    }
    return html;
  }

  // layout: route

  _route_layout(list, w) {
    const rows = list.map(([p, name]) => {
      const at = { registered: 0, out_for_delivery: 50, at_pickup_point: 66.667 }[p.status] ?? 33.333;
      const stops = p.pickup || name === "pickup" ? [0, 33.333, 66.667, 100] : [0, 33.333, 100];
      const tone = p.status === "problem" ? "bad" : name;
      const rail = `<div class="rail ${tone}"><i></i><i class="gone2" style="width:${at}%"></i>${stops.map((x) => `<s class="${x <= at ? "on" : ""}" style="left:${x}%"></s>`).join("")}<span class="at" style="left:${at}%">${this._logo(p, name)}</span></div>`;
      const { when, sub } = this._layout_row(p, name, w);
      return `<details ${this._open(p.barcode)}><summary>${rail}<div class="pair"><div>${this._who(p, w)}<div class="sub">${sub}</div></div><div class="when">${when}</div></div></summary>${this._more(p, w)}</details>`;
    });
    return `<div class="cols"><span>${w.st_registered}</span><span>${w.st_way}</span><span>${w.st_pickup}</span><span>${w.st_done}</span></div>${rows.join("")}`;
  }

  // layout: parcel locker

  _locker_layout(list, w) {
    const doors = list.map(([p, name]) => {
      if (name === "pickup") {
        const big = p.pickup_code ? `<div class="big num">${this._code(p)}</div>` : "";
        return `<div class="door open"><div class="pair"><div>${this._who(p, w, true)}<div>${this._sub(p, this._place(p))}</div></div>${this._logo(p, name)}</div>${big}<div>${this._due(p, w)}</div>${this._have(p, w)}</div>`;
      }
      const code = name === "today" && p.pickup_code ? `<div class="sub">${w.code}: <span class="num">${this._code(p)}</span></div>` : "";
      const text = name === "today" ? `<div class="num">${this._window(p, w)}${p.delayed ? ` <span class="bad">${w.delayed}</span>` : ""}</div>`
        : p.planned_from && p.status !== "problem" ? `<div>${esc(this._when(new Date(p.planned_from)))}</div>` : `<div class="sub">${this._news(p, w)}</div>`;
      return `<div class="door ${name}"><div class="pair">${this._logo(p, name)}${this._have(p, w, false)}</div>${this._who(p, w, true)}<div class="sub">${this._sub(p)}</div>${text}${code}</div>`;
    });
    return `<div class="wall">${doors.join("")}</div>`;
  }

  _what(p, section, w) {
    const parts = [];
    if (section === "today") {
      parts.push(`<span class="time">${this._window(p, w)}</span>`);
      if (p.delayed) parts.push(`<span class="bad">${w.delayed}</span>`);
    } else if (section === "pickup") {
      parts.push(esc(p.pickup_point || ""));
      if (p.pickup_deadline) parts.push(`${w.until} <span class="time">${esc(this._deadline(p.pickup_deadline))}</span>`);
    } else if (section === "way") {
      if (p.status === "problem") parts.push(`<span class="bad">${w.problem}</span>`);
      parts.push(esc(p.last_event || (p.status === "problem" ? "" : w[p.status] || w.in_transit)));
      if (p.planned_from) parts.push(`<span class="time">${esc(this._day(new Date(p.planned_from)))}</span>`);
      else if (p.last_event_at) parts.push(esc(this._ago(p.last_event_at)));
    } else if (p.delivered_at) {
      parts.push(esc(this._ago(p.delivered_at)));
    }
    const code = p.pickup_code && section !== "done" ? `<div><span class="code">${w.code}: ${esc(p.pickup_code)}</span></div>` : "";
    return parts.filter(Boolean).join(" · ") + code;
  }

  _time(date) {
    const f = this._hass.locale?.time_format;
    const hour12 = f === "12" ? true : f === "24" ? false : undefined;
    return date.toLocaleTimeString(langOf(this._hass), { hour: "2-digit", minute: "2-digit", hour12 });
  }

  _day(date) {
    return date.toLocaleDateString(langOf(this._hass), { month: "short", day: "numeric", weekday: "short" });
  }

  _window(p, w) {
    if (!p.planned_from || !p.planned_to) return w.allday;
    const [from, to] = [new Date(p.planned_from), new Date(p.planned_to)];
    return to - from > 82800000 - 1 ? w.allday : `${esc(this._time(from))} – ${esc(this._time(to))}`;
  }

  _deadline(value) {
    const date = new Date(value.length === 10 ? `${value}T12:00:00` : value);
    return value.length === 10 ? this._day(date) : `${this._day(date)} ${this._time(date)}`;
  }

  _ago(value) {
    const minutes = Math.round((new Date(value) - Date.now()) / 6e4);
    const f = new Intl.RelativeTimeFormat(langOf(this._hass), { numeric: "auto" });
    if (Math.abs(minutes) < 60) return f.format(minutes, "minute");
    if (Math.abs(minutes) < 1440) return f.format(Math.round(minutes / 60), "hour");
    return f.format(Math.round(minutes / 1440), "day");
  }

  _add(state, w, look) {
    return this._config.add && state ? `<button type="button" class="${look}"><ha-icon icon="mdi:plus"></ha-icon>${w.add}</button>` : "";
  }

  _ask() {
    const w = wordsOf(this._hass);
    const box = document.createElement("dialog");
    box.setAttribute("aria-labelledby", "add-title");
    box.innerHTML = `<style>${CSS_DIALOG}</style><form novalidate><h2 id="add-title">${w.add}</h2>
      <label>${w.add_number}<input name="number" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="60"></label>
      <label>${w.add_name}<input name="name" autocomplete="off" maxlength="80"><small>${w.add_name_help}</small></label>
      <label>${w.add_carrier}<input name="carrier" autocomplete="off" maxlength="40"><small>${w.add_carrier_help}</small></label>
      <div class="error" role="alert"></div>
      <div class="foot"><button type="button">${w.add_cancel}</button><button type="submit">${w.add_save}</button></div></form>`;
    const form = box.querySelector("form");
    const error = box.querySelector(".error");
    const save = box.querySelector("[type=submit]");
    box.querySelector(".foot button").addEventListener("click", () => box.close());
    box.addEventListener("close", () => box.remove());
    for (const kind of ["keydown", "keyup", "keypress"]) box.addEventListener(kind, (ev) => ev.stopPropagation()); // Home Assistant has shortcuts on letters
    form.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      if (save.disabled) return;
      const value = (name) => form.elements[name].value.trim();
      const data = { tracking_number: value("number") };
      if (value("name")) data.name = value("name");
      if (value("carrier")) data.carrier = value("carrier");
      error.textContent = "";
      save.disabled = true;
      try {
        await this._hass.callService("multiparcel", "add_parcel", data, undefined, false);
        box.close();
      } catch (err) {
        const wrong = { invalid_number: "number", unknown_carrier: "carrier" }[err?.translation_key];
        error.textContent = wrong === "number" ? w.add_bad_number : wrong ? w.add_bad_carrier : w.add_failed;
        if (wrong) form.elements[wrong].focus();
      }
      save.disabled = false;
    });
    this.shadowRoot.append(box);
    box.showModal();
    form.elements.number.focus();
  }

  _click(ev) {
    if (ev.target.closest(".add")) {
      this._ask();
      return;
    }
    const button = ev.target.closest("button[data-barcode]");
    if (!button) return;
    button.disabled = true;
    Promise.resolve(this._hass.callService("multiparcel", "mark_received", { barcode: button.dataset.barcode }))
      .catch(() => { button.disabled = false; });
  }
}

class MultiParcelCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = config;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _render() {
    if (!this._hass || !this._config) return;
    const w = wordsOf(this._hass);
    if (!this._form) {
      this._form = document.createElement("ha-form");
      this._form.addEventListener("value-changed", (ev) => {
        ev.stopPropagation();
        const config = { ...ev.detail.value };
        if (!config.mailboxes?.length) delete config.mailboxes;
        this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
      });
      this.append(this._form);
    }
    const parcels = this._hass.states[SENSOR]?.attributes?.parcels || [];
    const boxes = [...new Set([...parcels.flatMap((p) => p.mailboxes || []), ...(this._config.mailboxes || [])])];
    const names = { layout: w.cfg_layout, title: w.cfg_title, design: w.cfg_design, hide_empty: w.cfg_hide, logos: w.cfg_logos, add: w.cfg_add, max: w.cfg_max, mailboxes: w.cfg_boxes };
    this._form.hass = this._hass;
    this._form.computeLabel = (field) => names[field.name];
    this._form.schema = [
      { name: "layout", selector: { select: { mode: "dropdown", options: LAYOUTS.map((value) => ({ value, label: w[`cfg_l_${value}`] })) } } },
      { name: "title", selector: { text: {} } },
      { name: "design", selector: { select: { mode: "dropdown", options: [
        { value: "color", label: w.cfg_color }, { value: "theme", label: w.cfg_theme }] } } },
      { name: "max", selector: { number: { min: 1, max: 50, mode: "box" } } },
      { name: "logos", selector: { boolean: {} } },
      { name: "add", selector: { boolean: {} } },
      { name: "hide_empty", selector: { boolean: {} } },
      ...(boxes.length > 1 || this._config.mailboxes ? [{ name: "mailboxes", selector: { select: { multiple: true, options: boxes } } }] : []),
    ];
    this._form.data = { layout: "list", design: "color", max: 10, logos: true, add: true, hide_empty: false, ...this._config };
  }
}

if (!customElements.get("multiparcel-card")) {
  customElements.define("multiparcel-card", MultiParcelCard);
  customElements.define("multiparcel-card-editor", MultiParcelCardEditor);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "multiparcel-card",
    name: "MultiParcel",
    description: "Parcels from your inbox / Csomagok a leveleidből",
    preview: true,
  });
}
