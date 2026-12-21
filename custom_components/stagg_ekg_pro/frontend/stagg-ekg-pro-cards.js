/*
 * Dashboard cards for the Fellow Stagg EKG Pro integration.
 *
 *   type: custom:stagg-ekg-pro-display-card   # the kettle's round screen, with a power button
 *   type: custom:stagg-ekg-pro-brew-card      # big screen, favourite temperatures, one button (tablets)
 *   type: custom:stagg-ekg-pro-card           # every control and reading
 *   entity: water_heater.stagg_ekg_pro
 *
 * The integration loads this file on every dashboard. No build step: plain web components.
 */

const DOMAIN = "stagg_ekg_pro";
const VERSION = "0.2.0";

const STATE_LABELS = {
  off: "Off",
  standby: "Standby",
  heating: "Heating",
  pre_boil: "Pre-boil",
  holding: "Holding",
  no_water: "No water",
  fault: "Fault",
  updating: "Updating",
  unknown: "Unknown",
};
const WATER_LABELS = { present: "Water in it", unknown: "Water unknown", likely_empty: "Likely empty" };
const OPTION_LABELS = {
  hold_time: { 0: "Off", 15: "15 min", 30: "30 min", 45: "45 min", 60: "60 min" },
  units: { celsius: "°C", fahrenheit: "°F" },
  clock_display: { off: "Off", digital: "Digital", analog: "Analogue" },
  language: {
    english: "English",
    french: "French",
    spanish: "Spanish",
    chinese_simplified: "Chinese (simplified)",
    chinese_traditional: "Chinese (traditional)",
  },
};

/** The kettle's other entities, found through the device the water heater belongs to. */
function siblings(hass, waterHeaterId) {
  const main = hass.entities?.[waterHeaterId];
  const found = {};
  if (!main?.device_id) return found;
  for (const entry of Object.values(hass.entities)) {
    if (entry.device_id === main.device_id && entry.platform === DOMAIN && entry.translation_key) {
      found[entry.translation_key] = entry.entity_id;
    }
  }
  return found;
}

function firstKettle(hass) {
  return Object.values(hass.entities || {}).find(
    (e) => e.platform === DOMAIN && e.entity_id.startsWith("water_heater.")
  )?.entity_id;
}

function fmt(value, digits = 0) {
  return typeof value === "number" && !Number.isNaN(value) ? value.toFixed(digits) : "--";
}

const DEFAULT_COLOR = "#ff5a36";

/** A colour from the card editor or YAML: hex with or without "#", [r, g, b], or any CSS colour. */
function cssColor(value) {
  if (Array.isArray(value)) return `rgb(${value.join(",")})`;
  const text = String(value ?? "").trim();
  if (!text) return "";
  return /^([0-9a-f]{3}|[0-9a-f]{6})$/i.test(text) ? `#${text}` : text;
}

const FIELD_LABELS = {
  color: `Heating colour, as hex (default ${DEFAULT_COLOR})`,
  presets: "Temperatures, separated by commas. A name after each is optional, like: 94 Pour-over",
};
const labelFor = (field) => FIELD_LABELS[field.name];

