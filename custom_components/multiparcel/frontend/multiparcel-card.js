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
    cfg_title: "Title",
    cfg_design: "Colours",
    cfg_color: "Coloured",
    cfg_theme: "Theme",
    cfg_logos: "Logos of the carriers (from 17TRACK)",
    cfg_hide: "Hide when there is no parcel",
    cfg_max: "Most rows",
    cfg_boxes: "Only these mailboxes",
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
    cfg_title: "Cím",
    cfg_design: "Színek",
    cfg_color: "Színes",
    cfg_theme: "Téma",
    cfg_logos: "Szállítók logói (a 17TRACK-től)",
    cfg_hide: "Elrejtés, ha nincs csomag",
    cfg_max: "Legtöbb sor",
    cfg_boxes: "Csak ezek a postafiókok",
  },
};

const COLORS = { today: "#1e88e5", pickup: "#43a047", way: "#8e6cc9", done: "#78909c" };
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

class MultiParcelCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  static getConfigElement() {
    return document.createElement("multiparcel-card-editor");
  }

  setConfig(config) {
    this._config = { design: "color", hide_empty: false, logos: true, max: 10, ...config };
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
    return boxes.length ? all.filter((p) => (p.mailboxes || []).some((m) => boxes.includes(m))) : all;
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
      this.shadowRoot.addEventListener("click", (ev) => this._click(ev));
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
    const title = this._config.title ?? w.title;
    this.shadowRoot.innerHTML =
      `<style>${CSS}</style><ha-card>${title ? `<h2>${esc(title)}</h2>` : ""}${html}</ha-card>`;
  }

  _row(p, section, w) {
    const who = [p.carrier, p.sender].filter(Boolean).map(esc).join(" · ");
    const ai = p.source === "ai" ? `<span class="ai" title="${esc(w.ai)}">AI</span>` : "";
    // only addresses made by the integration, never from a mail
    const link = /^https:\/\//.test(p.url || "")
      ? `<a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer" title="${esc(w.track)}" aria-label="${esc(w.track)}"><ha-icon icon="mdi:map-marker-path"></ha-icon></a>`
      : "";
    const icon = this._config.logos && /^https:\/\//.test(p.carrier_logo || "")
      ? `<span class="icon logo" data-icon="${ICONS[section]}"><img src="${esc(p.carrier_logo)}" alt="" referrerpolicy="no-referrer"></span>`
      : `<span class="icon"><ha-icon icon="${ICONS[section]}"></ha-icon></span>`;
    return `<li>${icon}
      <div class="body"><div class="who">${who}${ai}</div><div class="what">${this._what(p, section, w)}</div></div>
      <div class="acts">${link}<button type="button" data-barcode="${esc(p.barcode)}" title="${esc(w.received)}" aria-label="${esc(`${w.received}: ${p.carrier} ${p.sender || ""}`)}"><ha-icon icon="mdi:check"></ha-icon></button></div></li>`;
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

  _click(ev) {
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
    const names = { title: w.cfg_title, design: w.cfg_design, hide_empty: w.cfg_hide, logos: w.cfg_logos, max: w.cfg_max, mailboxes: w.cfg_boxes };
    this._form.hass = this._hass;
    this._form.computeLabel = (field) => names[field.name];
    this._form.schema = [
      { name: "title", selector: { text: {} } },
      { name: "design", selector: { select: { mode: "dropdown", options: [
        { value: "color", label: w.cfg_color }, { value: "theme", label: w.cfg_theme }] } } },
      { name: "max", selector: { number: { min: 1, max: 50, mode: "box" } } },
      { name: "logos", selector: { boolean: {} } },
      { name: "hide_empty", selector: { boolean: {} } },
      ...(boxes.length > 1 || this._config.mailboxes ? [{ name: "mailboxes", selector: { select: { multiple: true, options: boxes } } }] : []),
    ];
    this._form.data = { design: "color", max: 10, logos: true, hide_empty: false, ...this._config };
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
