// Zeitplan-Seite, Gestaltung wie der Reiter „Zeitplan“ in der Weboberfläche der Module (xtreme-house-core, web_ui.h)
const TX = {
  de: {
    plan: "Zeitplan", uhr: "Zeitschaltuhr", hint: "Läuft im Gerät, auch ohne Home Assistant. Änderungen an der Weboberfläche des Geräts erscheinen hier von selbst.",
    leer: "Noch keine Schaltzeiten.", neu: "Schaltzeit hinzufügen", zeit: "Uhrzeit", aktion: "Aktion", kanal: "Kanal", befehl: "Befehl", wert: "Wert (%)", weg: "Löschen",
    naechste: "Nächste Schaltung", speichern: "Speichern", gespeichert: "Im Gerät gespeichert", verwerfen: "Verwerfen", offline: "Das Gerät ist offline. Änderungen sind erst möglich, wenn es wieder erreichbar ist.",
    passt: "Passt nicht zur jetzigen Betriebsart und wird übersprungen.", tage: "Bitte bei jeder Schaltzeit mindestens einen Wochentag wählen.", uhrzeit: "Bitte bei jeder Schaltzeit eine Uhrzeit eintragen.",
    voll: "Mehr Schaltzeiten passen nicht in das Gerät.", geaendert: "Der Zeitplan wurde inzwischen am Gerät geändert.", neuladen: "Neuen Stand laden", laden: "Warte auf das Gerät …",
    web: "Weboberfläche", geraet: "Gerät", keine: "Kein Modul mit Zeitschaltuhr eingerichtet.", zurueck: "Zurück", an: "aktiv",
    tag: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], a: { off: "Aus", on: "An", open: "Auf", close: "Zu", pos: "Position", dim: "Helligkeit", send: "Senden" },
  },
  en: {
    plan: "Schedule", uhr: "Timer", hint: "Runs in the device, even without Home Assistant. Changes made in the web interface of the device show up here by themselves.",
    leer: "No switching times yet.", neu: "Add switching time", zeit: "Time", aktion: "Action", kanal: "Channel", befehl: "Command", wert: "Value (%)", weg: "Delete",
    naechste: "Next switching", speichern: "Save", gespeichert: "Saved in the device", verwerfen: "Discard", offline: "The device is offline. You can make changes once it is available again.",
    passt: "Does not fit the current mode and is skipped.", tage: "Please choose at least one weekday for every switching time.", uhrzeit: "Please enter a time for every switching time.",
    voll: "The device cannot store more switching times.", geaendert: "The schedule was changed on the device in the meantime.", neuladen: "Load new version", laden: "Waiting for the device …",
    web: "Web interface", geraet: "Device", keine: "No module with a timer set up.", zurueck: "Back", an: "active",
    tag: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], a: { off: "Off", on: "On", open: "Open", close: "Close", pos: "Position", dim: "Brightness", send: "Send" },
  },
};
const DARK = "--bg:#0d0f12;--card:#171a1f;--text:#f1f3f5;--muted:#9aa1ab;--line:#262a31;--accent:#2dd4bf;--accent-ink:#04211d;--accent-soft:#16332f;--shadow:none";
const CSS = `
:host{--bg:#f2f3f5;--card:#fff;--text:#16181c;--muted:#6b7079;--line:#e2e4e8;--accent:#0f766e;--accent-ink:#fff;--accent-soft:#d9f0ec;--shadow:0 1px 2px rgba(16,24,40,.06),0 1px 3px rgba(16,24,40,.08);
display:block;min-height:100vh;background:var(--bg);color:var(--text);font:16px/1.4 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;-webkit-font-smoothing:antialiased}
:host(.dark){${DARK};color-scheme:dark}
*{box-sizing:border-box}
[hidden]{display:none!important}
header{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);padding-top:env(safe-area-inset-top)}
.bar{max-width:820px;margin:0 auto;padding:10px 16px;display:flex;align-items:center;gap:10px}
.bar img{height:34px}
.bar b{display:block;font-size:18px;line-height:1.2;font-weight:650}
.bar small{display:block;font-size:12px;color:var(--muted)}
.back{appearance:none;border:0;background:none;color:var(--text);width:40px;height:40px;margin-left:-10px;border-radius:50%;cursor:pointer;padding:8px}
.back svg{width:24px;height:24px;fill:currentColor;display:block}
.grow{flex:1;min-width:0}
a.pill{text-decoration:none;border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:999px;padding:7px 12px;font-size:14px;white-space:nowrap}
main{max-width:820px;margin:0 auto;padding:0 16px 120px}
h1{font-size:28px;letter-spacing:-.02em;margin:22px 4px 14px}
.card{display:block;background:var(--card);border-radius:18px;box-shadow:var(--shadow);border:1px solid var(--line);padding:16px;margin-bottom:14px;color:inherit;text-decoration:none}
.card.off .body{opacity:.55}
.card h3{margin:0;font-size:17px;font-weight:620}
.row{display:flex;align-items:center;gap:12px}
.kind,.hint,label{font-size:13px;color:var(--muted)}
.hint{margin-top:6px}
.banner{margin:14px 0;padding:12px 14px;border-radius:14px;background:var(--accent-soft);font-size:15px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
.empty{color:var(--muted);padding:30px 6px;text-align:center}
label{display:block;margin-bottom:4px;font-weight:550}
input,select{width:100%;font:inherit;color:var(--text);background:var(--bg);border:1px solid var(--line);border-radius:11px;padding:10px 12px;outline:none;min-height:46px}
select{appearance:none;-webkit-appearance:none;background-image:linear-gradient(45deg,transparent 50%,var(--muted) 50%),linear-gradient(135deg,var(--muted) 50%,transparent 50%);background-position:calc(100% - 17px) 55%,calc(100% - 12px) 55%;background-size:5px 5px;background-repeat:no-repeat;padding-right:30px}
input:focus,select:focus{border-color:var(--accent)}
.switch{appearance:none;position:relative;width:52px;height:32px;border-radius:999px;border:0;background:var(--line);cursor:pointer;transition:background .2s;flex:0 0 auto;padding:0}
.switch::after{content:"";position:absolute;top:2px;left:2px;width:28px;height:28px;border-radius:50%;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.25);transition:transform .2s}
.switch[aria-checked="true"]{background:var(--accent)}
.switch[aria-checked="true"]::after{transform:translateX(20px)}
.days{display:flex;background:var(--bg);border:1px solid var(--line);border-radius:11px;padding:3px;gap:3px;margin:12px 0 10px}
.days button{flex:1;appearance:none;border:0;background:none;color:var(--muted);font:inherit;font-size:14px;font-weight:560;padding:8px 0;border-radius:8px;cursor:pointer}
.days button.on{background:var(--accent);color:var(--accent-ink)}
.fields{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px}
.btns{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:14px}
.btn{appearance:none;background:var(--accent);color:var(--accent-ink);border:1px solid transparent;border-radius:12px;padding:11px 12px;font:inherit;font-size:15px;font-weight:580;cursor:pointer}
.btn.sec{background:var(--bg);color:var(--text);border-color:var(--line)}
.btn.wide{width:100%;margin-top:12px}
button:disabled,input:disabled,select:disabled{opacity:.5;cursor:default}
.actions{position:fixed;left:0;right:0;bottom:0;padding:12px 16px calc(12px + env(safe-area-inset-bottom));background:linear-gradient(to top,var(--bg) 75%,transparent);z-index:6}
.actions .btns{max-width:788px;margin:0 auto}
#toast{position:fixed;left:50%;bottom:90px;transform:translate(-50%,20px);background:var(--text);color:var(--bg);padding:11px 18px;border-radius:999px;font-size:15px;opacity:0;transition:all .25s;pointer-events:none;z-index:9;max-width:90vw;text-align:center}
#toast.show{opacity:1;transform:translate(-50%,0)}`;
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const copy = (v) => JSON.parse(JSON.stringify(v));
const withValue = (a) => a === "pos" || a === "dim";

class XtremeHousePanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" }).innerHTML = `<style>${CSS}</style><header><div class="bar"><button class="back" type="button" data-do="back"><svg viewBox="0 0 24 24"><path d="M20 11H7.83l5.59-5.59L12 4l-8 8 8 8 1.41-1.41L7.83 13H20z"/></svg></button><img src="/xtreme_house_static/icon.png" alt=""><div class="grow"><b>xtreme house</b><small id="name"></small></div><a class="pill" id="web" target="_blank" rel="noreferrer" hidden></a></div></header><main><h1 id="title"></h1><div id="head"></div><div id="body"></div></main><div class="actions" id="save" hidden></div><div id="toast" role="status"></div>`;
    this.shadowRoot.addEventListener("click", (e) => this._click(e));
    this.shadowRoot.addEventListener("change", (e) => this._change(e));
  }

  set hass(hass) {
    const first = !this._hass;
    const lang = this._lang;
    this._hass = hass;
    this._lang = (hass.locale?.language || hass.language || "de").startsWith("de") ? "de" : "en";
    this.classList.toggle("dark", !!hass.themes?.darkMode);
    if (first) this._open();
    else if (lang !== this._lang) this._all();
    else this._head();
  }

  set route(route) {
    this._path = (route?.path || "").split("/").filter(Boolean)[0] || "";
    this._open();
  }

  connectedCallback() {
    this._open();
  }

  disconnectedCallback() {
    this._close();
    this._key = undefined;
  }

  get t() {
    return TX[this._lang || "de"];
  }

  $(id) {
    return this.shadowRoot.getElementById(id);
  }

  _close() {
    this._unsub?.then((f) => f()).catch(() => {});
    this._unsub = undefined;
  }

  _open() {
    if (!this._hass || this._path === undefined || !this.isConnected || this._key === this._path) return;
    this._close();
    const key = (this._key = this._path);
    this._data = this._draft = this._list = this._error = undefined;
    this._base = [];
    this._stale = this._busy = false;
    this._all();
    if (!key) {
      this._hass.callWS({ type: "xtreme_house/plan/list" }).then((list) => {
        if (this._key !== key) return;
        this._list = list;
        this._all();
      }, (e) => this._fail(e));
      return;
    }
    this._unsub = this._hass.connection.subscribeMessage((d) => key === this._key && this._news(d), { type: "xtreme_house/plan/subscribe", key });
    this._unsub.catch((e) => key === this._key && this._fail(e));
  }

  _fail(e) {
    this._error = e?.message || String(e);
    this._all();
  }

  get _dirty() {
    return !!this._draft && !same(this._draft, this._base);
  }

  _news(data) {
    const info = this._data?.info;
    const online = this._data?.online;
    this._data = data;
    if (!data.plan || !data.info) return this._all();
    if (!this._draft || (!this._dirty && !same(this._base, data.plan.slots))) this._take();
    else if (!same(this._base, data.plan.slots)) {
      // Eigene Eingaben nicht überschreiben. Beim Speichern meldet das Gerät nur den neuen Stand
      if (!this._busy) this._stale = true;
      this._head();
    } else {
      this._stale = false;
      if (same(info, data.info) && online === data.online) this._head();
      else this._all();
    }
  }

  _take() {
    this._base = copy(this._data.plan.slots);
    this._draft = copy(this._base);
    this._stale = false;
    this._all();
  }

  _all() {
    this._head();
    this._body();
  }

  _head() {
    const t = this.t, d = this._data;
    this.$("title").textContent = t.plan;
    this.$("name").textContent = d?.name || "";
    this.shadowRoot.querySelector(".back").setAttribute("aria-label", t.zurueck);
    const web = this.$("web");
    web.hidden = !d?.ip;
    if (d?.ip) {
      web.href = `http://${d.ip}/#plan`;
      web.textContent = t.web;
    }
    let html = "";
    if (this._error) html = `<div class="banner">${esc(this._error)}</div>`;
    else if (this._key && d?.plan) {
      const next = this._hass.states[d.next]?.state;
      if (d.online === false) html += `<div class="banner">${esc(t.offline)}</div>`;
      if (this._stale) html += `<div class="banner"><span class="grow">${esc(t.geaendert)}</span><button class="btn" type="button" data-do="reload">${esc(t.neuladen)}</button></div>`;
      html += `<div class="card"><div class="row"><div class="grow"><h3>${esc(t.uhr)}</h3>${next && !["unknown", "unavailable"].includes(next) ? `<div class="kind">${esc(t.naechste)}: ${esc(next)}</div>` : ""}</div><button class="switch" role="switch" type="button" data-do="toggle" aria-label="${esc(t.uhr)}" aria-checked="${d.plan.on}"${this._locked ? " disabled" : ""}></button></div><div class="hint">${esc(t.hint)}</div></div>`;
    }
    // Nur bei Änderungen neu zeichnen: Home Assistant meldet sich mehrmals je Sekunde
    if (html !== this._headHtml) this.$("head").innerHTML = this._headHtml = html;
    const save = this.$("save");
    save.hidden = !this._dirty;
    const bar = `<div class="btns"><button class="btn sec" type="button" data-do="reload"${this._busy ? " disabled" : ""}>${esc(t.verwerfen)}</button><button class="btn" type="button" data-do="save"${this._locked || this._stale ? " disabled" : ""}>${esc(t.speichern)}</button></div>`;
    if (bar !== this._barHtml) save.innerHTML = this._barHtml = bar;
  }

  get _locked() {
    return this._busy || this._data?.online === false;
  }

  _body() {
    const t = this.t, el = this.$("body");
    if (this._error) el.innerHTML = "";
    else if (!this._key) {
      el.innerHTML = !this._list ? "" : this._list.length
        ? this._list.map((m) => `<a class="card" href="/xtreme-house/${esc(encodeURIComponent(m.key))}" data-go="${esc(m.key)}"><h3>${esc(m.name)}</h3></a>`).join("")
        : `<div class="empty">${esc(t.keine)}</div>`;
    } else if (!this._draft) el.innerHTML = `<div class="empty">${esc(t.laden)}</div>`;
    else {
      const ch = this._data.info.ch, dis = this._locked ? " disabled" : "";
      const opt = (v, text, on) => `<option value="${esc(v)}"${on ? " selected" : ""}>${esc(text)}</option>`;
      el.innerHTML = (this._draft.map((s, i) => {
        const c = ch.find((x) => x.c === s.c), acts = c ? [...c.a] : [], fit = acts.includes(s.a);
        if (!fit) acts.push(s.a);
        const at = `data-i="${i}"${dis}`;
        return `<div class="card${s.on ? "" : " off"}"><div class="row"><div class="grow body"><label for="t${i}">${esc(t.zeit)}</label><input id="t${i}" type="time" required value="${esc(s.t)}" data-k="t" ${at}></div><button class="switch" role="switch" type="button" aria-checked="${s.on}" aria-label="${esc(`${s.t} ${t.an}`)}" data-do="on" ${at}></button></div><div class="body">`
          + `<div class="days">${t.tag.map((d, n) => `<button type="button" class="${s.d >> n & 1 ? "on" : ""}" aria-pressed="${!!(s.d >> n & 1)}" data-do="day" data-n="${n}" ${at}>${esc(d)}</button>`).join("")}</div>`
          + `<div class="fields">${ch.length > 1 || !c ? `<div><label for="c${i}">${esc(s.a === "send" ? t.befehl : t.kanal)}</label><select id="c${i}" data-k="c" ${at}>${ch.map((x) => opt(x.c, x.n, x.c === s.c)).join("")}${c ? "" : opt(s.c, s.c, true)}</select></div>` : ""}`
          + (fit && s.a === "send" ? "" : `<div><label for="a${i}">${esc(t.aktion)}</label><select id="a${i}" data-k="a" ${at}>${acts.map((a) => opt(a, t.a[a] || a, a === s.a)).join("")}</select></div>`)
          + `${withValue(s.a) ? `<div><label for="v${i}">${esc(t.wert)}</label><input id="v${i}" type="number" inputmode="numeric" min="0" max="100" value="${esc(s.v)}" data-k="v" ${at}></div>` : ""}</div>`
          + `${fit ? "" : `<div class="hint">${esc(t.passt)}</div>`}</div><button class="btn sec wide" type="button" data-do="del" ${at}>${esc(t.weg)}</button></div>`;
      }).join("") || `<div class="empty">${esc(t.leer)}</div>`)
        + `<button class="btn sec wide" type="button" data-do="add"${dis}>${esc(t.neu)}</button>`;
    }
  }

  _click(e) {
    const go = e.target.closest("[data-go]");
    if (go) {
      e.preventDefault();
      return this._navigate(`/xtreme-house/${encodeURIComponent(go.dataset.go)}`);
    }
    const b = e.target.closest("[data-do]");
    if (!b || b.disabled) return;
    const s = this._draft?.[+b.dataset.i], t = this.t;
    switch (b.dataset.do) {
      case "back":
        if (history.length > 1) return history.back();
        return this._navigate(this._data?.device_id ? `/config/devices/device/${this._data.device_id}` : "/");
      case "toggle": return this._send({ on: !this._data.plan.on });
      case "reload": return this._take();
      case "save": return this._save();
      case "add": {
        const c = this._data.info.ch[0];
        if (!c || this._draft.length >= this._data.info.max) return this._toast(t.voll);
        this._draft.push({ on: true, d: 31, t: "07:00", c: c.c, a: c.a[0], ...(withValue(c.a[0]) ? { v: 50 } : {}) });
        break;
      }
      case "on": s.on = !s.on; break;
      case "day": s.d ^= 1 << +b.dataset.n; break;
      case "del": this._draft.splice(+b.dataset.i, 1); break;
    }
    this._all();
  }

  _change(e) {
    const k = e.target.dataset.k, s = this._draft?.[+e.target.dataset.i], v = e.target.value;
    if (!k || !s) return;
    if (k === "t") s.t = v.slice(0, 5);
    else if (k === "v") s.v = e.target.value = Math.min(100, Math.max(0, Math.round(+v || 0)));
    else {
      if (k === "c") {
        s.c = +v;
        const acts = this._data.info.ch.find((x) => x.c === s.c)?.a || [];
        if (!acts.includes(s.a)) s.a = acts[0];
      } else s.a = v;
      if (withValue(s.a)) s.v ??= 50;
      else delete s.v;
      this._body();
    }
    this._head();
  }

  _save() {
    if (this._draft.some((s) => !s.d)) return this._toast(this.t.tage);
    if (this._draft.some((s) => !/^\d\d:\d\d$/.test(s.t))) return this._toast(this.t.uhrzeit);
    this._send({ slots: this._draft, base: this._base }).then((ok) => {
      if (!ok) return;
      this._take();
      this._toast(this.t.gespeichert);
    });
  }

  async _send(change) {
    const key = this._key;
    this._busy = true;
    this._all();
    let error;
    try {
      await this._hass.callWS({ type: "xtreme_house/plan/set", key, ...change });
    } catch (e) {
      error = e;
    }
    if (key !== this._key) return false;
    this._busy = false;
    if (error) {
      this._stale = error.code === "changed" || (this._dirty && !same(this._base, this._data.plan.slots));
      this._toast(error.code === "changed" ? this.t.geaendert : error.message || String(error));
    }
    this._all();
    return !error;
  }

  _navigate(path) {
    history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  _toast(text) {
    const el = this.$("toast");
    el.textContent = text;
    el.classList.add("show");
    clearTimeout(this._timer);
    this._timer = setTimeout(() => el.classList.remove("show"), 3500);
  }
}
if (!customElements.get("xtreme-house-panel")) customElements.define("xtreme-house-panel", XtremeHousePanel);