function escapeHtml(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** Shared plumbing: config, hass updates, service calls that report errors as a toast. */
class KettleCardBase extends HTMLElement {
  static getStubConfig(hass) {
    return { entity: firstKettle(hass) || "water_heater.stagg_ekg_pro" };
  }

  static getConfigForm() {
    return {
      schema: [
        {
          name: "entity",
          required: true,
          selector: { entity: { domain: "water_heater", integration: DOMAIN } },
        },
        { name: "color", selector: { text: {} } },
      ],
      computeLabel: labelFor,
    };
  }

  setConfig(config) {
    if (!config?.entity) throw new Error("Set entity: to your kettle (water_heater.…)");
    this._config = config;
    // The heating colour: from the card editor ([r, g, b]) or YAML (any CSS colour). A theme can set
    // --stagg-ekg-pro-color for every card at once.
    const color = cssColor(config.color);
    if (color) this.style.setProperty("--stagg-ekg-pro-color", color);
    else this.style.removeProperty("--stagg-ekg-pro-color");
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      // Don't redraw under someone who is choosing an option or typing; catch up when they leave.
      this.shadowRoot.addEventListener("focusout", () => {
        if (this._dirty) setTimeout(() => this._render(), 0);
      });
    }
    this._render();
  }

  set hass(hass) {
    const previous = this._hass;
    this._hass = hass;
    this._ids = siblings(hass, this._config.entity);
    const watched = [this._config.entity, ...Object.values(this._ids)];
    if (previous && !watched.some((id) => previous.states[id] !== hass.states[id])) return;
    const focused = this.shadowRoot?.activeElement;
    if (focused && /^(SELECT|INPUT)$/.test(focused.tagName)) {
      this._dirty = true;
      return;
    }
    this._render();
  }

  _state(key) {
    const id = key === "kettle" ? this._config.entity : this._ids?.[key];
    return id ? this._hass?.states[id] : undefined;
  }

  get _unit() {
    return this._hass?.config?.unit_system?.temperature || "°C";
  }

  async _call(domain, service, data) {
    try {
      await this._hass.callService(domain, service, data);
    } catch (err) {
      this.dispatchEvent(
        new CustomEvent("hass-notification", {
          detail: { message: err?.message || String(err) },
          bubbles: true,
          composed: true,
        })
      );
    }
  }

  _togglePower() {
    const kettle = this._state("kettle");
    if (!kettle) return;
    const service = kettle.state === "heat" ? "turn_off" : "turn_on";
    this._call("water_heater", service, { entity_id: this._config.entity });
  }

  _moreInfo() {
    this.dispatchEvent(
      new CustomEvent("hass-more-info", {
        detail: { entityId: this._config.entity },
        bubbles: true,
        composed: true,
      })
    );
  }

  /** The kettle's round screen: target above, current temperature large, what it's doing below. */
  _screen(size) {
    const kettle = this._state("kettle");
    const kettleState = this._state("kettle_state")?.state;
    const onBase = this._state("on_base")?.state !== "off";
    const current = kettle?.attributes.current_temperature;
    const target = kettle?.attributes.temperature;
    const label = !kettle
      ? "Not found"
      : !onBase
        ? "Lifted"
        : STATE_LABELS[kettleState] || (kettle.state === "heat" ? "Heating" : "Off");
    const active = kettle?.state === "heat";
    const hot = kettleState === "holding";
    const ring = 2 * Math.PI * 46;
    const progress =
      typeof current === "number" && typeof target === "number" && target > 20
        ? Math.min(1, Math.max(0, (current - 20) / (target - 20)))
        : 0;
    const arc = active ? (hot ? "var(--kettle-hold)" : "var(--kettle-heat)") : "var(--kettle-idle)";
    return `
      <div class="screen" style="--size:${typeof size === "number" ? `${size}px` : size}" title="${escapeHtml(label)}">
        <svg viewBox="0 0 100 100" aria-hidden="true">
          <circle cx="50" cy="50" r="46" class="track"/>
          <circle cx="50" cy="50" r="46" class="arc" style="stroke:${arc};stroke-dasharray:${
            ring * progress
          } ${ring}"/>
        </svg>
        <div class="readout">
          <div class="target">${fmt(target)}°</div>
          <div class="current">${onBase ? fmt(current) : "--"}<span>°</span></div>
          <div class="label">${escapeHtml(label)}</div>
        </div>
      </div>`;
  }

  _powerButton(text) {
    const active = this._state("kettle")?.state === "heat";
    return `<button class="power ${active ? "on" : ""}" id="power" aria-pressed="${active}">
        <ha-icon icon="mdi:power"></ha-icon>${text ? `<span>${active ? "Switch off" : "Heat"}</span>` : ""}
      </button>`;
  }
}

const BASE_STYLE = `
  :host {
    --kettle-screen: #0b0b0b;
    --kettle-track: #262626;
    --kettle-heat: var(--stagg-ekg-pro-color, #ff5a36); /* DEFAULT_COLOR */
    --kettle-hold: #e5e5e5;
    --kettle-idle: #3a3a3a;
  }
  ha-card { padding: 16px; }
  .screen {
    position: relative; width: var(--size); aspect-ratio: 1; border-radius: 50%;
    background: var(--kettle-screen); box-shadow: inset 0 0 0 1px #1f1f1f; cursor: pointer;
    flex: none; container-type: inline-size;
  }
  .screen svg { position: absolute; inset: 0; transform: rotate(-90deg); }
  .screen .track { fill: none; stroke: var(--kettle-track); stroke-width: 3; }
  .screen .arc { fill: none; stroke-width: 3; stroke-linecap: round; transition: stroke-dasharray .6s; }
  .readout {
    position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center;
    justify-content: center; color: #f5f5f5; font-family: var(--ha-font-family-body, inherit);
  }
  .target { font-size: 8.5cqw; color: #a3a3a3; }
  .current { font-size: 30cqw; font-weight: 300; line-height: 1; letter-spacing: -.02em; }
  .current span { font-size: .45em; vertical-align: top; margin-left: .04em; }
  .label {
    margin-top: 3cqw; font-size: 6.5cqw; color: #a3a3a3;
    text-transform: uppercase; letter-spacing: .12em;
  }
  button {
    font: inherit; color: var(--primary-text-color); background: var(--secondary-background-color);
    border: 1px solid var(--divider-color); border-radius: 999px; cursor: pointer;
  }
  .power { display: inline-flex; align-items: center; gap: 6px; padding: 8px 14px; }
  .power.on { background: var(--kettle-heat); border-color: var(--kettle-heat); color: #fff; }
`;

/* ---------------------------------------------------------------------------------------------- */

class StaggKettleDisplayCard extends KettleCardBase {
  getCardSize() {
    return 4;
  }

  getGridOptions() {
    return { columns: 6, rows: 4, min_columns: 4, min_rows: 3 };
  }

  _render() {
    if (!this.shadowRoot || !this._config) return;
    this.shadowRoot.innerHTML = `
      <style>${BASE_STYLE}
        ha-card { display: flex; flex-direction: column; align-items: center; gap: 14px; }
        .power { padding: 10px; }
      </style>
      <ha-card>
        ${this._screen(this._config.size || "min(100%, 180px)")}
        ${this._powerButton(false)}
      </ha-card>`;
    this.shadowRoot.querySelector(".screen").addEventListener("click", () => this._moreInfo());
    this.shadowRoot.getElementById("power").addEventListener("click", () => this._togglePower());
  }
}

/* ---------------------------------------------------------------------------------------------- */

class StaggKettleCard extends KettleCardBase {
  getCardSize() {
    return 8;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  _select(key) {
    const entity = this._state(key);
    if (!entity) return "";
    const labels = OPTION_LABELS[key] || {};
    const options = (entity.attributes.options || [])
      .map(
        (o) => `<option value="${escapeHtml(o)}" ${o === entity.state ? "selected" : ""}>${escapeHtml(
          labels[o] ?? o
        )}</option>`
      )
      .join("");
    return `<select data-select="${this._ids[key]}">${options}</select>`;
  }

  _number(key, suffix = "") {
    const entity = this._state(key);
    if (!entity) return "";
    const { min, max, step } = entity.attributes;
    return `<input type="number" data-number="${this._ids[key]}" min="${min}" max="${max}" step="${step}"
      value="${escapeHtml(entity.state)}">${suffix}`;
  }

  _render() {
    if (!this.shadowRoot || !this._config) return;
    this._dirty = false;
    const kettle = this._state("kettle");
    const water = this._state("water");
    const lastHeat = this._state("last_heat");
    const preBoil = this._state("pre_boil");
    const target = this._pendingTarget ?? kettle?.attributes.temperature;
    const message = lastHeat?.attributes.message;
    const title = this._config.title || kettle?.attributes.friendly_name || "Stagg EKG Pro";

    this.shadowRoot.innerHTML = `
      <style>${BASE_STYLE}
        .top { display: flex; gap: 18px; align-items: center; }
        .info { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
        h2 { margin: 0; font-size: 1.2em; font-weight: 500; }
        .muted { color: var(--secondary-text-color); font-size: .9em; }
        .chips { display: flex; gap: 6px; flex-wrap: wrap; }
        .chip {
          font-size: .8em; padding: 2px 8px; border-radius: 999px;
          background: var(--secondary-background-color); color: var(--secondary-text-color);
        }
        .chip.warn { background: color-mix(in srgb, var(--kettle-heat) 15%, transparent); color: var(--kettle-heat); }
        .target-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 4px; }
        .target-row button:not(.power) { width: 34px; height: 34px; padding: 0; font-size: 1.2em; }
        .target-row .power { margin-left: 4px; }
        .target-row .value { min-width: 64px; text-align: center; font-size: 1.15em; }
        .settings {
          display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px 14px;
          margin-top: 16px; padding-top: 14px; border-top: 1px solid var(--divider-color);
        }
        .settings label { display: flex; flex-direction: column; gap: 4px; font-size: .8em;
          color: var(--secondary-text-color); }
        select, input[type=number] {
          font: inherit; font-size: 1.1em; color: var(--primary-text-color);
          background: var(--secondary-background-color); border: 1px solid var(--divider-color);
          border-radius: 8px; padding: 6px 8px; width: 100%; box-sizing: border-box;
        }
        input[type=range] { width: 100%; accent-color: var(--primary-color); }
        .toggle { padding: 6px 10px; border-radius: 8px; font-size: 1.1em; text-align: left; }
        .toggle.on { border-color: var(--primary-color); color: var(--primary-color); }
      </style>
      <ha-card>
        <div class="top">
          ${this._screen(132)}
          <div class="info">
            <h2>${escapeHtml(title)}</h2>
            <div class="chips">
              ${this._state("on_base")?.state === "off" ? `<span class="chip warn">Off its base</span>` : ""}
              ${water && water.state !== "unknown" ? `<span class="chip ${water.state === "likely_empty" ? "warn" : ""}">${
                WATER_LABELS[water.state] || water.state
              }</span>` : ""}
            </div>
            ${message ? `<div class="muted">${escapeHtml(message)}</div>` : ""}
            <div class="target-row">
              <button id="down" aria-label="Lower target">−</button>
              <span class="value">${fmt(target, target % 1 ? 1 : 0)} ${escapeHtml(this._unit)}</span>
              <button id="up" aria-label="Raise target">+</button>
              ${this._powerButton(true)}
            </div>
          </div>
        </div>
        <div class="settings">
          <label>Hold ${this._select("hold_time")}</label>
          <label>Pre-boil
            <button class="toggle ${preBoil?.state === "on" ? "on" : ""}" id="preboil">${
              preBoil?.state === "on" ? "On" : "Off"
            }</button>
          </label>
          <label>Chime ${this._state("chime_volume")?.state ?? ""}
            <input type="range" min="0" max="10" step="1" id="chime"
              value="${escapeHtml(this._state("chime_volume")?.state ?? 0)}">
          </label>
          <label>Units ${this._select("units")}</label>
          <label>Clock ${this._select("clock_display")}</label>
          <label>Altitude (m) ${this._number("altitude")}</label>
          <label>Language ${this._select("language")}</label>
          <label>Clock time <button class="toggle" id="sync">Sync now</button></label>
        </div>
      </ha-card>`;

    const root = this.shadowRoot;
    root.querySelector(".screen").addEventListener("click", () => this._moreInfo());
    root.getElementById("power").addEventListener("click", () => this._togglePower());
    root.getElementById("down").addEventListener("click", () => this._nudge(-1));
    root.getElementById("up").addEventListener("click", () => this._nudge(1));
    root.getElementById("preboil")?.addEventListener("click", () =>
      this._call("switch", preBoil?.state === "on" ? "turn_off" : "turn_on", { entity_id: this._ids.pre_boil })
    );
    root.getElementById("chime")?.addEventListener("change", (e) =>
      this._call("number", "set_value", { entity_id: this._ids.chime_volume, value: Number(e.target.value) })
    );
    root.getElementById("sync")?.addEventListener("click", () =>
      this._call("button", "press", { entity_id: this._ids.sync_clock })
    );
    root.querySelectorAll("select[data-select]").forEach((el) =>
      el.addEventListener("change", () =>
        this._call("select", "select_option", { entity_id: el.dataset.select, option: el.value })
      )
    );
    root.querySelectorAll("input[data-number]").forEach((el) =>
      el.addEventListener("change", () =>
        this._call("number", "set_value", { entity_id: el.dataset.number, value: Number(el.value) })
      )
    );
  }

  /** Step the target by 1 degree; wait for a pause in clicks before sending it to the kettle. */
  _nudge(direction) {
    const kettle = this._state("kettle");
    if (!kettle) return;
    const { min_temp: min, max_temp: max } = kettle.attributes;
    const base = this._pendingTarget ?? kettle.attributes.temperature;
    this._pendingTarget = Math.min(max, Math.max(min, Math.round(base) + direction));
    this.shadowRoot.querySelector(".target-row .value").textContent = `${this._pendingTarget} ${this._unit}`;
    clearTimeout(this._nudgeTimer);
    this._nudgeTimer = setTimeout(() => {
      const temperature = this._pendingTarget;
      this._pendingTarget = undefined;
      this._call("water_heater", "set_temperature", { entity_id: this._config.entity, temperature });
    }, 700);
  }
}

/* ---------------------------------------------------------------------------------------------- */

const DEFAULT_PRESETS = { "°C": [85, 90, 94, 100], "°F": [185, 194, 201, 212] };

/** Presets from YAML (a list) or the visual editor (text like "85, 90, 94 Pour-over, 100"). */
function parsePresets(raw, unit) {
  const items = Array.isArray(raw) ? raw : typeof raw === "string" ? raw.split(",") : null;
  const parsed = (items || [])
    .map((item) => {
      if (typeof item === "number") return { temperature: item };
      if (item && typeof item === "object") return { temperature: Number(item.temperature), name: item.name };
      const match = String(item).trim().match(/^(\d+(?:\.\d+)?)\s*°?\s*(.*)$/);
      return match ? { temperature: Number(match[1]), name: match[2] || undefined } : null;
    })
    .filter((p) => p && Number.isFinite(p.temperature));
  return parsed.length ? parsed : (DEFAULT_PRESETS[unit] || DEFAULT_PRESETS["°C"]).map((t) => ({ temperature: t }));
}

class StaggKettleBrewCard extends KettleCardBase {
  static getConfigForm() {
    return {
      schema: [...super.getConfigForm().schema, { name: "presets", selector: { text: {} } }],
      computeLabel: labelFor,
    };
  }

  getCardSize() {
    return 7;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  _render() {
    if (!this.shadowRoot || !this._config) return;
    const kettle = this._state("kettle");
    const water = this._state("water");
    const onBase = this._state("on_base")?.state !== "off";
    const active = kettle?.state === "heat";
    const target = kettle?.attributes.temperature;
    // The kettle's maximum depends on its altitude setting, so "100 Boil" becomes 99.5 at 120 m.
    const max = kettle?.attributes.max_temp ?? Infinity;
    const presets = parsePresets(this._config.presets, this._unit).map((p) => ({
      ...p,
      temperature: Math.min(p.temperature, max),
    }));
    const selected = (p) => Math.abs(p.temperature - target) < 0.3;
    const message = this._state("last_heat")?.attributes.message;
    const warning = !kettle
      ? ""
      : !onBase
        ? "Off its base"
        : water?.state === "likely_empty"
          ? "Likely empty: refill and lift it once"
          : "";

    this.shadowRoot.innerHTML = `
      <style>${BASE_STYLE}
        ha-card { display: flex; flex-direction: column; align-items: center; gap: 18px; padding: 20px; }
        .presets { display: grid; grid-template-columns: repeat(${Math.min(presets.length, 4)}, 1fr);
          gap: 8px; width: 100%; }
        .preset { padding: 12px 4px; border-radius: 14px; display: flex; flex-direction: column;
          align-items: center; gap: 2px; font-size: 1.35em; font-weight: 400; }
        .preset small { font-size: .55em; color: var(--secondary-text-color); white-space: nowrap;
          overflow: hidden; text-overflow: ellipsis; max-width: 100%; }
        .preset.selected { border-color: var(--primary-text-color); box-shadow: inset 0 0 0 1px var(--primary-text-color); }
        .go { width: 100%; justify-content: center; padding: 16px; font-size: 1.15em; border-radius: 16px; }
        .go ha-icon { --mdc-icon-size: 22px; }
        .note { color: var(--secondary-text-color); font-size: .9em; text-align: center; }
        .note.warn { color: var(--kettle-heat); }
      </style>
      <ha-card>
        ${this._screen(this._config.size || "min(100%, 300px)")}
        <div class="presets">
          ${presets
            .map(
              (p, i) => `<button class="preset ${selected(p) ? "selected" : ""}" data-preset="${i}"
                aria-pressed="${selected(p)}">
                ${escapeHtml(fmt(p.temperature, p.temperature % 1 ? 1 : 0))}°
                ${p.name ? `<small>${escapeHtml(p.name)}</small>` : ""}
              </button>`
            )
            .join("")}
        </div>
        <button class="power go ${active ? "on" : ""}" id="power" aria-pressed="${active}">
          <ha-icon icon="mdi:power"></ha-icon>
          <span>${active ? "Switch off" : `Heat to ${escapeHtml(fmt(target, target % 1 ? 1 : 0))}°`}</span>
        </button>
        ${warning || message ? `<div class="note ${warning ? "warn" : ""}">${escapeHtml(warning || message)}</div>` : ""}
      </ha-card>`;

    const root = this.shadowRoot;
    root.querySelector(".screen").addEventListener("click", () => this._moreInfo());
    root.getElementById("power").addEventListener("click", () => this._togglePower());
    root.querySelectorAll("[data-preset]").forEach((el) =>
      el.addEventListener("click", () =>
        this._call("water_heater", "set_temperature", {
          entity_id: this._config.entity,
          temperature: presets[Number(el.dataset.preset)].temperature,
        })
      )
    );
  }
}

if (!customElements.get("stagg-ekg-pro-display-card")) {
  customElements.define("stagg-ekg-pro-display-card", StaggKettleDisplayCard);
}
if (!customElements.get("stagg-ekg-pro-brew-card")) {
  customElements.define("stagg-ekg-pro-brew-card", StaggKettleBrewCard);
}
if (!customElements.get("stagg-ekg-pro-card")) {
  customElements.define("stagg-ekg-pro-card", StaggKettleCard);
}

window.customCards = window.customCards || [];
for (const card of [
  {
    type: "stagg-ekg-pro-display-card",
    name: "Stagg EKG Pro: kettle screen",
    description: "The kettle's round screen and a power button.",
  },
  {
    type: "stagg-ekg-pro-brew-card",
    name: "Stagg EKG Pro: brew",
    description: "A big screen, your favourite temperatures and one button. Made for a tablet.",
  },
  {
    type: "stagg-ekg-pro-card",
    name: "Stagg EKG Pro: all controls",
    description: "Temperature, target, heating, and every kettle setting.",
  },
]) {
  if (!window.customCards.some((c) => c.type === card.type)) {
    window.customCards.push({ ...card, preview: true, documentationURL: "https://github.com/matthewzammit/ha-stagg-ekg-pro" });
  }
}

console.info(`%c STAGG-EKG-PRO-CARDS %c ${VERSION} `, "background:#0b0b0b;color:#fff", "background:#e5e5e5;color:#0b0b0b");
