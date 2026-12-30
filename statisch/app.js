/* Druckreif - Oberflaeche. Kein Framework, kein Build-Schritt.
   Rahmen: links die Seitenleiste (Werke, Projekte, unten das Zahnrad), rechts der
   Hauptbereich mit Kopfleiste.
   Seiten: Alle Werke, ein Projekt, ein Werk (Arbeitsplatz mit drei Arbeitsschritten -
   Inhalt, Gestaltung, Veroeffentlichung; links Navigator, Mitte Werkbereich, rechts
   Vorschau) und die Einstellungen. */
"use strict";

const $ = (s, w = document) => w.querySelector(s);
const $$ = (s, w = document) => [...w.querySelectorAll(s)];

/** Baut ein Element. Texte immer als textContent - nie innerHTML mit Daten. */
function h(tag, attrs = {}, ...kinder) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "dataset") Object.assign(el.dataset, v);
    else if (k in el && typeof v !== "string") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kind of kinder.flat()) {
    if (kind === undefined || kind === null || kind === false) continue;
    el.append(kind instanceof Node ? kind : document.createTextNode(String(kind)));
  }
  return el;
}
/** Wie replaceChildren, aber ohne Luecken (null, false) als Text. */
function fuelle(el, ...kinder) {
  if (ERKLAER.knopf && el !== erklaerFenster() && el.contains(ERKLAER.knopf)) erklaerungSchliessen();
  el.replaceChildren(...kinder.flat().filter((k) => k !== null && k !== undefined && k !== false));
  return el;
}

/* Symbole: schlichte Linien auf 24er-Raster, Farbe vom Text. */
const SYMBOLE = {
  zurueck: "M15 18l-6-6 6-6",
  plus: "M12 5v14M5 12h14",
  x: "M18 6 6 18M6 6l12 12",
  sortieren: "M7 4v16M3.5 7.5 7 4l3.5 3.5M17 20V4M13.5 16.5 17 20l3.5-3.5",
  vorschau: "M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM14 5v14",
  bild: "M4 5h16a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM3 16l5-5 4.5 4.5L15 13l6 5.5M10 9.5a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0z",
  lesen: "M3 5.5h5.5A3.5 3.5 0 0 1 12 9v10.5a3 3 0 0 0-3-3H3zM21 5.5h-5.5A3.5 3.5 0 0 0 12 9v10.5a3 3 0 0 1 3-3h6z",
  pruefen: "M20.5 12a8.5 8.5 0 1 1-17 0 8.5 8.5 0 0 1 17 0zM8.5 12.3l2.4 2.4 4.8-5.2",
  export: "M12 3.5v11M7.5 10l4.5 4.5 4.5-4.5M4.5 19.5h15",
  einstellungen: "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4",
  aktualisieren: "M19.5 9A8 8 0 0 0 5.2 7.2L4 8.5M4 4.5v4h4M4.5 15a8 8 0 0 0 14.3 1.8l1.2-1.3M20 19.5v-4h-4",
  griff: "M9 6h.01M9 12h.01M9 18h.01M15 6h.01M15 12h.01M15 18h.01",
  mehr: "M6 12h.01M12 12h.01M18 12h.01",
  kopie: "M9 9h10v11H9zM15 9V5H5v11h4",
  loeschen: "M4.5 7h15M10 11v6M14 11v6M6.5 7l.8 12.2a1 1 0 0 0 1 .8h7.4a1 1 0 0 0 1-.8L17.5 7M9.5 7V4.5h5V7",
  angaben: "M6.5 3.5h7l4.5 4.5v12a.5.5 0 0 1-.5.5h-11A.5.5 0 0 1 6 20V4a.5.5 0 0 1 .5-.5zM13.5 3.5V8H18M9 12.5h6M9 16h4",
  texte: "M11 20V4M15 20V4M18 4H9.5a4 4 0 0 0 0 8H11",
  anhaengen: "M9 3.5h6v3H9zM8 5H6a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V6a1 1 0 0 0-1-1h-2M12 11v6M9 14h6",
  ordner: "M3.5 7a1.5 1.5 0 0 1 1.5-1.5h4l2 2h8a1.5 1.5 0 0 1 1.5 1.5v8.5A1.5 1.5 0 0 1 19 19H5a1.5 1.5 0 0 1-1.5-1.5z",
  hoch: "M12 19V5M6.5 10.5 12 5l5.5 5.5",
  runter: "M12 5v14M6.5 13.5 12 19l5.5-5.5",
  warn: "M12 4 2.8 19.5h18.4zM12 10v4.5M12 17h.01",
  info: "M20.5 12a8.5 8.5 0 1 1-17 0 8.5 8.5 0 0 1 17 0zM12 11v5.5M12 7.8h.01",
  haken: "M5 12.5l4.5 4.5L19 7",
  feder: "M4.5 19.5l3-1L19 7a2.1 2.1 0 0 0-3-3L4.5 15.5zM14 6l4 4",
  stapel: "M12 4 3 8.5l9 4.5 9-4.5zM3 12.5l9 4.5 9-4.5M3 16.5l9 4.5 9-4.5",
  zeitleiste: "M6 4v16M10 7h9M10 12h6M10 17h8M7.5 7a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0zM7.5 12a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0zM7.5 17a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0z",
  notizbuch: "M6.5 3.5H18a1 1 0 0 1 1 1v15a1 1 0 0 1-1 1H6.5zM9.5 3.5v17M12.5 8H16M12.5 11.5H16M4.5 7h2M4.5 12h2M4.5 17h2",
  buch: "M5.5 4h3v16h-3a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1zM8.5 4h10a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-10M12 8.5h4.5M12 11.5h3",
  drucker: "M7 9V3.5h10V9M7 17H4.5a1 1 0 0 1-1-1v-6a1 1 0 0 1 1-1h15a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1H17M7 14h10v6.5H7z",
  datei: "M6.5 3.5h7l4.5 4.5v12a.5.5 0 0 1-.5.5h-11A.5.5 0 0 1 6 20V4a.5.5 0 0 1 .5-.5zM13.5 3.5V8H18",
  ebook: "M7 3h10a1 1 0 0 1 1 1v16a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1zM10.5 18h3",
  web: "M20.5 12a8.5 8.5 0 1 1-17 0 8.5 8.5 0 0 1 17 0zM3.5 12h17M12 3.5c2.5 2.6 3.5 5.4 3.5 8.5s-1 5.9-3.5 8.5c-2.5-2.6-3.5-5.4-3.5-8.5s1-5.9 3.5-8.5z",
  mappe: "M4 7.5h16a1 1 0 0 1 1 1V19a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V8.5a1 1 0 0 1 1-1zM9 7.5V5.5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2M3 12.5h18",
  sichern: "M5 4h11l3 3v12a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1zM8 4v5h7V4M8 20v-6h8v6",
  hochladen: "M12 15.5v-11M7.5 9 12 4.5 16.5 9M4.5 19.5h15",
  // Seitenleiste und Zahnrad
  leisteZu: "M6.5 4.5h11a3 3 0 0 1 3 3v9a3 3 0 0 1-3 3h-11a3 3 0 0 1-3-3v-9a3 3 0 0 1 3-3zM9 4.5v15M15.5 10l-2 2 2 2",
  leisteAuf: "M6.5 4.5h11a3 3 0 0 1 3 3v9a3 3 0 0 1-3 3h-11a3 3 0 0 1-3-3v-9a3 3 0 0 1 3-3zM9 4.5v15M13.5 10l2 2-2 2",
  zahnrad: "M18.10 9.47L18.46 10.63L20.52 10.80L20.52 13.20L18.46 13.37L18.10 14.53L17.54 15.59L18.87 17.18L17.18 18.87L15.59 17.54L14.53 18.10L13.37 18.46L13.20 20.52L10.80 20.52L10.63 18.46L9.47 18.10L8.41 17.54L6.82 18.87L5.13 17.18L6.46 15.59L5.90 14.53L5.54 13.37L3.48 13.20L3.48 10.80L5.54 10.63L5.90 9.47L6.46 8.41L5.13 6.82L6.82 5.13L8.41 6.46L9.47 5.90L10.63 5.54L10.80 3.48L13.20 3.48L13.37 5.54L14.53 5.90L15.59 6.46L17.18 5.13L18.87 6.82L17.54 8.41ZM14.8 12a2.8 2.8 0 1 1-5.6 0 2.8 2.8 0 0 1 5.6 0z",
  menue: "M4.5 7h15M4.5 12h15M4.5 17h15",
  regal: "M5 4.5h3v15H5zM10 4.5h3v15h-3zM15.2 5.3l2.9-.8 3.4 14.6-2.9.7z",
  chevron: "M9 6l6 6-6 6",
  ordnerOffen: "M3.5 17.5V7A1.5 1.5 0 0 1 5 5.5h4l2 2h7A1.5 1.5 0 0 1 19.5 9v1.5M3.5 17.5 6 11.4A1.5 1.5 0 0 1 7.4 10.5h13a1 1 0 0 1 .9 1.4l-2.5 6.2a1.5 1.5 0 0 1-1.4.9H5a1.5 1.5 0 0 1-1.5-1.5z",
  stift: "M13.5 6.5l4 4M4.5 19.5l1-4.5L15.5 5a2.1 2.1 0 0 1 3 3L8.5 18.5z",
  rausnehmen: "M3.5 7a1.5 1.5 0 0 1 1.5-1.5h4l2 2h8a1.5 1.5 0 0 1 1.5 1.5v8.5A1.5 1.5 0 0 1 19 19H5a1.5 1.5 0 0 1-1.5-1.5zM9.5 13h5",
  rechtschreibung: "M3.5 18.5 8 6.5l4.5 12M5.2 14.5h5.6M14 15l2.6 2.6L21 12.5",
  leer: "",
};
const SVG_NS = "http://www.w3.org/2000/svg";
function icon(name) {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("class", "sym");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  if (name === "mehr" || name === "griff") svg.style.strokeWidth = "2.6";
  const pfad = document.createElementNS(SVG_NS, "path");
  pfad.setAttribute("d", SYMBOLE[name] || "");
  svg.append(pfad);
  return svg;
}

async function api(pfad, optionen = {}) {
  const kopf = { "X-Druckreif": "1" };
  let body = optionen.body;
  if (body && !(body instanceof FormData)) { kopf["Content-Type"] = "application/json"; body = JSON.stringify(body); }
  const antwort = await fetch(pfad, { method: optionen.method || "GET", headers: kopf, body });
  if (antwort.status === 401) { location.href = "/anmelden"; throw new Error("Anmeldung nötig"); }
  const daten = antwort.headers.get("Content-Type")?.includes("json") ? await antwort.json() : await antwort.text();
  if (!antwort.ok) {
    const fehler = new Error(daten?.fehler || `Fehler ${antwort.status}`);
    fehler.status = antwort.status;
    fehler.daten = daten;
    throw fehler;
  }
  return daten;
}

/** Kurze Meldung unten; dauer 0 = bleibt, bis die naechste sie ersetzt. */
function melde(text, fehler = false, dauer = fehler ? 6000 : 2600) {
  const el = $("#meldung");
  el.textContent = text;
  el.classList.toggle("fehler", fehler);
  el.classList.remove("zu");
  clearTimeout(melde.t);
  if (dauer) melde.t = setTimeout(() => { el.classList.add("zu"); melde.t = setTimeout(() => { el.textContent = ""; }, 300); }, dauer);
}

/* Fokus über einen Neuaufbau retten: Bedienelemente mit data-fokus werden an
   ihrem Schlüssel (und ihrer Stelle unter gleichen Schlüsseln) wiedergefunden. */
function fokusMerken(wurzel = document) {
  const el = document.activeElement;
  const schluessel = el?.dataset?.fokus;
  if (!schluessel || !wurzel.contains(el)) return null;
  let auswahl = null;
  try { if (typeof el.selectionStart === "number") auswahl = [el.selectionStart, el.selectionEnd, el.value]; } catch { /* kein Textfeld */ }
  return { el, schluessel, stelle: $$(`[data-fokus="${CSS.escape(schluessel)}"]`, wurzel).indexOf(el), auswahl };
}
function fokusSetzen(merk, wurzel = document) {
  if (!merk || (merk.el.isConnected && document.activeElement === merk.el)) return;
  const gleiche = $$(`[data-fokus="${CSS.escape(merk.schluessel)}"]`, wurzel);
  const ziel = gleiche[merk.stelle] || gleiche[0];
  if (!ziel) return;
  ziel.focus({ preventScroll: true });
  if (merk.auswahl && ziel.value === merk.auswahl[2]) { try { ziel.setSelectionRange(merk.auswahl[0], merk.auswahl[1]); } catch { /* kein Textfeld */ } }
}
window.addEventListener("unhandledrejection", (e) => { melde(e.reason?.message || String(e.reason), true); });

const Z = { vorgaben: null, werk: null, ansicht: "angaben", auswahl: null, umfang: "teil", bilder: [], befunde: null, inhaltZuletzt: null, vorschau: true,
  seite: null, projekt: null, bereich: null, zurueck: null };
const typname = (typ) => Z.vorgaben?.typen[typ] || typ;
const istChronik = () => Z.werk?.typ === "chronik";
const liste = () => (istChronik() ? Z.werk.eintraege : Z.werk.teile);
const neueId = () => Math.random().toString(16).slice(2, 10);
/** Zu welchem Arbeitsschritt eine Ansicht gehoert. */
const MODUS = { angaben: "inhalt", texte: "inhalt", teil: "inhalt", gestaltung: "gestaltung", veroeffentlichung: "veroeffentlichung" };
const merken = (k, v) => { try { localStorage.setItem(`druckreif.${k}`, v); } catch { /* privat */ } };
const gemerkt = (k) => { try { return localStorage.getItem(`druckreif.${k}`); } catch { return null; } };
const FARBE = /^#[0-9a-f]{6}$/i;

/** Wie die Werkarten heissen, wofuer sie stehen und wie ihre Teile heissen. */
const TYP_INFO = {
  kurzgeschichte: { symbol: "feder", text: "Eine Erzählung – ein Text, gern in Abschnitten.", teile: "Abschnitte", teil: "Abschnitt" },
  band: { symbol: "stapel", text: "Mehrere Geschichten oder Kapitel in einem Buch, gern in Teilen.", teile: "Geschichten", teil: "Geschichte" },
  chronik: { symbol: "zeitleiste", text: "Ereignisse entlang einer Zeitleiste, nach Datum geordnet.", teile: "Zeitleiste", teil: "Eintrag" },
  tagebuch: { symbol: "notizbuch", text: "Datierte Einträge, erzählt als Novelle.", teile: "Abschnitte", teil: "Abschnitt" },
};
const typInfo = (typ) => TYP_INFO[typ] || { symbol: "datei", text: "", teile: "Teile", teil: "Teil" };

/** Wie die Teile dieses Werks heissen: In einem Roman sind es Kapitel, keine Geschichten. */
function werkInfo(w = Z.werk) {
  const info = typInfo(w.typ);
  return w.typ === "band" && !/geschicht|erzähl|stories|märchen|fabel/i.test(w.gattung || "") ? { ...info, teile: "Kapitel", teil: "Kapitel" } : info;
}

/** Kurzer Name der Werkart in Kopfleiste und Bibliothek: Bei „Kurzgeschichtenband / Roman“ sagt die Gattung, was es ist. */
function werkart(w) {
  if (w.typ !== "band") return typname(w.typ).split(" / ")[0];
  return !w.gattung ? "Buch" : w.gattung === "Kurzgeschichten" ? "Kurzgeschichtenband" : w.gattung;
}

/* ============================================================ Rahmen */

/* Links eine
   Seitenleiste mit den Werken und Projekten, unten das Zahnrad für die
   Einstellungen. Breite ziehbar (200–460, Doppelklick: 260), einklappbar zur
   Symbolleiste (56). Unter 1024 px immer Symbolleiste, ausgeklappt als Ebene
   über dem Inhalt; unter 760 px eine Schublade, geöffnet über die Kopfleiste. */
const LEISTE = { min: 200, max: 460, vorgabe: 260, schiene: 56 };
const ENG = matchMedia("(max-width: 1023px)"), SCHMAL = matchMedia("(max-width: 759px)");
const jsonGemerkt = (k, vorgabe) => { try { return JSON.parse(gemerkt(k)) ?? vorgabe; } catch { return vorgabe; } };
const leisteBreite = (b) => Math.round(Math.max(LEISTE.min, Math.min(LEISTE.max, b || LEISTE.vorgabe)));
const L = {
  werke: [], projekte: [],
  zu: gemerkt("leisteZu") === "1",
  breite: leisteBreite(Number(gemerkt("leisteBreite"))),
  auf: false,
  offen: new Set(jsonGemerkt("leisteOffen", [])),         // aufgeklappte Projekte
  gefaltet: new Set(jsonGemerkt("leisteGefaltet", [])),   // eingeklappte Abschnitte
  neuesProjekt: null,                                     // Name wird gerade eingegeben
};
const WERK_ZIEHEN = "application/x-druckreif-werk";
const projektVon = (werkId) => L.projekte.find((p) => p.id === L.werke.find((w) => w.id === werkId)?.projekt) || null;
const zahlWerke = (n) => `${n} ${n === 1 ? "Werk" : "Werke"}`;
const nachName = (a, b) => a.name.localeCompare(b.name, "de", { sensitivity: "base", numeric: true });
const leisteMerken = () => { merken("leisteOffen", JSON.stringify([...L.offen])); merken("leisteGefaltet", JSON.stringify([...L.gefaltet])); };

async function leisteLaden() {
  const [werke, projekte] = await Promise.all([api("/api/werke"), api("/api/projekte")]);
  L.werke = werke;
  L.projekte = projekte.sort(nachName);
  leisteZeichnen();
}

/** Nach jeder Änderung an Werken oder Projekten: Seitenleiste und, falls sichtbar, das Regal neu. */
async function auffrischen() {
  await leisteLaden();
  if (Z.seite === "werke" || Z.seite === "projekt") bibliothekZeichnen();
  if (Z.seite === "werk" && Z.werk) kopfZeichnen();
}

/* ---------------------------------------------------------- Aufbau und Breite */

function leisteLayout() {
  const schmal = SCHMAL.matches, eng = ENG.matches;
  if (!eng) L.auf = false;
  const schiene = !L.auf && !schmal && (L.zu || eng);
  const weg = schmal && !L.auf;
  const voll = !schiene && !weg;
  const leiste = $("#leiste"), klappe = $("#leiste-klappe");
  leiste.classList.toggle("schiene", schiene);
  leiste.classList.toggle("ueber", L.auf);
  leiste.classList.toggle("weg", weg);
  document.documentElement.style.setProperty("--leiste-spalte", schmal ? "0px" : schiene || L.auf ? `${LEISTE.schiene}px` : `${L.breite}px`);
  document.documentElement.style.setProperty("--leiste-b", `${L.breite}px`);
  $("#leiste-schleier").hidden = !L.auf;
  $("#haupt").inert = L.auf;                  // über dem Inhalt: Tab bleibt in der Leiste
  fuelle(klappe, icon(voll ? "leisteZu" : "leisteAuf"));
  const text = voll ? "Seitenleiste einklappen" : "Seitenleiste ausklappen";
  klappe.setAttribute("aria-label", text); klappe.title = text;
  klappe.setAttribute("aria-expanded", String(voll));
  $("#kopf-menue").hidden = !schmal;
  $("#kopf-menue").setAttribute("aria-expanded", String(L.auf));
  const griff = $("#leiste-griff");
  griff.setAttribute("aria-valuenow", String(L.breite));
  // In der Symbolleiste tragen die Einträge ihren Namen als Tooltip, ausgeklappt nicht.
  $$(".leiste-oben .leiste-eintrag, .leiste-fuss .leiste-eintrag").forEach((el) => {
    el.dataset.name ||= el.textContent.trim();
    if (schiene) el.title = el.dataset.name; else el.removeAttribute("title");
  });
}

function leisteUmschalten() {
  if (ENG.matches && L.auf) { leisteSchliessen(true); return; }
  if (ENG.matches) L.auf = true;
  else { L.zu = !L.zu; merken("leisteZu", L.zu ? "1" : "0"); }
  leisteLayout();
  if (L.auf) ($("a, button", $("#leiste-liste")) || $("#leiste-klappe")).focus();
}

function leisteSchliessen(fokus = false) {
  if (!L.auf) return;
  L.auf = false;
  leisteLayout();
  if (fokus) (SCHMAL.matches ? $("#kopf-menue") : $("#leiste-klappe")).focus();
}

function leisteGriffVorbereiten() {
  const griff = $("#leiste-griff");
  griff.setAttribute("aria-valuemin", String(LEISTE.min));
  griff.setAttribute("aria-valuemax", String(LEISTE.max));
  const setzen = (b, merkenAuch = true) => {
    L.breite = leisteBreite(b);
    if (merkenAuch) merken("leisteBreite", String(L.breite));
    leisteLayout();
  };
  griff.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    griff.setPointerCapture(e.pointerId);
    document.body.classList.add("zieht-leiste");
    let zuschmal = false;
    const bewegen = (m) => { zuschmal = m.clientX < LEISTE.min - 60; if (!zuschmal) setzen(m.clientX, false); };
    const los = () => {
      document.body.classList.remove("zieht-leiste");
      griff.removeEventListener("pointermove", bewegen); griff.removeEventListener("pointerup", los); griff.removeEventListener("pointercancel", los);
      merken("leisteBreite", String(L.breite));
      if (zuschmal) { L.zu = true; merken("leisteZu", "1"); leisteLayout(); }   // weit nach links gezogen: einklappen
    };
    griff.addEventListener("pointermove", bewegen);
    griff.addEventListener("pointerup", los);
    griff.addEventListener("pointercancel", los);
  });
  griff.addEventListener("dblclick", () => setzen(LEISTE.vorgabe));
  griff.addEventListener("keydown", (e) => {
    const schritt = { ArrowLeft: -16, ArrowRight: 16 }[e.key];
    if (schritt) { e.preventDefault(); setzen(L.breite + schritt); }
    else if (e.key === "Home") { e.preventDefault(); setzen(LEISTE.min); }
    else if (e.key === "End") { e.preventDefault(); setzen(LEISTE.max); }
  });
}

/* ---------------------------------------------------------- Liste */

function leisteAbschnitt(schluessel, titel, zahl, plus, inhalt, leertext) {
  const gefaltet = L.gefaltet.has(schluessel);
  const kopf = h("div", { class: "leiste-abschnitt-kopf" },
    h("button", { type: "button", class: "leiste-abschnitt-titel", "aria-expanded": String(!gefaltet),
      onclick: () => {
        if (L.gefaltet.has(schluessel)) L.gefaltet.delete(schluessel); else L.gefaltet.add(schluessel);
        leisteMerken();
        leisteZeichnen();
        $(`.leiste-abschnitt[data-abschnitt="${schluessel}"] .leiste-abschnitt-titel`)?.focus();
      } },
    icon("chevron"), h("span", {}, titel), zahl ? h("span", { class: "leiste-abschnitt-zahl" }, String(zahl)) : null),
    plus);
  const koerper = gefaltet ? null : (inhalt.length ? h("ul", { class: "leiste-gruppe-liste", role: "list" }, inhalt)
    : h("p", { class: "leiste-leer" }, leertext));
  return h("section", { class: "leiste-abschnitt" + (gefaltet ? " gefaltet" : ""), dataset: { abschnitt: schluessel } }, kopf, koerper);
}

function leisteZeichnen() {
  const werkId = Z.seite === "werk" ? Z.werk?.id : null;
  if (werkId) { const p = projektVon(werkId); if (p) L.offen.add(p.id); }
  $("#leiste-alle-zahl").textContent = L.werke.length ? String(L.werke.length) : "";
  const alle = $("#leiste-alle");
  if (Z.seite === "werke") alle.setAttribute("aria-current", "page"); else alle.removeAttribute("aria-current");
  const zahnrad = $("#knopf-einstellungen");
  if (Z.seite === "einstellungen") zahnrad.setAttribute("aria-current", "page"); else zahnrad.removeAttribute("aria-current");

  const imProjekt = new Map(L.projekte.map((p) => [p.id, []]));
  const ohne = [];
  for (const w of L.werke) (imProjekt.get(w.projekt) || ohne).push(w);

  const projektZeilen = L.projekte.map((p) => projektZeile(p, imProjekt.get(p.id), werkId));
  const neu = L.neuesProjekt ? neueProjektZeile() : null;
  if (neu) projektZeilen.unshift(neu);
  const plus = h("button", { type: "button", class: "symbol klein", "aria-label": "Neues Projekt", title: "Neues Projekt", onclick: () => projektNeu() }, icon("plus"));
  const projekte = leisteAbschnitt("projekte", "Projekte", L.projekte.length, plus, projektZeilen,
    "Projekte ordnen deine Werke – etwa nach Reihe, Thema oder Auftrag.");
  const werke = leisteAbschnitt("werke", "Werke", ohne.length, null, ohne.map((w) => werkZeile(w, werkId)),
    L.werke.length ? "Alle Werke stehen in Projekten." : "Noch keine Werke.");
  ablageZiel(werke, null);
  const aktiv = document.activeElement;
  if (aktiv?.classList.contains("namen-eingabe") && $("#leiste-liste").contains(aktiv)) aktiv.dataset.ersetzt = "1";   // kein Speichern beim Neuzeichnen
  fuelle($("#leiste-liste"), projekte, werke);
  neu?.starten();
}

function projektZeile(p, werke, werkId) {
  const offen = L.offen.has(p.id);
  const umschalten = (an = !L.offen.has(p.id)) => {
    if (an) L.offen.add(p.id); else L.offen.delete(p.id);
    leisteMerken();
    leisteZeichnen();
    $(`[data-projekt="${p.id}"] .leiste-link`)?.focus();
  };
  const link = h("a", { class: "leiste-link", href: `#projekt/${p.id}`, "aria-current": Z.seite === "projekt" && Z.projekt === p.id ? "page" : null,
    onclick: () => { if (!L.offen.has(p.id)) { L.offen.add(p.id); leisteMerken(); } } },
  h("span", { class: "leiste-name" }, p.name));
  const zeile = h("div", { class: "leiste-zeile projekt" },
    h("button", { type: "button", class: "leiste-klapp", "aria-expanded": String(offen),
      "aria-label": `${offen ? "Werke zuklappen" : "Werke zeigen"}: ${p.name}`, onclick: () => umschalten() }, icon(offen ? "ordnerOffen" : "ordner")),
    link,
    werke.length ? h("span", { class: "leiste-zahl" }, String(werke.length)) : null,
    mehrKnopf(`Aktionen für Projekt „${p.name}“`, () => projektMenue(p)));
  zeilenTasten(link, {
    umbenennen: () => projektUmbenennen(p, link.querySelector(".leiste-name")),
    loeschen: () => projektLoeschen(p),
    menue: (anker) => menueOeffnen(projektMenue(p), anker),
    auf: () => umschalten(true), zu: () => umschalten(false),
  });
  zeile.addEventListener("contextmenu", (e) => { e.preventDefault(); menueOeffnen(projektMenue(p), { x: e.clientX, y: e.clientY }); });
  const li = h("li", { class: "leiste-projekt" + (offen ? " offen" : ""), dataset: { projekt: p.id } }, zeile,
    offen ? (werke.length ? h("ul", { class: "leiste-unterliste", role: "list" }, werke.map((w) => werkZeile(w, werkId)))
      : h("p", { class: "leiste-leer eingerueckt" }, "Noch keine Werke – zieh eines hierher.")) : null);
  ablageZiel(li, p.id);
  return li;
}

function neueProjektZeile() {
  const name = h("span", { class: "leiste-name" });
  const li = h("li", { class: "leiste-projekt" }, h("div", { class: "leiste-zeile projekt" },
    h("span", { class: "leiste-klapp" }, icon("ordner")), h("span", { class: "leiste-link" }, name)));
  // Erst in der Seite, dann die Eingabe: sie bekommt den Fokus sofort, kein Tastendruck geht verloren.
  // Zum neuen Projekt geht es nur, wenn man inzwischen nicht selbst woandershin geklickt hat.
  const hashVorher = location.hash;
  li.starten = () => namenEingabe(name, {
    wert: L.neuesProjekt?.wert || "", neu: true,
    eingabe: (wert) => { if (L.neuesProjekt) L.neuesProjekt.wert = wert; },
    platzhalter: "Name des Projekts",
    speichern: async (wert) => {
      const projekt = await api("/api/projekte", { method: "POST", body: { name: wert } });
      const danach = L.neuesProjekt?.danach;
      L.neuesProjekt = null;
      await auffrischen();
      melde(`Projekt „${projekt.name}“ angelegt.`);
      if (danach) await danach(projekt);
      else if (location.hash === hashVorher) location.hash = `projekt/${projekt.id}`;
    },
    fertig: () => { if (L.neuesProjekt) { L.neuesProjekt = null; leisteZeichnen(); } },
  });
  return li;
}

function werkZeile(w, werkId) {
  const titel = w.titel || "Ohne Titel";
  const link = h("a", { class: "leiste-link", href: `#werk/${w.id}`, "aria-current": w.id === werkId ? "page" : null, draggable: "true" },
    icon(typInfo(w.typ).symbol), h("span", { class: "leiste-name" }, titel));
  link.addEventListener("dragstart", (e) => werkZiehen(e, w));
  const name = link.querySelector(".leiste-name");
  const li = h("li", { class: "leiste-zeile werk", dataset: { werk: w.id } }, link, mehrKnopf(`Aktionen für „${titel}“`, () => werkMenue(w, name)));
  zeilenTasten(link, {
    umbenennen: () => werkUmbenennen(w, name),
    loeschen: () => werkLoeschen(w),
    menue: (anker) => menueOeffnen(werkMenue(w, name), anker),
  });
  li.addEventListener("contextmenu", (e) => { e.preventDefault(); menueOeffnen(werkMenue(w, name), { x: e.clientX, y: e.clientY }); });
  return li;
}

function mehrKnopf(beschriftung, eintraege) {
  const knopf = h("button", { type: "button", class: "symbol klein leiste-mehr", "aria-haspopup": "menu", "aria-expanded": "false",
    "aria-label": beschriftung, title: "Weitere Aktionen" }, icon("mehr"));
  knopf.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); menueOeffnen(eintraege(), knopf); });
  return knopf;
}

/** Tasten: F2 umbenennen, Entf löschen, Kontextmenütaste oder Umschalt+F10 öffnet das Menü,
 *  Pfeile wandern durch die Liste, rechts und links klappen ein Projekt auf und zu. */
function zeilenTasten(link, a) {
  link.addEventListener("keydown", (e) => {
    if (e.key === "F2") { e.preventDefault(); a.umbenennen(); }
    else if (e.key === "Delete") { e.preventDefault(); a.loeschen(); }
    else if (e.key === "ContextMenu" || (e.shiftKey && e.key === "F10")) { e.preventDefault(); a.menue(link.closest(".leiste-zeile").querySelector(".leiste-mehr")); }
    else if (e.key === "ArrowRight" && a.auf) { e.preventDefault(); a.auf(); }
    else if (e.key === "ArrowLeft" && a.zu) { e.preventDefault(); a.zu(); }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const alle = $$(".leiste-liste .leiste-link[href]"), i = alle.indexOf(link);
      alle[Math.max(0, Math.min(alle.length - 1, i + (e.key === "ArrowDown" ? 1 : -1)))]?.focus();
    }
  });
}

/* ---------------------------------------------------------- Ziehen in Projekte */

function werkZiehen(e, w) {
  e.dataTransfer.setData(WERK_ZIEHEN, w.id);
  e.dataTransfer.setData("text/plain", w.titel || "");
  e.dataTransfer.effectAllowed = "move";
  document.body.classList.add("zieht-werk");
  e.target.addEventListener("dragend", () => document.body.classList.remove("zieht-werk"), { once: true });
}

function ablageZiel(el, projekt) {
  const passt = (e) => e.dataTransfer.types.includes(WERK_ZIEHEN);
  el.addEventListener("dragover", (e) => {
    if (!passt(e)) return;
    e.preventDefault(); e.stopPropagation();
    e.dataTransfer.dropEffect = "move";
    $$(".leiste .ziel").forEach((x) => x !== el && x.classList.remove("ziel"));
    el.classList.add("ziel");
  });
  el.addEventListener("dragleave", (e) => { if (!el.contains(e.relatedTarget)) el.classList.remove("ziel"); });
  el.addEventListener("drop", (e) => {
    if (!passt(e)) return;
    e.preventDefault(); e.stopPropagation();
    el.classList.remove("ziel");
    document.body.classList.remove("zieht-werk");
    const id = e.dataTransfer.getData(WERK_ZIEHEN);
    const w = L.werke.find((x) => x.id === id);
    if (w && (w.projekt || null) !== projekt) werkVerschieben(w, projekt);
  });
}

/* ---------------------------------------------------------- Menüs der Einträge */

/** Wo der Name eines Werks oder Projekts gerade bearbeitbar zu sehen ist: am Ort des Menüs,
 *  sonst in der Seitenleiste (dafür wird sie aus- und das Projekt aufgeklappt). */
const sichtbar = (el) => Boolean(el && el.isConnected && el.getClientRects().length);
function nameInLeiste(auswahl, projekt) {
  leisteZeigen();
  L.gefaltet.delete(projekt === undefined ? "werke" : "projekte");
  if (projekt) { L.offen.add(projekt); L.gefaltet.delete("projekte"); }
  leisteMerken();
  leisteZeichnen();
  return $(auswahl);
}

function werkMenue(w, nameEl = null) {
  const eigenes = w.projekt || null;
  const ziele = L.projekte.filter((p) => p.id !== eigenes).map((p) =>
    ({ text: p.name, symbol: "ordner", aktion: () => werkVerschieben(w, p.id) }));
  return [
    { text: "Umbenennen", symbol: "stift", taste: "F2", aktion: () => {
      const el = sichtbar(nameEl) ? nameEl
        : nameInLeiste(`.leiste-zeile[data-werk="${w.id}"] .leiste-name`, eigenes ? eigenes : undefined);
      werkUmbenennen(w, el);
    } },
    { text: "Kopie anlegen", symbol: "kopie", aktion: () => werkKopieren(w) },
    { gruppe: L.projekte.length ? "In Projekt verschieben" : "Projekt" },
    ...ziele,
    eigenes ? { text: "Aus dem Projekt nehmen", symbol: "rausnehmen", aktion: () => werkVerschieben(w, null) } : null,
    { text: "Neues Projekt …", symbol: "plus", aktion: () => projektNeu((p) => werkVerschieben(w, p.id)) },
    { trenner: true },
    { text: "In den Papierkorb", symbol: "loeschen", taste: "Entf", gefahr: true, aktion: () => werkLoeschen(w) },
  ].filter(Boolean);
}

function projektMenue(p, nameOrt = null) {
  return [
    { text: "Neues Werk in diesem Projekt", symbol: "plus", aktion: () => neuDialogOeffnen(p.id) },
    { text: "Umbenennen", symbol: "stift", taste: "F2", aktion: () => {
      const imKopf = Z.seite === "projekt" && Z.projekt === p.id ? $("#werktitel") : null;
      const inLeiste = $(`[data-projekt="${p.id}"] .leiste-name`);
      projektUmbenennen(p, nameOrt ?? (imKopf || (sichtbar(inLeiste) ? inLeiste : nameInLeiste(`[data-projekt="${p.id}"] .leiste-name`, null))));
    } },
    { trenner: true },
    { text: "Projekt löschen", symbol: "loeschen", taste: "Entf", gefahr: true, aktion: () => projektLoeschen(p) },
  ];
}

/* ---------------------------------------------------------- Aktionen */

function leisteZeigen() {
  if (ENG.matches) { if (!L.auf) { L.auf = true; leisteLayout(); } }
  else if (L.zu) { L.zu = false; merken("leisteZu", "0"); leisteLayout(); }
}

function projektNeu(danach = null) {
  leisteZeigen();
  L.gefaltet.delete("projekte");
  leisteMerken();
  L.neuesProjekt = { danach };
  leisteZeichnen();
}

function projektUmbenennen(p, el) {
  namenEingabe(el, { wert: p.name, platzhalter: "Name des Projekts", speichern: async (wert) => {
    await api(`/api/projekte/${p.id}`, { method: "PUT", body: { name: wert } });
    await auffrischen();
  } });
}

async function projektLoeschen(p) {
  const zahl = L.werke.filter((w) => w.projekt === p.id).length;
  const hinweis = zahl ? `\n\n${zahl === 1 ? "Das Werk darin bleibt" : `Die ${zahl} Werke darin bleiben`} erhalten und ${zahl === 1 ? "steht" : "stehen"} danach ohne Projekt.` : "";
  if (!confirm(`Projekt „${p.name}“ löschen?${hinweis}`)) return;
  await api(`/api/projekte/${p.id}`, { method: "DELETE" });
  L.offen.delete(p.id);
  leisteMerken();
  melde(`Projekt „${p.name}“ gelöscht.`);
  if (Z.seite === "projekt" && Z.projekt === p.id) location.hash = "werke";
  await auffrischen();
}

async function werkVerschieben(w, projekt) {
  await api(`/api/werke/${w.id}/projekt`, { method: "POST", body: { projekt: projekt || "" } });
  const p = L.projekte.find((x) => x.id === projekt);
  if (p) { L.offen.add(p.id); leisteMerken(); }
  melde(p ? `In „${p.name}“ verschoben.` : "Aus dem Projekt genommen.");
  await auffrischen();
}

/* Ein Werk, das nicht offen ist, wird auf dem Server umbenannt (nur der Titel,
   sonst nichts). Wer es gleich danach öffnet, wartet, bis das durch ist. */
const UMBENENNUNG = new Map();
function werkTitelSetzen(w, wert) {
  if (Z.werk?.id === w.id) {
    Z.werk.titel = wert;
    if (Z.seite === "werk") { kopfZeichnen(); if (Z.ansicht === "angaben") editorZeichnen(); }
    else werkNameZeigen(Z.werk);
    geaendert();
    return speichernJetzt();
  }
  const auftrag = api(`/api/werke/${w.id}/titel`, { method: "PUT", body: { titel: wert } })
    .finally(() => { if (UMBENENNUNG.get(w.id) === auftrag) UMBENENNUNG.delete(w.id); });
  UMBENENNUNG.set(w.id, auftrag);
  return auftrag;
}

function werkUmbenennen(w, el) {
  namenEingabe(el, { wert: w.titel || "", platzhalter: "Titel des Werks", laenge: 200, speichern: async (wert) => {
    await werkTitelSetzen(w, wert);
    await auffrischen();
  } });
}

async function werkKopieren(w) {
  if (Z.werk?.id === w.id) await speichernJetzt();   // die Kopie enthält auch die letzten Änderungen
  const kopie = await api(`/api/werke/${w.id}/kopie`, { method: "POST" });
  melde(`Kopie angelegt: „${kopie.titel}“.`);
  await auffrischen();
}

async function werkLoeschen(w) {
  if (!confirm(`„${w.titel || "Ohne Titel"}“ in den Papierkorb legen?\n\nDas Werk liegt danach im Datenordner unter „papierkorb“ und lässt sich von dort zurückholen.`)) return;
  const offen = Z.werk?.id === w.id;
  if (offen) { await speichernJetzt(); clearTimeout(S.timer); }   // der Papierkorb bekommt den letzten Stand
  try {
    await api(`/api/werke/${w.id}`, { method: "DELETE" });
  } catch (fehler) {
    melde(fehler.message, true);
    return;
  }
  const weiter = w.projekt ? `projekt/${w.projekt}` : "werke";
  if (offen && Z.werk?.id === w.id) { Z.werk = null; speicherZuruecksetzen(); schliesseSeitenfenster(); vorschauLeeren(); }
  if (Z.zurueck === `#werk/${w.id}`) { Z.zurueck = `#${weiter}`; $("#kopf-zurueck").href = Z.zurueck; }
  melde("In den Papierkorb gelegt.");
  if (offen && Z.seite === "werk") location.hash = weiter;
  await auffrischen();
}

/** Name an Ort und Stelle bearbeiten: Eingabe ersetzt den Text, Enter oder Wegklicken speichert, Esc bricht ab. */
function namenEingabe(el, { wert = "", platzhalter = "", laenge = 80, speichern, fertig, eingabe: melden, neu = false }) {
  if (!el) return;
  const eingabe = h("input", { type: "text", class: "namen-eingabe", value: wert, placeholder: platzhalter, maxLength: laenge,
    "aria-label": platzhalter, spellcheck: "false", autocomplete: "off" });
  // Waehrend der Eingabe ist die Zeile nicht ziehbar - sonst verschiebt ein Markieren mit der Maus das Werk.
  const ziehbar = el.closest("[draggable]"), zieh = ziehbar?.getAttribute("draggable");
  ziehbar?.setAttribute("draggable", "false");
  // Danach steht der Fokus wieder auf dem Eintrag - auch wenn die Liste inzwischen neu gezeichnet wurde.
  const vorher = document.activeElement;
  const href = el.closest("a[href]")?.getAttribute("href") || "";
  const bereich = el.closest("#leiste") ? "#leiste" : el.closest("#werkliste") ? "#werkliste" : "";
  const fokusZurueck = () => {
    const ziel = (/^#[a-z]+\/[a-z0-9]+$/.test(href) && bereich ? $(`${bereich} a[href="${href}"]`) : null)
      || (vorher?.isConnected ? vorher : null) || (el.id === "werktitel" ? $("#projekt-mehr") : null);
    ziel?.focus();
  };
  el.hidden = true;
  el.after(eingabe);
  eingabe.focus(); eingabe.select();
  let vorbei = false, laeuft = false;
  const ende = () => {
    if (vorbei) return;
    vorbei = true;
    const hatteFokus = document.activeElement === eingabe || document.activeElement === document.body;
    if (eingabe.isConnected) eingabe.parentNode.removeChild(eingabe);
    el.hidden = false;
    if (ziehbar) { if (zieh === null) ziehbar.removeAttribute("draggable"); else ziehbar.setAttribute("draggable", zieh); }
    fertig?.();
    if (hatteFokus) fokusZurueck();
  };
  const sichern = async () => {
    if (vorbei || laeuft) return;
    const name = eingabe.value.trim();
    if (!name || (name === wert && !neu)) { ende(); return; }
    laeuft = true;
    try { await speichern(name); ende(); }
    catch (fehler) { melde(fehler.message, true); laeuft = false; if (eingabe.isConnected) eingabe.focus(); }
  };
  eingabe.addEventListener("keydown", (e) => {
    e.stopPropagation();
    if (e.key === "Enter") { e.preventDefault(); sichern(); }
    else if (e.key === "Escape") { e.preventDefault(); ende(); }
  });
  eingabe.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); });
  eingabe.addEventListener("input", () => melden?.(eingabe.value));
  eingabe.addEventListener("blur", () => { if (!laeuft && !eingabe.dataset.ersetzt) sichern(); });
}

/* ---------------------------------------------------------- Schwebendes Menü */

/* Ein Menü über allem (Seitenleiste, Regal, Kopf): an einem Knopf oder an der
   Mausposition, Pfeile, Pos1/Ende, Esc und Tab wie bei den übrigen Menüs. */
let schwebend = null;
function menueOeffnen(eintraege, anker) {
  menueSchliessen();
  offenesMenue?.zu();
  const knopf = anker instanceof Element ? anker : null;
  const liste = h("div", { class: "menue-liste schwebend", role: "menu" });
  for (const e of eintraege) {
    if (e.trenner) liste.append(h("div", { class: "menue-trenner", role: "separator" }));
    else if (e.gruppe) liste.append(h("p", { class: "menue-gruppe", role: "presentation" }, e.gruppe));
    else liste.append(h("button", { type: "button", role: "menuitem", class: e.gefahr ? "gefahr" : "", disabled: e.aus,
      onclick: () => { menueSchliessen(true); e.aktion(); } },
    icon(e.symbol || "leer"), h("b", {}, e.text), e.taste ? h("kbd", {}, e.taste) : null));
  }
  document.body.append(liste);
  const r = knopf ? knopf.getBoundingClientRect() : { left: anker.x, right: anker.x, top: anker.y, bottom: anker.y };
  const b = liste.offsetWidth, hoehe = liste.offsetHeight;
  let x = knopf ? r.right - b : r.left, y = r.bottom + 4;
  if (knopf && r.left < window.innerWidth / 2) x = r.left;               // links stehende Knöpfe öffnen nach rechts
  if (y + hoehe > window.innerHeight - 8) y = Math.max(8, r.top - hoehe - 4);
  liste.style.left = `${Math.max(8, Math.min(x, window.innerWidth - b - 8))}px`;
  liste.style.top = `${y}px`;
  knopf?.setAttribute("aria-expanded", "true");
  schwebend = { liste, knopf };
  liste.addEventListener("keydown", (e) => {
    const knoepfe = $$("button:not(:disabled)", liste), i = knoepfe.indexOf(document.activeElement);
    const geh = (n) => { e.preventDefault(); knoepfe[(n + knoepfe.length) % knoepfe.length]?.focus(); };
    if (e.key === "ArrowDown") geh(i + 1);
    else if (e.key === "ArrowUp") geh(i - 1);
    else if (e.key === "Home") geh(0);
    else if (e.key === "End") geh(knoepfe.length - 1);
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); menueSchliessen(true); }
    else if (e.key === "Tab") { e.preventDefault(); menueSchliessen(true); }
  });
  liste.addEventListener("click", (e) => e.stopPropagation());
  $("button:not(:disabled)", liste)?.focus();
}
function menueSchliessen(fokus = false) {
  if (!schwebend) return;
  const { liste, knopf } = schwebend;
  schwebend = null;
  if (liste.isConnected) liste.parentNode.removeChild(liste);
  knopf?.setAttribute("aria-expanded", "false");
  if (fokus && knopf?.isConnected) knopf.focus();
}
document.addEventListener("click", () => menueSchliessen());
window.addEventListener("resize", () => menueSchliessen());
document.addEventListener("scroll", (e) => { if (!schwebend?.liste.contains(e.target)) menueSchliessen(); }, true);

/* ---------------------------------------------------------- Vorbereiten */

function rahmenVorbereiten() {
  const kopf = $(".kopf");
  new ResizeObserver(() => document.documentElement.style.setProperty("--kopf-ist", `${Math.round(kopf.getBoundingClientRect().bottom)}px`)).observe(kopf);
  leisteGriffVorbereiten();
  $("#leiste-klappe").addEventListener("click", leisteUmschalten);
  $("#kopf-menue").addEventListener("click", () => { L.auf = true; leisteLayout(); ($("a, button", $("#leiste-liste")) || $("#leiste-klappe")).focus(); });
  $("#leiste-schleier").addEventListener("click", () => leisteSchliessen());
  $("#leiste-neu").addEventListener("click", () => neuDialogOeffnen());
  $("#leiste-projekte").addEventListener("click", (e) => {
    e.stopPropagation();
    menueOeffnen([
      ...(L.projekte.length ? [{ gruppe: "Projekte" }] : []),
      ...L.projekte.map((p) => ({ text: p.name, symbol: "ordner", aktion: () => { location.hash = `projekt/${p.id}`; } })),
      ...(L.projekte.length ? [{ trenner: true }] : []),
      { text: "Neues Projekt …", symbol: "plus", aktion: () => projektNeu() },
    ], e.currentTarget);
  });
  ENG.addEventListener("change", leisteLayout);
  SCHMAL.addEventListener("change", leisteLayout);
  // Ein Werk aus dem Regal oder der Leiste auf den Abschnitt "Werke" ziehen nimmt es aus dem Projekt.
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || e.defaultPrevented) return;
    if (schwebend || $("dialog[open]") || !$("#seitenfenster").hidden) return;
    if (L.auf) { e.preventDefault(); leisteSchliessen(true); return; }
    if (Z.seite === "einstellungen" && !e.target.closest?.("input, textarea, select")) { e.preventDefault(); einstellungenVerlassen(); }
  });
  leisteLayout();
}

/* ============================================================ Einstellungen */

/* Eine Seite im Hauptbereich: links die Bereiche, rechts Zeilen –
   Titel und ein Satz Erklärung links, das Bedienelement rechts. */
const BEREICHE = [
  { id: "aktualisierung", name: "Aktualisierung", symbol: "aktualisieren", programm: true },
  { id: "ordner", name: "Ordner und Daten", symbol: "ordner", programm: true },
  { id: "rechtschreibung", name: "Rechtschreibung", symbol: "rechtschreibung" },
  { id: "heimnetz", name: "Heimnetz", symbol: "web", programm: true },
  { id: "ueber", name: "Über Druckreif", symbol: "info" },
];
const LINUX = () => Z.vorgaben.art === "linux";
const bereiche = () => BEREICHE.filter((b) => !b.programm || Z.vorgaben.programm);

async function zeigeEinstellungen(bereich) {
  const nr = ++NAV.nr;
  const erlaubt = bereiche();
  const b = erlaubt.find((x) => x.id === bereich) || erlaubt[0];
  if (b.id !== bereich) { history.replaceState(null, "", `#einstellungen/${b.id}`); }
  if (Z.seite !== "einstellungen") Z.zurueck = Z.seite === "werk" && Z.werk ? `#werk/${Z.werk.id}` : Z.seite === "projekt" ? `#projekt/${Z.projekt}` : "#werke";
  await speichernJetzt();                     // ein offenes Werk bleibt geladen – zurück geht es an dieselbe Stelle
  if (nr !== NAV.nr) return;
  Z.bereich = b.id;
  seiteZeigen("einstellungen");
  kopfSetzen("Einstellungen", "", b.name);
  $("#kopf-zurueck").href = Z.zurueck || "#werke";
  document.title = `${b.name} – Einstellungen – Druckreif`;
  const standNeu = $("#knopf-einstellungen").classList.contains("stand-neu");
  fuelle($("#einst-nav"), erlaubt.map((x) => h("a", { class: "einst-nav-eintrag" + (standNeu && x.id === "aktualisierung" ? " stand-neu" : ""), href: `#einstellungen/${x.id}`,
    "aria-current": x.id === b.id ? "page" : null, dataset: { bereich: x.id } }, icon(x.symbol), h("span", {}, x.name))));
  const seite = $("#einst-seite");
  fuelle(seite, h("p", { class: "leise" }, "…"));
  try {
    if (b.id === "ueber") fuelle(seite, ...ueberSeite());
    else if (b.id === "rechtschreibung") await rechtschreibungSeite(seite, nr);
    else { const p = await api("/api/programm"); if (nr === NAV.nr) einstellungenZeichnen(b, p); }
  } catch (fehler) {
    if (nr === NAV.nr) fuelle(seite, meldezeile(fehler.message));
  }
}

function einstellungenVerlassen() {
  location.hash = (Z.zurueck || "#werke").slice(1);
}

function einstellungenNavVorbereiten() {
  $("#einst-nav").addEventListener("keydown", (e) => {
    const alle = $$(".einst-nav-eintrag"), i = alle.indexOf(document.activeElement);
    if (i < 0 || !["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key)) return;
    e.preventDefault();
    const ziel = e.key === "Home" ? 0 : e.key === "End" ? alle.length - 1 : (i + (e.key === "ArrowDown" ? 1 : -1) + alle.length) % alle.length;
    alle[ziel].focus();
  });
}

function einstZeile(titel, text, steuerung, extra = null) {
  return h("div", { class: "einst-zeile" },
    h("div", { class: "einst-text" }, h("b", {}, titel), text ? h("p", {}, text) : null, extra),
    steuerung ? h("div", { class: "einst-steuerung" }, steuerung) : null);
}
function einstSchalter(titel, text, an, aendern) {
  const id = `feld-${++feldNummer}`;
  const kasten = h("input", { type: "checkbox", role: "switch", id, class: "schalter-kasten", checked: an, "data-fokus": `einst:${titel}`,
    onchange: (e) => {
      const k = e.target;
      Promise.resolve(aendern(k.checked)).then((ok) => { if (ok === false && k.isConnected) k.checked = !k.checked; });
    } });
  return h("div", { class: "einst-zeile" },
    h("div", { class: "einst-text" }, h("label", { for: id }, h("b", {}, titel)), h("p", {}, text)),
    h("div", { class: "einst-steuerung" }, kasten));
}
const einstGruppe = (...zeilen) => h("div", { class: "einst-gruppe" }, zeilen);
const einstKopf = (titel, text) => h("header", { class: "einst-kopf" }, h("h2", {}, titel), text ? h("p", { class: "leise" }, text) : null);
const kurzStand = (s) => String(s || "").slice(0, 7);

function einstellungenZeichnen(b, p) {
  const seite = $("#einst-seite");
  const merk = fokusMerken(seite);
  einstellungenAufbauen(b, p);
  fokusSetzen(merk, seite);
}
function einstellungenAufbauen(b, p) {
  standZeigen(p);
  const seite = $("#einst-seite");
  const neu = (x) => einstellungenZeichnen(b, x);
  const aktion = async (fn, erfolg) => {
    try { const x = await fn(); if (erfolg) melde(erfolg); neu(x && x.stand ? x : await api("/api/programm")); return true; }
    catch (fehler) { melde(fehler.message, true); return false; }
  };
  const oeffnen = (was) => aktion(() => api("/api/programm/oeffnen", { method: "POST", body: { was } }).then(() => p));
  const knopfKlein = (text, symbol, fn, extra = {}) => h("button", { type: "button", class: "klein", onclick: fn, ...extra }, icon(symbol), text);

  if (b.id === "aktualisierung") {
    const standKnopf = p.neuer_stand
      ? h("button", { type: "button", class: "primaer klein", onclick: async (e) => {
          const k = e.currentTarget;
          k.disabled = true; k.textContent = "Wird geladen und installiert …";
          try {
            await api("/api/programm/aktualisieren", { method: "POST" });
            fuelle(seite, einstKopf("Aktualisierung"), einstGruppe(einstZeile("Neuer Stand wird installiert",
              "Druckreif startet gleich von selbst neu – diese Seite lädt sich dann neu.")));
            warteAufNeustart(p.stand);
          } catch (fehler) { melde(fehler.message, true); k.disabled = false; k.textContent = "Jetzt aktualisieren"; }
        } }, "Jetzt aktualisieren")
      : knopfKlein("Nach neuem Stand sehen", "aktualisieren", () => aktion(() => api("/api/programm/pruefen", { method: "POST" })));
    // „aktuell“ nur, wenn wirklich nachgesehen wurde.
    const geprueft = p.nachgesehen && !p.fehler;
    fuelle(seite,
      einstKopf("Aktualisierung", "Neue Stände werden auf GitHub gebaut und geprüft, bevor Druckreif sie von dort holt. Es schickt dabei nichts mit, keine Werke und keine Kennung."),
      einstGruppe(
        einstZeile("Installierter Stand", p.neuer_stand ? `Ein neuer Stand ist bereit: ${kurzStand(p.neuer_stand)}.` : geprueft ? "Das ist der neueste geprüfte Stand."
              : p.fehler ? "Ob es einen neueren Stand gibt, ließ sich gerade nicht feststellen."
              : "Druckreif hat noch nicht nachgesehen, ob es einen neueren Stand gibt.",
          standKnopf, h("p", { class: "einst-wert" }, h("code", {}, kurzStand(p.stand)), p.neuer_stand ? h("span", { class: "chip gut" }, "neu verfügbar") : geprueft ? h("span", { class: "chip" }, "aktuell") : null)),
        p.fehler ? h("div", { class: "einst-zeile" }, meldezeile(p.fehler)) : null,
        einstSchalter("Automatisch aktualisieren", "An: Druckreif sieht beim Start und alle sechs Stunden nach und installiert neue Stände beim nächsten Öffnen. Aus: Es sieht nur nach, wenn du oben auf den Knopf klickst.", p.automatisch,
          (an) => aktion(() => api("/api/programm/einstellung", { method: "POST", body: { schluessel: "automatisch_aktualisieren", wert: an } })))));
  } else if (b.id === "ordner") {
    fuelle(seite,
      einstKopf("Ordner und Daten", "Alles bleibt auf diesem Rechner. Druckreif speichert jede Änderung sofort und hebt frühere Stände auf: alle der letzten Stunde, danach stündliche, tägliche und wöchentliche."),
      einstGruppe(
        einstZeile("Werke", "Deine Werke mit ihren Bildern, früheren Ständen und dem Papierkorb.",
          knopfKlein("Öffnen", "ordner", () => oeffnen("daten")), h("p", { class: "pfad" }, p.daten)),
        einstZeile("Bilder-Eingang", "Bilder, die du hier ablegst – etwa vom Laptop –, stehen in jedem Werk zur Auswahl.",
          knopfKlein("Öffnen", "bild", () => oeffnen("eingang")), p.eingang ? h("p", { class: "pfad" }, p.eingang) : null),
        einstZeile("Protokoll", "Was Druckreif beim Start, Setzen und Aktualisieren meldet – hilfreich bei der Fehlersuche.",
          knopfKlein("Öffnen", "datei", () => oeffnen("protokoll")))));
  } else if (b.id === "heimnetz") {
    fuelle(seite,
      einstKopf("Heimnetz", "Druckreif auch von Laptop oder Tablet im selben Netz öffnen. Wer es dort öffnet, braucht den Zugangscode."),
      einstGruppe(
        einstSchalter("Im Heimnetz erreichbar", "Aus: nur auf diesem Rechner. An: auch von anderen Geräten im Heimnetz.", p.heimnetz,
          (an) => aktion(() => api("/api/programm/einstellung", { method: "POST", body: { schluessel: "heimnetz", wert: an } }), an ? "Im Heimnetz erreichbar." : "Nur noch auf diesem Rechner.")),
        p.heimnetz ? einstZeile("Adresse", "Im Browser des anderen Geräts eingeben.", null, h("p", { class: "einst-wert" }, h("code", {}, p.heimnetz_adresse))) : null,
        p.heimnetz ? einstZeile("Zugangscode", "Wird beim ersten Öffnen auf dem anderen Gerät abgefragt.", null, h("p", { class: "einst-wert" }, h("code", {}, p.zugangscode))) : null,
        p.heimnetz && LINUX() ? einstZeile("Adresse öffnet sich nicht?", "Dann hält vermutlich die Firewall dieses Rechners sie zurück. Unter Ubuntu und Linux Mint gibt dieser Befehl im Terminal sie frei:", null,
          h("p", { class: "einst-wert" }, h("code", {}, `sudo ufw allow ${location.port || 8091}/tcp`))) : null));
  }
}

function ueberSeite() {
  const programm = Z.vorgaben.programm;
  return [
    einstKopf("Über Druckreif", "Der letzte Schritt vom Entwurf zum Buch: Satz für Druck, E-Book und Web."),
    einstGruppe(
      einstZeile("Stand", programm ? "Aktualisieren kannst du unter „Aktualisierung“."
        : Z.vorgaben.art === "windows" || LINUX() ? "Aktualisierung, Ordner und Heimnetz stellst du an dem Rechner ein, auf dem Druckreif läuft."
        : "Diese Fassung läuft als Server und aktualisiert sich nicht selbst.",
        null, h("p", { class: "einst-wert" }, h("code", {}, Z.vorgaben.stand && Z.vorgaben.stand !== "lokal" ? kurzStand(Z.vorgaben.stand) : "Entwicklung"))),
      einstZeile("Ohne KI, ohne Cloud", "Druckreif enthält keine KI und schickt deine Werke nirgendwohin."
        + (programm ? " Ins Netz geht es nur, um von GitHub neue Stände und auf Wunsch das Sprachpaket zu holen." : "")),
      einstZeile("Lizenz", "Frei für private und andere nicht kommerzielle Nutzung, für gemeinnützige Organisationen, Bildung und Behörden. Für kommerzielle Nutzung – auch für Bücher, die du verkaufen willst – brauchst du vorher eine Erlaubnis. Anfragen an mail@bottermann-noga.com. Es gilt die PolyForm Noncommercial License 1.0.0.",
        h("a", { class: "knopf klein", href: `${Z.vorgaben.seite}#lizenz`, target: "_blank", rel: "noopener" }, "Mehr dazu auf GitHub")),
      einstZeile("Haftungsausschluss", "Druckreif ist nach bestem Wissen und Gewissen entwickelt, getestet und optimiert, auch mit Hilfe von künstlicher Intelligenz. Trotzdem kann der Code Fehler enthalten. Du nutzt Druckreif auf eigenes Risiko. Prüfe Druckdatei und Probedruck, bevor du eine Auflage bestellst. Die Haftung ist ausgeschlossen, soweit das Gesetz das zulässt, nicht aber bei Vorsatz, grober Fahrlässigkeit, Verletzung von Leben, Körper oder Gesundheit, arglistig verschwiegenen Mängeln und nach dem Produkthaftungsgesetz.",
        h("a", { class: "knopf klein", href: `${Z.vorgaben.seite}#haftungsausschluss`, target: "_blank", rel: "noopener" }, "Mehr dazu auf GitHub")),
      einstZeile("Satz und Schriften", "Gesetzt mit WeasyPrint, Pango und HarfBuzz, getrennt mit den Trennmustern der Deutschsprachigen Trennmustermannschaft. Die Buchschriften stehen unter der SIL Open Font License."
        + (programm ? " Alle Lizenztexte liegen dem Programm bei." : ""),
        programm ? h("button", { type: "button", class: "klein", onclick: () => api("/api/programm/oeffnen", { method: "POST", body: { was: "lizenzen" } }).catch((f) => melde(f.message, true)) }, icon("ordner"), "Lizenztexte") : null),
      // Unter Windows beendet das Symbol im Infobereich; so einen Bereich hat nicht jeder Linux-Desktop.
      programm && LINUX() ? einstZeile("Druckreif beenden", "Druckreif läuft im Hintergrund weiter, wenn du nur diesen Reiter schließt. Beenden gibt den Arbeitsspeicher frei; alles ist gespeichert.",
        h("button", { type: "button", class: "klein", onclick: beenden }, icon("x"), "Beenden")) : null),
  ];
}

async function beenden() {
  await speichernJetzt();
  if (ungesichert()) { melde("Es gibt noch Änderungen, die sich nicht speichern ließen. Druckreif läuft weiter.", true); return; }
  try {
    await api("/api/programm/beenden", { method: "POST" });
    fuelle($("#einst-seite"), einstKopf("Druckreif ist beendet", "Du kannst diesen Reiter schließen. Zum Weiterarbeiten öffnest du Druckreif wieder über das Symbol auf dem Desktop oder in der Programmübersicht."));
  } catch (fehler) { melde(fehler.message, true); }
}

/** Punkt am Zahnrad und an „Aktualisierung“, wenn ein neuer Stand bereitliegt. */
function standZeigen(p) {
  const neu = Boolean(p?.neuer_stand);
  $("#knopf-einstellungen").classList.toggle("stand-neu", neu);
  $('.einst-nav-eintrag[data-bereich="aktualisierung"]')?.classList.toggle("stand-neu", neu);
  $("#knopf-einstellungen").dataset.name = neu ? "Einstellungen – neuer Stand verfügbar" : "Einstellungen";
}

/* ================================================================ Start */

async function start() {
  Z.vorgaben = await api("/api/vorgaben");
  $$("[data-symbol]").forEach((el) => el.prepend(icon(el.dataset.symbol)));
  rahmenVorbereiten();
  einstellungenNavVorbereiten();
  erklaerungenVorbereiten();
  if (Z.vorgaben.programm) programmNachsehen();
  const typwahl = $("#einlese-typ");
  for (const [k, v] of Object.entries(Z.vorgaben.typen)) typwahl.append(h("option", { value: k }, v));
  for (const [k, v] of Object.entries(Z.vorgaben.typen)) {
    const info = typInfo(k);
    $("#neu-knoepfe").append(h("button", { type: "button", class: "typkarte", onclick: () => neuesWerk(k) },
      icon(info.symbol), h("b", {}, v), h("small", {}, info.text)));
  }
  einlesenVorbereiten();
  leisteVorbereiten();
  await leisteLaden();
  window.addEventListener("hashchange", route);
  route();
}

/* Wege: #werke, #projekt/<id>, #werk/<id>, #einstellungen/<bereich>.
   Jeder Seitenwechsel zählt hoch; wer auf den Server wartet, gibt auf,
   sobald inzwischen ein neuerer Wechsel begonnen hat. */
const NAV = { nr: 0 };
function route() {
  const hash = location.hash;
  let m;
  if ((m = hash.match(/^#werk\/([a-z0-9]+)/))) oeffneWerk(m[1]);
  else if ((m = hash.match(/^#projekt\/([a-z0-9]+)/))) zeigeBibliothek(m[1]);
  else if ((m = hash.match(/^#einstellungen(?:\/([a-z]+))?/))) zeigeEinstellungen(m[1]);
  else zeigeBibliothek(null);
}

/** Welche Seite der Hauptbereich zeigt; Kopfleiste und Seitenleiste folgen. */
function seiteZeigen(art) {
  Z.seite = art;
  const regal = art === "werke" || art === "projekt", werk = art === "werk";
  $("#bibliothek").hidden = !regal;
  $("#arbeitsplatz").hidden = !werk;
  $("#einstellungen").hidden = art !== "einstellungen";
  $("#bib-aktionen").hidden = !regal;
  $("#projekt-mehr").hidden = art !== "projekt";
  $("#werkaktionen").hidden = !werk; $("#modi").hidden = !werk;
  $("#kopf-zurueck").hidden = art !== "einstellungen";
  $("#speicherstand").hidden = !werk; $("#kopf-info").hidden = werk;
  if (!werk) { $("#werkprojekt").hidden = true; schliesseSeitenfenster(); }
  leisteZeichnen();
  leisteSchliessen();
}

/** Kopfleiste ausserhalb eines Werks: Kennzeile (z. B. „Projekt · 3 Werke“) und Titel. */
function kopfSetzen(kennung, info, titel) {
  $("#werktyp").textContent = kennung;
  $("#kopf-info").textContent = info;
  $("#werktitel").textContent = titel;
  $("#werktitel").title = titel;
}

/** Vor dem Verlassen eines offenen Werks: speichern, bei Fehlschlag nachfragen. */
async function werkVerlassen() {
  if (!Z.werk) return true;
  await speichernJetzt();
  if (ungesichert() && !confirm("Die letzten Änderungen sind noch nicht gespeichert. Trotzdem wechseln?")) {
    location.hash = `werk/${Z.werk.id}`;
    return false;
  }
  Z.werk = null;
  speicherZuruecksetzen();
  return true;
}

/* ============================================================ Bibliothek */

function wann(sekunden) {
  if (!sekunden) return "";
  const d = new Date(sekunden * 1000), jetzt = new Date();
  const uhr = d.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" });
  const tage = Math.round((new Date(jetzt.toDateString()) - new Date(d.toDateString())) / 864e5);
  if (tage === 0) return `heute, ${uhr}`;
  if (tage === 1) return `gestern, ${uhr}`;
  return d.toLocaleDateString("de-DE", { day: "numeric", month: "short", year: "numeric" });
}

/** Umschlag: Titelbild oder typografischer Umschlag in Format und Akzentfarbe des Werks. */
function umschlag(w, gross = false) {
  const masse = Z.vorgaben.formatmasse?.[w.format] || [120, 190];
  const akzent = FARBE.test(w.akzent || "") ? w.akzent : "#b4623a";
  const el = h("div", { class: "umschlag" + (gross ? " gross" : ""), "aria-hidden": "true",
    style: `--seitenformat: ${masse[0]} / ${masse[1]}; --u-akzent: ${akzent}` });
  if (w.titelbild) {
    el.append(h("img", { src: `/api/werke/${w.id}/bilder/${encodeURIComponent(w.titelbild)}?klein=1`, alt: "", loading: "lazy" }));
  } else {
    el.append(
      h("div", {}, h("div", { class: "u-gattung" }, w.gattung || werkart(w)), h("div", { class: "u-linie" }),
        h("div", { class: "u-titel", lang: "de" }, w.titel || "Ohne Titel"), w.untertitel ? h("div", { class: "u-unter" }, w.untertitel) : null),
      h("div", { class: "u-autor" }, w.autor || ""));
  }
  return el;
}

/** Alle Werke (projekt = null) oder die Werke eines Projekts als Regal. */
async function zeigeBibliothek(projekt = null) {
  const nr = ++NAV.nr;
  if (!(await werkVerlassen()) || nr !== NAV.nr) return;
  await leisteLaden();
  if (nr !== NAV.nr) return;
  if (projekt && !L.projekte.some((p) => p.id === projekt)) { location.hash = "werke"; return; }
  Z.projekt = projekt;
  seiteZeigen(projekt ? "projekt" : "werke");
  bibliothekZeichnen();
}

function bibliothekZeichnen() {
  const p = L.projekte.find((x) => x.id === Z.projekt) || null;
  const werke = p ? L.werke.filter((w) => w.projekt === p.id) : L.werke;
  const willkommen = !p && !L.werke.length;
  kopfSetzen(p ? "Projekt" : "Bibliothek", willkommen ? "" : zahlWerke(werke.length), p ? p.name : "Alle Werke");
  document.title = p ? `${p.name} – Druckreif` : "Druckreif";
  $("#werkliste").hidden = !werke.length;
  $("#willkommen").hidden = !willkommen;
  $("#projekt-leer").hidden = !(p && !werke.length);
  $("#knopf-neu").hidden = willkommen;
  if (willkommen && $("#neu-dialog").open) $("#neu-dialog").close();
  (willkommen ? $("#leer-platz") : $("#neu-ort")).append($("#neu-inhalt"));
  if (willkommen) neuProjektwahl("");
  fuelle($("#werkliste"), werke.map(buchkarte));
}

function buchkarte(w) {
  const titel = w.titel || "Ohne Titel";
  const name = h("div", { class: "titel" }, titel);
  const mehr = h("button", { type: "button", class: "symbol mehr", "aria-haspopup": "menu", "aria-expanded": "false",
    "aria-label": `Weitere Aktionen für „${titel}“`, title: "Umbenennen, Kopie, Projekt, Papierkorb" }, icon("mehr"));
  mehr.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); menueOeffnen(werkMenue(w, name), mehr); });
  const p = !Z.projekt && L.projekte.find((x) => x.id === w.projekt);
  const daten = [werkart(w), w.woerter ? `${w.woerter.toLocaleString("de-DE")}\u00a0Wörter` : null].filter(Boolean).join(" · ");
  const link = h("a", { href: `#werk/${w.id}`, draggable: "true" }, umschlag(w),
    h("div", {}, name, h("div", { class: "daten" }, daten),
      h("div", { class: "daten" }, p ? h("span", { class: "buch-projekt" }, icon("ordner"), p.name) : `geändert ${wann(w.geaendert)}`)));
  link.addEventListener("dragstart", (e) => werkZiehen(e, w));
  const karte = h("li", { class: "buchkarte" }, link, mehr);
  karte.addEventListener("contextmenu", (e) => { e.preventDefault(); menueOeffnen(werkMenue(w, name), { x: e.clientX, y: e.clientY }); });
  link.addEventListener("keydown", (e) => {
    if (e.key === "F2") { e.preventDefault(); werkUmbenennen(w, name); }
    else if (e.key === "Delete") { e.preventDefault(); werkLoeschen(w); }
    else if (e.key === "ContextMenu" || (e.shiftKey && e.key === "F10")) { e.preventDefault(); menueOeffnen(werkMenue(w, name), mehr); }
  });
  return karte;
}

/** Projektwahl im Dialog „Neues Werk“ – nur, wenn es Projekte gibt. */
function neuProjektwahl(vorgabe) {
  const wahl = $("#neu-projekt");
  fuelle(wahl, h("option", { value: "" }, "Ohne Projekt"), L.projekte.map((p) => h("option", { value: p.id }, p.name)));
  wahl.value = L.projekte.some((p) => p.id === vorgabe) ? vorgabe : "";
  $("#neu-projekt-zeile").hidden = !L.projekte.length;
}

function neuDialogOeffnen(projekt = Z.seite === "projekt" ? Z.projekt : "") {
  leisteSchliessen();
  neuProjektwahl(projekt);
  if (!L.werke.length && Z.seite === "werke") {
    // Ohne Werke steht "Neues Werk" offen auf der Startseite.
    requestAnimationFrame(() => $("#einlese-datei").focus());
    return;
  }
  $("#neu-ort").append($("#neu-inhalt"));      // kann noch auf der Startseite stehen
  $("#neu-dialog").showModal();
  $("#einlese-datei").focus();
}

async function neuesWerk(typ) {
  const werk = await api("/api/werke", { method: "POST", body: { typ, projekt: $("#neu-projekt").value || undefined } });
  if ($("#neu-dialog").open) $("#neu-dialog").close();
  await leisteLaden();
  location.hash = `werk/${werk.id}`;
}

/** Der Texte-Editor des Zwillings bricht auf A4-Seiten um und teilt einen Absatz
 *  an der Seitengrenze: data-split am Ende der Seite, data-cont am Anfang der
 *  naechsten. Vor dem Saeubern wieder zusammenfuegen, wie der Zwilling es tut. */
function geteilteAbsaetzeFuegen(wurzel) {
  let vorher = null;
  for (const el of [...wurzel.querySelectorAll("p, blockquote")]) {
    if (el.hasAttribute("data-cont") && vorher?.hasAttribute("data-split") && vorher.tagName === el.tagName) {
      vorher.append(...el.childNodes);
      if (!el.hasAttribute("data-split")) vorher.removeAttribute("data-split");
      el.parentNode.removeChild(el);
      continue;
    }
    vorher = el;
  }
}

/** Eingefuegtes HTML, bereit fuer die Uebernahme: Bausteine des Zwillings (data-b, data-r)
 *  und Words Formatvorlagen (als data-w) bleiben, alles andere faellt weg - keine Skripte,
 *  keine Stile, keine Bilder. */
const WORT_VORLAGEN = [[/^(MsoTitle\w*|title)$/i, "titel"], [/^(MsoSubtitle\w*|subtitle)$/i, "untertitel"],
  [/^(MsoQuote|MsoIntenseQuote)\w*$/i, "zitat"], [/^MsoCaption$/i, "beschriftung"]];
function eingefuegtesSaeubern(html) {
  const doc = new DOMParser().parseFromString(html, "text/html");
  doc.querySelectorAll("script,style,link,meta,img,iframe,object,svg,p[class^=MsoToc]").forEach((n) => n.remove());
  // Word schreibt Aufzaehlungszeichen als Text in einer Symbolschrift.
  doc.querySelectorAll("[style*='mso-list']").forEach((n) => {
    if (!/mso-list:\s*ignore/i.test(n.getAttribute("style"))) return;
    const z = n.textContent.replace(/\s+/g, " ").trim();
    n.replaceWith(/^\(?[\da-z]{1,4}[.)]/i.test(z) ? `${z} ` : "• ");
  });
  geteilteAbsaetzeFuegen(doc.body);
  doc.querySelectorAll("*").forEach((n) => {
    const vorlage = n.tagName === "P" && WORT_VORLAGEN.find(([muster]) => [...n.classList].some((k) => muster.test(k)));
    for (const a of [...n.attributes]) if (!["data-b", "data-r", "data-w"].includes(a.name)) n.removeAttribute(a.name);
    if (vorlage) n.dataset.w = vorlage[1];
  });
  return doc.body;
}

/* Welche Dateien Druckreif übernimmt – und was bei den übrigen weiterhilft. */
const DATEIARTEN = { word: /\.(docx|docm|dotx|dotm)$/i, paket: /\.zip$/i, text: /\.(json|html?|txt|md|markdown)$/i };
function dateiArt(dateien) {
  const arten = dateien.map((d) => {
    const art = Object.keys(DATEIARTEN).find((a) => DATEIARTEN[a].test(d.name));
    if (art) return art;
    if (/\.doc$/i.test(d.name)) throw new Error(`„${d.name}“ hat das alte Word-Format. Öffne das Dokument in Word und speichere es mit „Speichern unter“ als Word-Dokument (.docx).`);
    if (/\.pdf$/i.test(d.name)) throw new Error("Aus einem PDF kann Druckreif keine Kapitel lesen. Nimm das Dokument, aus dem das PDF entstanden ist, und speichere es als Word-Dokument (.docx).");
    if (/\.(jpe?g|png|webp|tiff?|gif|heic)$/i.test(d.name)) throw new Error("Bilder fügst du später im Werk ein. Hier öffnest du den Text.");
    throw new Error(`„${d.name}“ kann Druckreif nicht lesen. Speichere den Text in deinem Schreibprogramm als Word-Dokument (.docx).`);
  });
  if (new Set(arten).size > 1) throw new Error("Bitte öffne Word-Dokumente und andere Dateien nacheinander.");
  return arten[0];
}
/** Word-Dokumente an den Server: ansehen (nur erkennen), anlegen oder anhaengen. */
function wordSenden(dateien, felder) {
  const form = new FormData();
  for (const d of dateien) form.append("datei", d);
  for (const [k, v] of Object.entries(felder)) if (v) form.append(k, v);
  return api("/api/einlesen/word", { method: "POST", body: form });
}
/** Ziehen und Ablegen: Dateien auf ``el`` fallen lassen; ``ziel`` leuchtet dabei auf. */
function dateienAnnehmen(el, ziel, annehmen) {
  let tiefe = 0;
  const mitDateien = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
  el.addEventListener("dragenter", (e) => { if (mitDateien(e)) { e.preventDefault(); tiefe++; ziel().classList.add("ueber"); } });
  el.addEventListener("dragover", (e) => { if (mitDateien(e)) { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; } });
  el.addEventListener("dragleave", (e) => { if (mitDateien(e) && --tiefe <= 0) { tiefe = 0; ziel().classList.remove("ueber"); } });
  el.addEventListener("drop", (e) => {
    if (!mitDateien(e)) return;
    e.preventDefault(); e.stopPropagation();
    tiefe = 0; ziel().classList.remove("ueber");
    if (e.dataTransfer.files.length) annehmen([...e.dataTransfer.files]);
  });
}

const zahlwort = (n, eins, viele) => `${n.toLocaleString("de-DE")}\u00a0${n === 1 ? eins : viele}`;
const TEILNAMEN = { kurzgeschichte: ["Kapitel", "Kapitel"], band: ["Kapitel", "Kapitel"], chronik: ["Eintrag", "Einträge"], tagebuch: ["Abschnitt", "Abschnitte"] };
/** Was Druckreif in einem Word-Dokument erkannt hat - vor dem Übernehmen zum Nachsehen. */
function erkanntesZeigen(bericht, anhaengen = false) {
  const chronik = bericht.typ === "chronik", n = bericht.aufbau.length, [eins, viele] = TEILNAMEN[bericht.typ];
  const zahlen = [anhaengen ? null : bericht.gattung || typname(bericht.typ), zahlwort(n, eins, viele), zahlwort(bericht.woerter, "Wort", "Wörter"),
    bericht.bilder ? zahlwort(bericht.bilder, "Bild", "Bilder") : null, anhaengen || !bericht.nebentexte.length ? null : `mit ${bericht.nebentexte.join(", ")}`];
  let gruppe = "";
  const zeilen = bericht.aufbau.flatMap((t, i) => {
    const kopf = t.gruppe && t.gruppe !== gruppe ? h("li", { class: "gruppe" }, t.gruppe) : null;
    gruppe = t.gruppe;
    const name = t.titel || (n === 1 && bericht.titel) || `${eins} ${i + 1} ohne Titel`;
    return [kopf, h("li", { class: t.gruppe ? "in-gruppe" : "" }, chronik ? h("span", { class: "datum" }, t.datum || "ohne Datum") : null,
      h("span", { class: "name" }, name), t.bild ? icon("bild") : null, h("small", {}, zahlwort(t.woerter, "Wort", "Wörter")))];
  }).filter(Boolean);
  return [
    anhaengen ? null : h("div", { class: "erkannt-titel" }, h("b", {}, bericht.titel || "Ohne Titel"),
      h("span", {}, [bericht.untertitel, bericht.autor && `von ${bericht.autor}`].filter(Boolean).join(" · "))),
    h("p", { class: "erkannt-zahlen" }, zahlen.filter(Boolean).join(" · ")),
    h("ol", { class: "erkannt-aufbau" + (chronik ? " mit-datum" : ""), tabindex: zeilen.length > 7 ? "0" : null, "aria-label": "Erkannter Aufbau" }, zeilen),
    bericht.hinweise.length ? h("ul", { class: "erkannt-hinweise" }, bericht.hinweise.map((t) => h("li", {}, icon("info"), h("span", {}, t)))) : null,
  ].filter(Boolean);
}
const MUSTERNAMEN = { kurzgeschichte: "Kurzgeschichte", band: "Kurzgeschichtenband / Roman", chronik: "Chronik", tagebuch: "Tagebuch" };

function einlesenVorbereiten() {
  const feld = $("#einfuegefeld"), knopf = $("#knopf-einlesen"), platz = $("#erkannt");
  const typ = $("#einlese-typ"), ebene = $("#einlese-ebene");
  let datei = null;                   // { name, alle, art, bereit }
  let nr = 0;                         // nur die Antwort auf die letzte Frage zählt
  $("#neu-erklaerung").replaceWith(erklaerKnopf("word"));
  $("#muster-zeile").append("Zum Überschreiben gibt es Muster für Word: ", ...Object.entries(MUSTERNAMEN).flatMap(([k, name], i) =>
    [i ? " · " : "", h("a", { href: `/api/muster/${k}.docx`, download: "" }, name)]), ".");

  const fehlerZeigen = (text = "") => { $("#einlese-fehler").textContent = text; $("#einlese-fehler").hidden = !text; };
  const aktualisieren = () => {
    const text = Boolean(feld.textContent.trim());
    $("#datei-ablage").hidden = $("#muster-zeile").hidden = $("#einfuegen").hidden = $("#neu-leer-teil").hidden = Boolean(datei);
    platz.hidden = !datei;
    $("#einlesen-fuss").hidden = !datei && !text;
    knopf.disabled = datei ? !datei.bereit : !text;
    // Werkpakete und Sicherungen tragen ihre Werkart schon in sich.
    typ.parentElement.hidden = Boolean(datei) && (datei.art === "paket" || datei.art === "word" && datei.alle.length > 1 || /\.json$/i.test(datei.name));
    if (datei?.art !== "word") { typ.options[0].textContent = "automatisch erkennen"; $("#einlese-ebene-zeile").hidden = true; }
    $("#einlese-info").textContent = !datei && feld.querySelector("[data-b]") ? "Buch aus dem Zwilling erkannt" : "";
  };
  const leeren = () => { nr++; datei = null; fehlerZeigen(); typ.value = ""; fuelle(ebene); $("#einlese-datei").value = ""; fuelle(platz); aktualisieren(); };
  const dateizeile = (stand) => h("div", { class: "erkannt-datei" }, icon("datei"), h("span", { class: "name" }, datei.name), stand ? h("small", {}, stand) : null,
    h("button", { type: "button", class: "symbol klein", "aria-label": "Datei entfernen", title: "Datei entfernen",
      onclick: () => { leeren(); $("#einlese-datei").focus(); } }, icon("x")));

  /* Word: erst zeigen, was erkannt ist. Werkart und Kapitelebene lassen sich ändern, das Ergebnis erscheint sofort. */
  const ansehen = async () => {
    const frage = ++nr, gefragt = datei;
    gefragt.bereit = false; aktualisieren();
    platz.setAttribute("aria-busy", "true");
    if (!platz.childElementCount) fuelle(platz, dateizeile("wird gelesen …"));
    try {
      const { berichte } = await wordSenden(gefragt.alle, { ansehen: "1", typ: typ.value, ebene: ebene.value });
      if (frage !== nr) return;
      gefragt.bereit = berichte.every((b) => b.aufbau.length);
      if (berichte.length > 1) {
        fuelle(platz, dateizeile(), h("ol", { class: "erkannt-aufbau" }, berichte.map((b) => h("li", {}, h("span", { class: "name" }, b.titel || b.datei),
          h("small", {}, [b.gattung || typname(b.typ), zahlwort(b.aufbau.length, ...TEILNAMEN[b.typ]), zahlwort(b.woerter, "Wort", "Wörter")].join(" · "))))));
        return;
      }
      const [b] = berichte;
      if (!typ.value) typ.options[0].textContent = `${typname(b.typ)} (erkannt)`;
      const gewaehlt = ebene.value;
      fuelle(ebene, h("option", { value: "" }, b.ebene && !gewaehlt ? `Überschrift ${b.ebene} (erkannt)` : "automatisch erkennen"),
        b.ebenen.map((e) => h("option", { value: e.stufe, title: `zum Beispiel „${e.beispiel}“` }, `Überschrift ${e.stufe} (${e.anzahl} im Text)`)));
      ebene.value = b.ebenen.some((e) => String(e.stufe) === gewaehlt) ? gewaehlt : "";
      $("#einlese-ebene-name").textContent = b.typ === "chronik" ? "Ein Eintrag beginnt bei" : "Ein Kapitel beginnt bei";
      $("#einlese-ebene-zeile").hidden = b.ebenen.length < 2;
      fuelle(platz, dateizeile(), erkanntesZeigen(b));
    } catch (fehler) {
      if (frage !== nr) return;
      fuelle(platz, dateizeile(), h("p", { class: "hinweis fehler", role: "alert" }, fehler.message));
    } finally {
      if (frage === nr) { platz.removeAttribute("aria-busy"); aktualisieren(); weiter(); }
    }
  };
  // Die Ablage verschwindet, sobald eine Datei da ist: Der Fokus springt zum nächsten Schritt.
  const weiter = () => { if (datei?.neu) { datei.neu = false; (knopf.disabled ? $("button", platz) : knopf)?.focus({ preventScroll: true }); } };
  const dateienNehmen = (alle) => {
    let art;
    try { art = dateiArt(alle); } catch (fehler) { leeren(); fehlerZeigen(fehler.message); return; }
    leeren();
    feld.replaceChildren();
    datei = { name: alle.length > 1 ? `${alle.length} Dateien` : alle[0].name, alle, art, bereit: art !== "word", neu: true };
    if (art === "word") ansehen(); else { fuelle(platz, dateizeile()); aktualisieren(); weiter(); }
  };
  einlesenVorbereiten.dateien = dateienNehmen;

  feld.addEventListener("paste", (e) => {
    const dateien = [...e.clipboardData.files];
    const html = e.clipboardData.getData("text/html");
    const text = e.clipboardData.getData("text/plain");
    e.preventDefault();
    if (dateien.length && !html && !text) { dateienNehmen(dateien); return; }     // eine kopierte Datei
    feld.replaceChildren();
    if (html) feld.append(...eingefuegtesSaeubern(html).childNodes); else feld.textContent = text;
    aktualisieren();
  });
  feld.addEventListener("input", aktualisieren);
  $("#einlese-datei").addEventListener("change", (e) => { if (e.target.files.length) dateienNehmen([...e.target.files]); });
  dateienAnnehmen($("#neu-inhalt"), () => $("#datei-ablage"), dateienNehmen);
  typ.addEventListener("change", () => { if (datei?.art === "word") ansehen(); });
  ebene.addEventListener("change", () => { if (datei?.art === "word") ansehen(); });
  $("#neu-dialog").addEventListener("close", () => { if (datei) leeren(); else fehlerZeigen(); });

  knopf.addEventListener("click", async () => {
    knopf.disabled = true;
    fehlerZeigen();
    const projekt = $("#neu-projekt").value;
    try {
      let ergebnis;
      if (datei?.art === "word") {
        ergebnis = await wordSenden(datei.alle, { typ: typ.value, ebene: ebene.value, projekt });
      } else if (datei?.art === "paket") {
        // Werkpakete aus „Werk sichern“: Werk und Bilder, als Dateien hochgeladen.
        const form = new FormData();
        for (const d of datei.alle) form.append("paket", d);
        if (projekt) form.append("projekt", projekt);
        ergebnis = await api("/api/einlesen/paket", { method: "POST", body: form });
      } else {
        let koerper;
        if (datei && datei.alle.length > 1) {
          // Die Sicherung in Google Drive liegt ab einer gewissen Größe in Teilen vor.
          koerper = { dateien: await Promise.all(datei.alle.map((d) => d.text())) };
        } else if (datei) {
          const inhalt = await datei.alle[0].text();
          koerper = /\.html?$/i.test(datei.name) ? { html: inhalt } : { text: inhalt };
        } else if (feld.querySelector("p,h1,h2,h3,section,div,blockquote")) {
          koerper = { html: feld.innerHTML, text: feld.innerText };
        } else {
          koerper = { text: feld.innerText };
        }
        ergebnis = await api("/api/einlesen", { method: "POST", body: { ...koerper, typ: typ.parentElement.hidden ? "" : typ.value, projekt: projekt || undefined } });
      }
      await leisteLaden();
      feld.replaceChildren(); leeren();
      if ($("#neu-dialog").open) $("#neu-dialog").close();
      melde(ergebnis.werke.length > 1 ? `${ergebnis.werke.length} Werke übernommen.` : "Werk übernommen.");
      location.hash = `werk/${ergebnis.werke[0]}`;
    } catch (fehler) {
      fehlerZeigen(fehler.message);
    } finally {
      aktualisieren();
    }
  });
  aktualisieren();

  /* Eine Datei neben das Feld gezogen: Der Browser soll nicht die Seite verlassen.
     In der Bibliothek öffnet sie gleich den Dialog. */
  window.addEventListener("dragover", (e) => { if ([...(e.dataTransfer?.types || [])].includes("Files")) e.preventDefault(); });
  window.addEventListener("drop", (e) => {
    if (!e.dataTransfer?.files.length || e.defaultPrevented) return;
    e.preventDefault();
    if (!["werke", "projekt"].includes(Z.seite) || $("dialog[open]:not(#neu-dialog)")) return;
    if (!$("#neu-dialog").open) neuDialogOeffnen();
    dateienNehmen([...e.dataTransfer.files]);
  });
}

/* =========================================================== Arbeitsplatz */

/** Öffnet ein Werk; `stelle` (Ansicht, Auswahl) setzt an derselben Stelle fort. */
async function oeffneWerk(kennung, stelle = null) {
  const nr = ++NAV.nr;
  if (Z.werk?.id === kennung) {
    // Zurück aus den Einstellungen: das Werk ist noch geladen, an derselben Stelle weiter.
    if (Z.seite !== "werk") { seiteZeigen("werk"); kopfZeichnen(); vorschauPlanen(50); }
    return;
  }
  if (!(await werkVerlassen()) || nr !== NAV.nr) return;
  await UMBENENNUNG.get(kennung)?.catch(() => {});      // eine laufende Umbenennung erst abwarten
  let werk, bilder;
  try {
    [werk, bilder] = await Promise.all([api(`/api/werke/${kennung}`), api(`/api/werke/${kennung}/bilder`)]);
    if (nr === NAV.nr && !L.werke.some((w) => w.id === kennung)) await leisteLaden();
  } catch (fehler) {
    if (nr !== NAV.nr) return;
    melde(fehler.message, true); location.hash = "werke"; return;
  }
  if (nr !== NAV.nr) return;
  schliesseSeitenfenster();
  vorschauLeeren();
  Z.werk = werk;
  Z.bilder = bilder;
  speicherZuruecksetzen();
  Z.befunde = null;
  if ($("#neu-dialog").open) $("#neu-dialog").close();
  seiteZeigen("werk");
  $("#pruefzahl").hidden = true;
  const behalten = stelle && (stelle.ansicht !== "teil" || liste().some((x) => x.id === stelle.auswahl));
  Z.ansicht = behalten ? stelle.ansicht : liste().length ? "teil" : "angaben";
  Z.auswahl = behalten && stelle.auswahl ? stelle.auswahl : liste()[0]?.id || null;
  Z.inhaltZuletzt = behalten ? stelle.inhaltZuletzt || "angaben" : Z.ansicht;
  kopfZeichnen();
  navigatorZeichnen();
  editorZeichnen();
  zeitleisteOrdnen();
  vorschauPlanen(50);
}

/** Das offene Werk neu vom Server holen – an derselben Stelle weiter. */
async function werkNeuLaden() {
  if (!Z.werk) return;
  const kennung = Z.werk.id, stelle = { ansicht: Z.ansicht, auswahl: Z.auswahl, inhaltZuletzt: Z.inhaltZuletzt };
  Z.werk = null;
  speicherZuruecksetzen();
  await oeffneWerk(kennung, stelle);
}

/** Der Titel eines Werks in Seitenleiste und Werkliste. */
function werkNameZeigen(werk) {
  const zeile = $(`.leiste-zeile[data-werk="${werk.id}"] .leiste-name`);
  if (zeile) zeile.textContent = werk.titel || "Ohne Titel";
  const eintrag = L.werke.find((w) => w.id === werk.id);
  if (eintrag) eintrag.titel = werk.titel;
}

function kopfZeichnen() {
  const p = projektVon(Z.werk.id), link = $("#werkprojekt");
  link.hidden = !p;
  if (p) { link.textContent = p.name; link.href = `#projekt/${p.id}`; link.title = `Projekt „${p.name}“`; }
  $("#werktyp").textContent = werkart(Z.werk);
  $("#werktitel").textContent = Z.werk.titel || "Ohne Titel";
  $("#werktitel").title = Z.werk.titel || "";
  werkNameZeigen(Z.werk);
  document.title = `${Z.werk.titel || "Ohne Titel"} – Druckreif`;
  const modus = MODUS[Z.ansicht];
  $$("#modi button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.modus === modus)));
}

/* ---------------------------------------------------------- Speichern */

/* Jede Aenderung zaehlt hoch; gesichert ist, was der Server bestaetigt hat.
   Speichervorgaenge laufen nacheinander (nie zwei zugleich), ein Fehlschlag
   wird von selbst wiederholt. */
/* Jedes Werk traegt seine Fassung: Hat jemand es inzwischen an anderer Stelle
   gespeichert (zweites Fenster, Laptop im Heimnetz) oder geloescht, haelt das
   Speichern an (S.halt) und fragt, statt still zu ueberschreiben. */
const S = { timer: null, kette: Promise.resolve(), aenderung: 0, gesichert: 0, fehlversuche: 0, halt: "", ueberschreiben: false, statusTimer: null };
const ungesichert = () => S.aenderung !== S.gesichert;
function speicherAnzeige() {
  const el = $("#speicherstand");
  const text = !ungesichert() ? "gespeichert" : S.halt ? "nicht gespeichert" : S.fehlversuche ? "nicht gespeichert – neuer Versuch …" : "speichert …";
  if (el.textContent !== text) el.textContent = text;
  el.classList.toggle("arbeitet", ungesichert() && !S.fehlversuche && !S.halt);
  el.classList.toggle("fehler", ungesichert() && (S.fehlversuche > 0 || !!S.halt));
}
function geaendert(vorschau = true) {
  S.aenderung++;
  speicherAnzeige();
  clearTimeout(S.timer);
  S.timer = setTimeout(speichernJetzt, 700);
  if (vorschau) vorschauPlanen(1800);
  const zahl = $("#pruefzahl");
  if (!zahl.hidden) { zahl.classList.add("veraltet"); zahl.title = "Stand der letzten Prüfung – seitdem geändert"; }
  if (MODUS[Z.ansicht] === "veroeffentlichung") { clearTimeout(S.statusTimer); S.statusTimer = setTimeout(abschnittStatus, 250); }
  if (S.halt) werkKonflikt();
}
function speichernJetzt() {
  clearTimeout(S.timer);
  if (!Z.werk || !ungesichert() || S.halt) return S.kette;
  const werk = Z.werk;
  S.kette = S.kette.then(async () => {
    if (!ungesichert() || Z.werk !== werk || S.halt) return;
    const stand = S.aenderung;   // der Koerper wird jetzt, mit genau diesem Stand, verschickt
    const ueberschreiben = S.ueberschreiben;
    try {
      const gespeichert = await api(`/api/werke/${werk.id}`, { method: "PUT", body: ueberschreiben ? { ...werk, ueberschreiben: true } : werk });
      werk.geaendert = gespeichert.geaendert;
      werk.fassung = gespeichert.fassung;
      if (ueberschreiben) { S.ueberschreiben = false; melde("Deine Fassung ist gespeichert. Die andere liegt im Werkordner unter „staende“."); }
      S.gesichert = Math.max(S.gesichert, stand);
      S.fehlversuche = 0;
    } catch (fehler) {
      if (Z.werk === werk && (fehler.status === 409 || fehler.status === 404)) {
        S.halt = fehler.status === 409 ? "konflikt" : "geloescht";
        speicherAnzeige();
        werkKonflikt();
        return;
      }
      S.fehlversuche++;
      if (S.fehlversuche === 1 || S.fehlversuche % 5 === 0) melde(`Nicht gespeichert: ${fehler.message}`, true);
      clearTimeout(S.timer);
      S.timer = setTimeout(speichernJetzt, Math.min(30000, 1500 * 2 ** S.fehlversuche));
    }
    speicherAnzeige();
  });
  return S.kette;
}
function speicherZuruecksetzen() {
  clearTimeout(S.timer);
  S.aenderung = S.gesichert = S.fehlversuche = 0;
  S.halt = ""; S.ueberschreiben = false;
  $("#konflikt-dialog")?.close();
  speicherAnzeige();
}
window.addEventListener("beforeunload", (e) => { if (ungesichert()) { speichernJetzt(); e.preventDefault(); e.returnValue = ""; } });
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") speichernJetzt(); });

/* Wurde Druckreif inzwischen auf einen neuen Stand gebracht (Doppelklick auf
   dem Desktop, Symbol im Infobereich), lädt sich ein noch offener Reiter neu –
   erst nach dem Speichern, und nur wenn dabei nichts offen bleibt. */
async function standAbgleichen() {
  const geladen = Z.vorgaben?.stand;
  if (!geladen || geladen === "lokal") return;
  try {
    const g = await (await fetch("/gesund", { cache: "no-store" })).json();
    if (!g.stand || g.stand === geladen) return;
    await speichernJetzt();
    if (!ungesichert()) location.reload();
  } catch { /* Druckreif startet gerade neu */ }
}
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") standAbgleichen(); });
setInterval(() => { if (document.visibilityState === "visible") standAbgleichen(); }, 60000);

/** Gespeichert wurde nicht, weil das Werk an anderer Stelle geändert oder gelöscht wurde: Du entscheidest. */
function werkKonflikt() {
  if (!S.halt || !Z.werk || $("#konflikt-dialog")) return;
  const werk = Z.werk, geloescht = S.halt === "geloescht";
  const zu = () => dlg.close();
  const knopf = (text, primaer, aktion) => h("button", { type: "button", class: primaer ? "primaer" : "", onclick: aktion }, text);
  const dlg = h("dialog", { class: "dialog schmal", id: "konflikt-dialog", "aria-labelledby": "konflikt-titel", "aria-describedby": "konflikt-text" },
    h("header", { class: "dialog-kopf" },
      h("h2", { id: "konflikt-titel" }, geloescht ? "Das Werk ist nicht mehr da" : "Das Werk wurde an anderer Stelle geändert")),
    h("div", { class: "dialog-koerper stapel" },
      h("p", { id: "konflikt-text" }, geloescht
        ? "Dieses Werk liegt inzwischen im Papierkorb, vielleicht aus einem anderen Fenster. Deine letzten Änderungen sind noch nicht gespeichert."
        : "Dieses Werk wurde inzwischen an anderer Stelle gespeichert, etwa in einem zweiten Fenster oder auf einem anderen Gerät im Heimnetz. Deine letzten Änderungen sind noch nicht gespeichert."),
      h("p", { class: "hinweis" }, geloescht
        ? "„Als neues Werk sichern“ legt deine Fassung als neues Werk an. Bilder holst du bei Bedarf aus dem Papierkorb zurück."
        : "„Meine Fassung behalten“ speichert deinen Stand. Die andere Fassung bleibt im Werkordner unter „staende“ erhalten. „Andere Fassung laden“ verwirft deine letzten Änderungen."),
      h("div", { class: "knopfreihe rechts" }, geloescht
        ? [knopf("Nicht sichern", false, zu),
          knopf("Als neues Werk sichern", true, async (e) => {
            const k = e.currentTarget;
            k.disabled = true;
            try {
              const r = await api("/api/einlesen", { method: "POST", body: { text: JSON.stringify({ ...werk, id: null, fassung: 0 }),
                projekt: projektVon(werk.id)?.id || undefined } });
              zu(); Z.werk = null; speicherZuruecksetzen();
              await leisteLaden();
              location.hash = `werk/${r.werke[0]}`;
              melde("Als neues Werk gesichert.");
            } catch (fehler) { melde(fehler.message, true); k.disabled = false; }
          })]
        : [knopf("Andere Fassung laden", false, () => { zu(); werkNeuLaden(); }),
          knopf("Meine Fassung behalten", true, () => { S.halt = ""; S.ueberschreiben = true; zu(); speichernJetzt(); })])));
  dlg.addEventListener("close", () => dlg.parentNode?.removeChild(dlg));
  document.body.append(dlg);
  dlg.showModal();
}

/* ---------------------------------------------------------- Navigator */

/** Abschnitte der Ansichten Gestaltung und Veroeffentlichung - links als Sprungmarken. */
function abschnitte(modus) {
  if (modus === "gestaltung") {
    return [["stil", "Stil"], ["format", "Format"], ["schrift", "Schrift"], ["satz", "Satz"],
      istChronik() ? ["zeitleiste", "Zeitleiste"] : null, ["druck", "Druck"], ["umschlag", "Umschlag"]].filter(Boolean);
  }
  return [["ki", "KI & Urheberrecht"], ["bilder", "Bilder"], ["impressum", "Impressum"], ["handel", "Verlag & Handel"]];
}

function navigatorZeichnen() {
  const nav = $("#navigator");
  const modus = MODUS[Z.ansicht];
  if (modus !== "inhalt") {
    fuelle(nav,
      h("div", { class: "nav-gruppe" },
        h("div", { class: "nav-titel" }, modus === "gestaltung" ? "Gestaltung" : "Veröffentlichung"),
        abschnitte(modus).map(([k, titel]) => h("a", { class: "nav-eintrag", href: `#abschnitt-${k}`, dataset: { abschnitt: k },
          onclick: (e) => { e.preventDefault(); springeZu(k); } }, h("span", {}, titel),
        modus === "veroeffentlichung" ? h("span", { class: "status", "aria-hidden": "true" }) : null))),
      h("p", { class: "nav-fuss hinweis" }, modus === "gestaltung"
        ? "Jede Änderung erscheint nach einem Moment in der Vorschau."
        : "Was hier steht, setzt Druckreif in Impressum, Bildnachweis und Exposé."));
    if (modus === "veroeffentlichung") abschnittStatus();
    return;
  }

  const chronik = istChronik();
  const fest = (ansicht, symbol, titel) => h("button", { type: "button", class: "nav-eintrag" + (Z.ansicht === ansicht ? " an" : ""),
    "aria-current": Z.ansicht === ansicht ? "page" : null, onclick: () => waehle(ansicht) }, icon(symbol), h("span", {}, titel));
  const ol = h("ol", { class: "glieder", id: "glieder" });
  let gruppeVorher = null;
  liste().forEach((eintrag, index) => {
    if (Z.werk.typ === "band" && eintrag.gruppe && eintrag.gruppe !== gruppeVorher) {
      ol.append(h("li", { class: "gruppe-kopf" }, eintrag.gruppe));
    }
    gruppeVorher = eintrag.gruppe || gruppeVorher;
    const an = Z.ansicht === "teil" && Z.auswahl === eintrag.id;
    const titel = eintrag.titel || (chronik ? "Eintrag ohne Titel" : `${werkInfo().teil} ${index + 1}`);
    const li = h("li", { draggable: true, dataset: { id: eintrag.id } },
      h("span", { class: "griff", "aria-hidden": "true", title: "Ziehen zum Umordnen" }, icon("griff")),
      h("button", { type: "button", class: "nav-eintrag" + (an ? " an" : ""), "aria-current": an ? "page" : null,
        title: "Alt+↑ / Alt+↓ verschiebt",
        onclick: () => waehle("teil", eintrag.id),
        onkeydown: (e) => {
          if (e.altKey && (e.key === "ArrowUp" || e.key === "ArrowDown")) { e.preventDefault(); verschiebe(eintrag.id, e.key === "ArrowUp" ? -1 : 1); }
        } },
      chronik ? h("span", { class: "datum" }, eintrag.datum || "–") : null,
      h("span", { class: "t" + (eintrag.titel ? "" : " leer") }, titel),
      eintrag.bild && !eintrag.bild.datei ? h("span", { class: "offen", title: "Offener Bildplatz" }, h("span", { class: "unsichtbar" }, "offener Bildplatz")) : null));
    ziehbar(li);
    ol.append(li);
  });
  const info = werkInfo();
  fuelle(nav,
    h("div", { class: "nav-gruppe" },
      h("div", { class: "nav-titel" }, "Buch"),
      fest("angaben", "angaben", "Titel & Angaben"),
      fest("texte", "texte", "Widmung, Vor- & Nachwort")),
    h("div", { class: "nav-gruppe" },
      h("div", { class: "nav-titel" }, h("span", {}, info.teile),
        h("span", { class: "knopfreihe" },
          chronik ? h("button", { type: "button", class: "symbol klein", id: "knopf-datum", "aria-label": "Nach Datum ordnen",
            title: Z.werk.satz.zeitleiste_sortieren ? "Nach Datum geordnet – klicken für eigene Reihenfolge" : "Nach Datum ordnen",
            "aria-pressed": String(!!Z.werk.satz.zeitleiste_sortieren), onclick: nachDatumOrdnen }, icon("sortieren")) : null,
          h("button", { type: "button", class: "symbol klein", id: "knopf-teil-neu", "aria-label": `${info.teil} hinzufügen`,
            title: `${info.teil} hinzufügen`, onclick: neuerTeil }, icon("plus")))),
      liste().length ? ol : h("p", { class: "nav-leer" }, `Noch keine ${info.teile === "Zeitleiste" ? "Einträge" : info.teile}.`)),
    h("div", { class: "nav-fuss" },
      h("button", { type: "button", class: "nav-eintrag", id: "knopf-anhaengen", onclick: anhaengenDialog }, icon("anhaengen"), h("span", {}, "Text anhängen…"))));
}
/** Fruehere Aufrufe - die Gliederung ist jetzt Teil des Navigators. */
const gliederungZeichnen = navigatorZeichnen;

/** Der Knopf im Navigator schaltet: nach Datum ordnen – oder wieder eigene Reihenfolge. */
async function nachDatumOrdnen() {
  const an = !Z.werk.satz.zeitleiste_sortieren;
  Z.werk.satz.zeitleiste_sortieren = an;
  if (an) await zeitleisteOrdnen();
  navigatorZeichnen();
  geaendert();
  melde(an ? "Nach Datum geordnet – neue Einträge ordnen sich von selbst ein." : "Eigene Reihenfolge – du kannst die Einträge jetzt frei verschieben.");
  $("#knopf-datum")?.focus();
}

/** Wer selbst umordnet, schaltet „Nach Datum ordnen“ aus – und erfährt es. */
function sortierungAus() {
  if (!istChronik() || !Z.werk.satz.zeitleiste_sortieren) return;
  Z.werk.satz.zeitleiste_sortieren = false;
  melde("Eigene Reihenfolge – „Nach Datum ordnen“ ist jetzt aus.");
}

/** „Kapitel 3 von 7“ über dem geöffneten Teil nachführen. */
function teilkopfAuffrischen() {
  const kicker = $(".teilkopf .kicker"), teil = liste().find((x) => x.id === Z.auswahl);
  if (kicker && teil) kicker.textContent = teilPosition(teil);
}

/** Titel und Datum eines Eintrags im Navigator nachführen, ohne ihn neu aufzubauen. */
function navEintragZeigen(teil) {
  const knopf = $(`#glieder li[data-id="${teil.id}"] .nav-eintrag`);
  if (!knopf) { navigatorZeichnen(); return; }
  const t = $(".t", knopf);
  t.textContent = teil.titel || (istChronik() ? "Eintrag ohne Titel" : `${werkInfo().teil} ${liste().indexOf(teil) + 1}`);
  t.classList.toggle("leer", !teil.titel);
  const datum = $(".datum", knopf);
  if (datum) datum.textContent = teil.datum || "–";
}

/** Ziehen im Navigator: über der Mitte eines Eintrags davor einordnen, darunter danach. */
function ziehbar(li) {
  const unten = (e) => e.clientY > li.getBoundingClientRect().top + li.offsetHeight / 2;
  li.addEventListener("dragstart", (e) => { e.dataTransfer.setData("text/x-druckreif", li.dataset.id); li.classList.add("zieht"); });
  li.addEventListener("dragend", () => li.classList.remove("zieht"));
  li.addEventListener("dragover", (e) => {
    if (!e.dataTransfer.types.includes("text/x-druckreif")) return;
    e.preventDefault();
    const u = unten(e);
    li.classList.toggle("ueber", !u); li.classList.toggle("unter", u);
  });
  li.addEventListener("dragleave", () => li.classList.remove("ueber", "unter"));
  li.addEventListener("drop", (e) => {
    e.preventDefault();
    const danach = unten(e);
    li.classList.remove("ueber", "unter");
    const von = e.dataTransfer.getData("text/x-druckreif");
    const l = liste();
    const a = l.findIndex((x) => x.id === von);
    if (a < 0 || von === li.dataset.id) return;
    const [teil] = l.splice(a, 1);
    l.splice(l.findIndex((x) => x.id === li.dataset.id) + (danach ? 1 : 0), 0, teil);
    sortierungAus();
    navigatorZeichnen(); geaendert();
    teilkopfAuffrischen();
  });
}

function verschiebe(kennung, richtung) {
  const l = liste();
  const i = l.findIndex((x) => x.id === kennung);
  const j = i + richtung;
  if (i < 0 || j < 0 || j >= l.length) return;
  [l[i], l[j]] = [l[j], l[i]];
  sortierungAus();
  navigatorZeichnen(); geaendert();
  teilkopfAuffrischen();
  $(`#glieder li[data-id="${kennung}"] .nav-eintrag`)?.focus();
}

function waehle(ansicht, kennung) {
  Z.ansicht = ansicht;
  if (kennung !== undefined) Z.auswahl = kennung;
  if (MODUS[ansicht] === "inhalt") Z.inhaltZuletzt = ansicht;
  kopfZeichnen();
  navigatorZeichnen();
  editorZeichnen();
  $("#werkbereich").scrollTo({ top: 0, behavior: "instant" });
  if (Z.umfang === "teil") vorschauPlanen(100);
}

function modusWechseln(modus) {
  if (MODUS[Z.ansicht] === modus) return;
  if (modus !== "inhalt") return waehle(modus);
  const zuletzt = Z.inhaltZuletzt === "teil" && !liste().some((x) => x.id === Z.auswahl) ? null : Z.inhaltZuletzt;
  if (zuletzt) return waehle(zuletzt);
  waehle(liste().length ? "teil" : "angaben", liste()[0]?.id || null);
}

function springeZu(schluessel) {
  const ziel = document.getElementById(`abschnitt-${schluessel}`);
  if (!ziel) return;
  spionRuhe = Date.now() + 900;   // waehrend des Sprungs nicht nachfuehren
  ziel.scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  abschnittMarkieren(schluessel);
}

function abschnittMarkieren(schluessel) {
  $$("#navigator [data-abschnitt]").forEach((a) => {
    if (a.dataset.abschnitt === schluessel) a.setAttribute("aria-current", "location"); else a.removeAttribute("aria-current");
  });
}

/* Welcher Abschnitt gerade oben steht, markiert der Navigator. */
let spion = null, spionRuhe = 0;
function abschnittSpion() {
  spion?.disconnect(); spion = null;
  const teile = $$("#editor .abschnitt[id]");
  if (!teile.length || MODUS[Z.ansicht] === "inhalt") return;
  const sichtbar = new Map();
  spion = new IntersectionObserver((eintraege) => {
    for (const e of eintraege) sichtbar.set(e.target.id, e.isIntersecting);
    if (Date.now() < spionRuhe) return;
    const erster = teile.find((t) => sichtbar.get(t.id));
    if (erster) abschnittMarkieren(erster.id.slice("abschnitt-".length));
  }, { root: $("#werkbereich"), rootMargin: "0px 0px -60% 0px" });
  teile.forEach((t) => spion.observe(t));
  abschnittMarkieren(teile[0].id.slice("abschnitt-".length));
}

/** Stand der Abschnitte der Veroeffentlichung: erledigt, offen, widerspruechlich. */
function abschnittStatus() {
  const w = Z.werk;
  if (!w) return;
  const namen = bilderImWerk().filter((n) => (Z.bilder || []).includes(n));
  const stand = {
    ki: kiStimmig(w.ki) ? "warn" : w.ki.text && w.ki.urheberrecht ? "gut" : "offen",
    bilder: !namen.length ? "" : namen.every((n) => (w.bilder?.[n]?.herkunft || "")) ? "gut" : "offen",
    impressum: (w.angaben.anschrift || "").trim() && (w.angaben.kontakt || "").trim() ? "gut" : "offen",
    handel: (w.angaben.kurzbeschreibung || "").trim() ? "gut" : "",
  };
  const titel = { gut: "erledigt", offen: "noch offen", warn: "widerspricht sich" };
  $$("#navigator [data-abschnitt]").forEach((a) => {
    const punkt = $(".status", a);
    if (!punkt) return;
    const s = stand[a.dataset.abschnitt] || "";
    punkt.className = "status " + s;
    punkt.title = titel[s] || "";
    punkt.hidden = !s;
  });
}

function neuerTeil() {
  const l = liste();
  const aktuell = Z.ansicht === "teil" ? l.find((x) => x.id === Z.auswahl) : null;
  let neu;
  if (istChronik()) {
    neu = { id: neueId(), datum: "", zusatz: "", titel: "", text: "", bild: null, hervorheben: false };
  } else {
    neu = { id: neueId(), titel: "", untertitel: "", gruppe: aktuell?.gruppe || "", text: Z.werk.typ === "tagebuch" ? "### \n\n" : "", bild: null };
  }
  const index = aktuell ? l.indexOf(aktuell) + 1 : l.length;
  l.splice(index, 0, neu);
  waehle("teil", neu.id);
  geaendert();
  $("#editor input")?.focus();
}

/* -------------------------------------------------------------- Felder */

let feldNummer = 0;
/** Eingabefeld, das ein Feld eines Objekts bindet: Beschriftung, Eingabe, Hinweis. */
function feld(obj, schluessel, beschriftung, art = "text", extra = {}) {
  const id = `feld-${++feldNummer}`;
  const istHaken = art === "checkbox";
  const hinweisId = extra.hinweis ? `${id}-h` : null;
  const attrs = { id, "aria-describedby": hinweisId, "data-fokus": extra.fokus || schluessel, ...extra.attrs };
  const eingabe = art === "textarea" ? h("textarea", { rows: extra.rows || 3, ...attrs })
    : art === "select" ? h("select", attrs, ...Object.entries(extra.optionen).map(([k, v]) => h("option", { value: k }, v)))
    : h("input", { type: art, ...attrs });
  if (istHaken) eingabe.checked = !!obj[schluessel]; else eingabe.value = obj[schluessel] ?? "";
  const hinweis = extra.hinweis ? h("span", { class: "hinweis", id: hinweisId }, extra.hinweis) : null;
  const beschr = h("label", { for: id, class: extra.versteckt ? "unsichtbar" : null }, beschriftung);
  const titel = extra.erklaerung ? h("span", { class: "feld-titel" }, beschr, erklaerKnopf(extra.erklaerung)) : beschr;
  if (art === "number") {
    // Erst beim Verlassen uebernehmen: leer oder ausserhalb der Grenzen wird korrigiert.
    eingabe.inputMode = "decimal";
    eingabe.addEventListener("change", () => {
      let zahl = Number(String(eingabe.value).replace(",", "."));
      if (eingabe.value === "" || !Number.isFinite(zahl)) { eingabe.value = obj[schluessel]; return; }
      const min = Number(eingabe.min), max = Number(eingabe.max);
      if (eingabe.min !== "" && zahl < min) zahl = min;
      if (eingabe.max !== "" && zahl > max) zahl = max;
      eingabe.value = zahl;
      if (zahl === obj[schluessel]) return;
      obj[schluessel] = zahl;
      geaendert(extra.vorschau !== false);
      extra.danach?.();
    });
  } else {
    eingabe.addEventListener(istHaken || art === "select" || art === "color" ? "change" : "input", () => {
      obj[schluessel] = istHaken ? eingabe.checked : eingabe.value;
      geaendert(extra.vorschau !== false);
      extra.danach?.();
    });
  }
  if (istHaken) return h("div", { class: "haken " + (extra.klasse || "") }, eingabe, titel, hinweis);
  const koerper = extra.einheit ? h("span", { class: "einheit" }, eingabe, h("span", { "aria-hidden": "true" }, extra.einheit)) : eingabe;
  return h("div", { class: "feld " + (extra.klasse || "") }, titel, koerper, hinweis);
}

function seitenkopf(kicker, titel, text, rechts = null) {
  return h("header", { class: "seitenkopf" },
    h("div", {}, h("p", { class: "kicker" }, kicker), h("h1", {}, titel), text ? h("p", { class: "leise" }, text) : null), rechts);
}
function abschnitt(schluessel, titel, beschreibung, ...inhalt) {
  return h("section", { class: "abschnitt", id: `abschnitt-${schluessel}`, "aria-labelledby": `abschnitt-${schluessel}-t` },
    h("div", { class: "abschnitt-kopf" }, h("div", {}, h("h2", { id: `abschnitt-${schluessel}-t` }, titel), beschreibung ? h("p", {}, beschreibung) : null)),
    ...inhalt);
}
function meldezeile(text) {
  return h("p", { class: "meldezeile" }, icon("warn"), h("span", {}, text));
}

/* ============================================================ Erklärungen */

/* Ein Baustein für alle Stellen, an denen ein Begriff nicht für sich spricht:
   ein kleines i neben der Beschriftung; ein Klick öffnet ein kleines Fenster
   mit ein bis drei einfachen, vollständigen Sätzen. Alle Texte stehen hier,
   damit sie einheitlich bleiben. */
const ERKLAERT = {
  word: ["Word-Dokument vorbereiten", "Gib in Word jedem Kapitel die Formatvorlage „Überschrift 1“ und dem Buchtitel die Formatvorlage „Titel“. Aus jeder Überschrift 1 wird ein Kapitel, aus Überschrift 2 ein Zwischentitel. Beginnen die Überschriften mit einem Datum, entsteht eine Chronik oder ein Tagebuch. Vor dem Übernehmen siehst du, was Druckreif erkannt hat."],
  werkart: ["Werkart", "Die Werkart bestimmt den Aufbau des Buchs: eine einzelne Geschichte, ein Buch mit mehreren Geschichten oder Kapiteln, eine Chronik entlang einer Zeitleiste oder eine Tagebuchnovelle. Du kannst sie später wechseln, deine Texte bleiben erhalten."],
  isbn: ["ISBN", "Die ISBN ist die Nummer, unter der ein Buch im Handel geführt wird. Du bekommst sie bei der ISBN-Agentur oder von deinem Druckdienstleister. Druckausgabe und E-Book brauchen je eine eigene ISBN."],
  datum: ["Datum", "Wann das Ereignis stattfand: eine Jahreszahl, ein genaues Datum oder ein Zeitraum wie „Herbst 2028“. Ist „Nach Datum ordnen“ eingeschaltet, rückt der Eintrag damit an seinen Platz in der Zeitleiste."],
  zusatz: ["Zusatz über dem Titel", "Eine kurze Zeile, die im Buch klein über dem Titel des Eintrags steht, zum Beispiel „Zehn Jahre später“. Du kannst das Feld leer lassen."],
  wendepunkt: ["Wendepunkt", "Markiert ein Ereignis, das für die Chronik besonders wichtig ist. Im Buch steht sein Titel größer, und im Inhaltsverzeichnis ist er fett gedruckt."],
  oberthema: ["Oberthema", "Fasst mehrere Geschichten unter einer gemeinsamen Überschrift zusammen. Geschichten mit demselben Oberthema stehen im Buch hintereinander in einem eigenen Teil. In einem Roman sind das die Teile, etwa „Erster Teil“."],
  streng: ["Streng prüfen", "Meldet zusätzlich Hinweise zu Stil und Typografie, etwa sehr lange Sätze, Füllwörter oder umgangssprachliche Wendungen. Das sind Anregungen, keine Fehler – gerade in literarischen Texten ist vieles davon gewollt."],
  normseite: ["Normseite", "Mit Normseiten geben Verlage den Umfang eines Textes an. Eine Normseite hat 1.800 Zeichen. So lässt sich die Länge vergleichen, egal in welcher Schrift der Text steht."],
  bildplatz: ["Offener Bildplatz", "Hier ist ein Bild vorgesehen, aber noch keins gewählt. Im Druck bleibt die Stelle leer, bis du ein Bild wählst. In der Vorschau zeigt ein Rahmen die Bildidee."],
  bildidee: ["Bildidee", "Beschreibt, was auf dem Bild zu sehen sein soll. Sie kommt meist aus dem Entwurf und hilft dir, das passende Bild zu finden oder zu erstellen. Im Buch erscheint sie nicht."],
  lage: ["Lage des Bildes", "Bestimmt, wo das Bild im Verhältnis zum Text steht: davor, danach, in halber Breite neben dem Text oder allein auf einer ganzen Seite."],
  aufloesung: ["Auflösung (dpi)", "Zeigt, wie scharf das Bild in dieser Größe gedruckt wird. Ab 300 dpi ist es scharf, unter 200 dpi wirkt es unscharf. Abhilfe schafft eine größere Bilddatei."],
  herkunft: ["Herkunft des Bildes", "Gibt an, ob das Bild ohne KI entstanden ist, mit KI verändert oder erzeugt wurde oder von jemand anderem stammt. Daraus entstehen die Kennzeichnung am Bild und der Bildnachweis im Impressum."],
  alttext: ["Alternativtext", "Eine kurze Beschreibung dessen, was auf dem Bild zu sehen ist. Vorleseprogramme lesen sie blinden und sehbehinderten Menschen vor. Sie steht im E-Book und auf der Lese-Webseite, nicht im gedruckten Buch."],
  vorschau: ["Vorschau", "„Ausschnitt“ setzt nur den Teil, an dem du gerade arbeitest – das geht schnell. „Ganzes Werk“ setzt das ganze Buch mit Titelei und Inhaltsverzeichnis, so wie es gedruckt wird."],
  schriftgroesse: ["Schriftgröße", "Die Größe der Buchschrift in Punkt (pt). Romane sind meist in 10 bis 12 pt gesetzt."],
  zeilenabstand: ["Zeilenabstand", "Der Abstand von einer Zeile zur nächsten, als Vielfaches der Schriftgröße. 1,4 heißt: Bei 10 pt Schrift liegen die Zeilen 14 pt auseinander. Bücher liegen meist zwischen 1,3 und 1,5."],
  akzentfarbe: ["Akzentfarbe", "Eine Farbe, die das Buch dezent prägt: für Linien, große Anfangsbuchstaben, Jahreszahlen und den Umschlag, wenn es kein Titelbild gibt."],
  blocksatz: ["Blocksatz", "Alle Zeilen sind gleich lang und schließen links und rechts bündig ab, wie in den meisten Romanen. Ausgeschaltet enden die Zeilen rechts unterschiedlich lang."],
  silbentrennung: ["Silbentrennung", "Trennt lange Wörter am Zeilenende nach den deutschen Regeln. Das verhindert große Lücken zwischen den Wörtern, besonders im Blocksatz."],
  mikrotypografie: ["Mikrotypografie", "Setzt beim Satz automatisch die richtigen Buchzeichen: deutsche Anführungszeichen „…“, Gedankenstriche statt Bindestrichen und echte Auslassungspunkte. Dazu kommen schmale Abstände, etwa in „z. B.“."],
  initial: ["Initial", "Der erste Buchstabe eines Kapitels wird groß über mehrere Zeilen gesetzt, wie in klassisch gestalteten Büchern."],
  kolumnentitel: ["Kolumnentitel", "Eine kleine Kopfzeile oben auf den Seiten: links der Titel des Werks, rechts der Titel des Kapitels. So weiß man beim Blättern, wo man ist."],
  titelei: ["Titelei", "Die Seiten vor dem Text: der Schmutztitel mit dem Titel allein, die Titelseite mit Autor und Gattung und das Impressum. Ausgeschaltet beginnt das Buch direkt mit dem Text, und das Impressum steht am Ende."],
  kapitel_rechts: ["Kapitel beginnen rechts", "Jedes Kapitel beginnt auf einer rechten Seite, wie im klassischen Buchdruck. Dafür bleibt die Seite davor manchmal leer."],
  jahresachse: ["Jahresachse", "Über jedem Eintrag steht eine schmale Zeitlinie mit den Jahren der ganzen Chronik; der aktuelle Eintrag ist farbig markiert. So sieht man beim Lesen, wo man in der Zeit steht."],
  beschnitt: ["Beschnittzugabe", "Die Druckerei schneidet das Buch nach dem Druck auf sein Endformat. Damit Bilder sauber bis an den Rand reichen, ragen sie im Druck-PDF ein paar Millimeter darüber hinaus. Meist sind es 3 mm; deine Druckerei nennt dir den Wert."],
  druckdienst: ["Druckdienst", "Jeder Dienst verlangt die Druckdaten etwas anders: mit oder ohne Beschnitt, in einem bestimmten PDF-Format, mit eigenem oder fremdem Strichcode. Wähle den Dienst, bei dem du druckst – Druckreif stellt alles passend ein."],
  papier: ["Papier", "Cremeweißes Papier ist für Romane üblich und schont die Augen; weißes Papier passt zu Sachbüchern und Bildern. Das Papier bestimmt auch, wie dick das Buch wird – und damit die Breite des Buchrückens."],
  innenteil: ["Innenteil", "Schwarz-Weiß ist deutlich günstiger. Druckreif rechnet dann alle Farben und Bilder in Grautöne um, und die Vorschau zeigt das Buch so, wie es aus der Druckmaschine kommt. Farbig lohnt sich nur bei vielen farbigen Bildern."],
  rueckenbreite: ["Rückenbreite", "Der Buchrücken ist so breit, wie das Buch dick ist. Druckreif berechnet ihn aus Seitenzahl und Papier. Jeder Druckdienst hat einen Umschlagrechner – trägst du dessen Wert hier ein, gilt er."],
  umschlag_beschnitt: ["Beschnitt des Umschlags", "Wie die Seiten wird auch der Umschlag nach dem Druck zugeschnitten. Farbflächen und Bilder reichen deshalb ein paar Millimeter über den Rand. Beim Hardcover wird der Umschlag um die Buchdeckel geschlagen; dafür braucht er mehr Rand."],
  strichcode: ["Strichcode (ISBN)", "Der Strichcode auf der Rückseite enthält die ISBN, damit der Handel das Buch scannen kann. BoD und Amazon KDP drucken ihn selbst – Druckreif hält die Fläche frei. Bei anderen Diensten setzt Druckreif ihn aus der ISBN, die du unter „Veröffentlichung“ einträgst."],
  rueckenschrift: ["Rückenschrift", "International üblich (ISO 6357) läuft die Schrift von oben nach unten: liegt das Buch mit der Vorderseite nach oben, ist sie lesbar. In Deutschland war lange die Gegenrichtung üblich. Druckreif setzt Rückenschrift erst, wenn der Rücken breit genug ist."],
  pdfx: ["PDF/X", "Ein PDF nach der Norm für Druckdaten: alle Schriften eingebettet, alle Farben für den Druck umgerechnet, keine Transparenzen. So kommt das Buch bei jeder Druckerei gleich aus der Maschine."],
  schnittmarken: ["Schnittmarken", "Feine Linien in den Ecken des Druck-PDFs. Sie zeigen der Druckerei, wo geschnitten wird. Manche Druckdienstleister wollen das PDF ohne Schnittmarken – frag im Zweifel nach."],
  bildplaetze: ["Offene Bildplätze zeigen", "Zeigt im PDF einen Rahmen mit der Bildidee, wo noch ein Bild fehlt. Das ist praktisch für Probedrucke. Für den echten Druck schaltest du es aus."],
  ki_bilder: ["KI-Bilder kennzeichnen", "Mit KI erzeugte oder veränderte Bilder sollten als solche erkennbar sein. Du wählst, ob eine kleine Marke direkt am Bild steht oder ob der Hinweis nur im Bildnachweis des Impressums erscheint."],
  bildnachweis: ["Bildnachweis", "Eine Liste aller Bilder im Buch mit Herkunft, Urheber und Lizenz. Sie steht im Impressum."],
  druckvermerk: ["Platz für den Vermerk des Dienstleisters", "Manche Druckdienstleister drucken eigene Angaben ins Impressum, etwa BoD ein FSC-Logo oben oder tolino media einen Vermerk unten. Hier hältst du dafür Platz frei."],
  dnb: ["Hinweis der Deutschen Nationalbibliothek", "Der übliche Satz im Impressum, dass die Deutsche Nationalbibliothek das Buch in ihrem Verzeichnis führt. Er gehört in Bücher, die mit ISBN im Handel erscheinen."],
  tdm: ["Text und Data Mining", "Damit untersagst du, dass dein Buch automatisch ausgewertet wird, etwa zum Training von KI (§ 44b UrhG). Der Satz steht im Impressum, im E-Book und auf der Webseite zusätzlich in einer Form, die Programme lesen. Bei vollständig KI-generierten Texten entfällt er, weil sie nicht geschützt sind."],
  pitch: ["Pitch", "Das Buch in zwei, drei Sätzen: worum es geht und was es besonders macht. Verlage lesen den Pitch zuerst, oft entscheidet er, ob sie weiterlesen."],
  synopsis: ["Synopsis", "Eine Zusammenfassung des ganzen Inhalts auf etwa einer Seite, mit dem Ende. Sie ist nur für den Verlag gedacht und darf deshalb alles verraten."],
  thema: ["Thema-Klassifikation", "Thema ist das internationale System, mit dem der Buchhandel Bücher in Warengruppen einordnet. Der Code FBA steht zum Beispiel für moderne Belletristik. Den passenden Code nennt dir dein Druckdienstleister."],
  vergleichstitel: ["Vergleichstitel", "Zwei oder drei bekannte Bücher, die deinem ähneln, mit Autor und Jahr. Sie zeigen dem Verlag, für wen dein Buch ist und wo es im Regal stehen würde."],
  barrierefreiheit: ["Barrierefreiheit", "Beschreibt, wie gut das E-Book für Menschen mit Einschränkungen nutzbar ist, etwa mit Vorlesefunktion. Die üblichen Angaben setzt Druckreif schon selbst ins E-Book; hier kannst du eigene ergänzen."],
};

const ERKLAER = { knopf: null };

/** Das kleine i neben einer Beschriftung. */
function erklaerKnopf(schluessel) {
  const eintrag = ERKLAERT[schluessel];
  if (!eintrag) return null;
  return h("button", { type: "button", class: "erklaer", "aria-label": `Was bedeutet „${eintrag[0]}“?`, title: "Erklärung",
    "aria-expanded": "false", "aria-controls": "erklaerfenster", dataset: { erklaert: schluessel },
    onclick: (e) => { e.preventDefault(); e.stopPropagation(); erklaerungUmschalten(e.currentTarget); } }, icon("info"));
}

/* Ein Fenster für alle Erklärungen. Es bleibt im Dokument (geschlossen nur
   unsichtbar), damit Bildschirmleser den Text beim Öffnen vorlesen. */
function erklaerFenster() {
  let f = $("#erklaerfenster");
  if (!f) {
    f = h("div", { id: "erklaerfenster", class: "erklaerfenster", role: "status", tabindex: "-1" });
    document.body.append(f);
  }
  return f;
}
function erklaerungUmschalten(knopf) {
  if (ERKLAER.knopf === knopf) { erklaerungSchliessen(); return; }
  erklaerungSchliessen();
  const [begriff, text] = ERKLAERT[knopf.dataset.erklaert];
  const f = erklaerFenster();
  f.classList.add("offen");
  fuelle(f, h("strong", {}, begriff), h("p", {}, text));
  knopf.setAttribute("aria-expanded", "true");
  ERKLAER.knopf = knopf;
  erklaerungPlatzieren();
}
/** Unter das i, sonst darüber; folgt dem i beim Scrollen und schließt, wenn es aus dem Blick gerät. */
function erklaerungPlatzieren() {
  const knopf = ERKLAER.knopf;
  if (!knopf) return;
  const k = knopf.getBoundingClientRect();
  const kopf = $(".kopf")?.getBoundingClientRect().bottom || 0;
  if (!knopf.isConnected || !k.width || k.bottom < kopf || k.top > innerHeight) { erklaerungSchliessen(); return; }
  const f = erklaerFenster(), r = f.getBoundingClientRect();
  const links = Math.max(8, Math.min(k.left - 10, innerWidth - r.width - 8));
  const oben = k.bottom + 6 + r.height > innerHeight - 8 ? Math.max(8, k.top - 6 - r.height) : k.bottom + 6;
  f.style.left = `${links}px`; f.style.top = `${oben}px`;
}
function erklaerungSchliessen(fokus = false) {
  const knopf = ERKLAER.knopf;
  if (!knopf) return;
  ERKLAER.knopf = null;
  knopf.setAttribute("aria-expanded", "false");
  const f = erklaerFenster();
  f.classList.remove("offen");
  fuelle(f);
  if (fokus && knopf.isConnected) knopf.focus();
}
function erklaerungenVorbereiten() {
  // Esc schliesst zuerst die Erklaerung, bevor andere Esc-Wege (Leiste, Einstellungen) greifen.
  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && ERKLAER.knopf) { e.preventDefault(); e.stopImmediatePropagation(); erklaerungSchliessen(true); }
  }, true);
  document.addEventListener("pointerdown", (e) => {
    if (ERKLAER.knopf && !ERKLAER.knopf.contains(e.target) && !erklaerFenster().contains(e.target)) erklaerungSchliessen();
  }, true);
  document.addEventListener("focusout", (e) => {
    if (ERKLAER.knopf && e.target === ERKLAER.knopf && e.relatedTarget !== erklaerFenster()) erklaerungSchliessen();
  });
  let geplant = false;
  const folgen = () => {
    if (!ERKLAER.knopf || geplant) return;
    geplant = true;
    requestAnimationFrame(() => { geplant = false; erklaerungPlatzieren(); });
  };
  addEventListener("scroll", folgen, true);
  addEventListener("resize", folgen);
  $("#vorschau-erklaerung")?.replaceWith(erklaerKnopf("vorschau"));
}

/* -------------------------------------------------------------- Werkbereich */

function editorZeichnen() {
  const ed = $("#editor");
  const merk = fokusMerken(ed);
  ed.replaceChildren();
  ed.dataset.ansicht = Z.ansicht;
  if (Z.ansicht === "angaben") angabenZeichnen(ed);
  else if (Z.ansicht === "texte") texteZeichnen(ed);
  else if (Z.ansicht === "gestaltung") gestaltungZeichnen(ed);
  else if (Z.ansicht === "veroeffentlichung") veroeffentlichungZeichnen(ed);
  else teilZeichnen(ed);
  abschnittSpion();
  fokusSetzen(merk, ed);
}

function teilPosition(teil) {
  const l = liste();
  return `${werkInfo().teil} ${l.indexOf(teil) + 1} von ${l.length}`;
}

function teilZeichnen(ed) {
  const teil = liste().find((x) => x.id === Z.auswahl);
  const info = werkInfo();
  if (!teil) {
    ed.append(h("div", { class: "leerzustand" }, icon(info.symbol),
      h("h2", {}, liste().length ? `${info.teil} wählen` : `Noch keine ${info.teile === "Zeitleiste" ? "Einträge" : info.teile}`),
      h("p", {}, liste().length ? "Links in der Gliederung einen Teil wählen." : "Lege den ersten an oder hänge einen Text an."),
      h("div", { class: "knopfreihe" },
        h("button", { type: "button", class: "primaer", onclick: neuerTeil }, icon("plus"), `${info.teil} hinzufügen`),
        h("button", { type: "button", onclick: anhaengenDialog }, icon("anhaengen"), "Text anhängen…"))));
    return;
  }
  const chronik = istChronik();
  const auffrischen = () => navEintragZeigen(teil);
  ed.append(h("div", { class: "teilkopf" },
    h("p", { class: "kicker" }, teilPosition(teil)),
    h("span", { class: "knopfreihe" },
      h("button", { type: "button", class: "symbol klein", title: "Nach oben (Alt+↑)", "aria-label": "Nach oben", onclick: () => verschiebe(teil.id, -1) }, icon("hoch")),
      h("button", { type: "button", class: "symbol klein", title: "Nach unten (Alt+↓)", "aria-label": "Nach unten", onclick: () => verschiebe(teil.id, 1) }, icon("runter")),
      h("button", { type: "button", class: "symbol klein gefahr", title: `${info.teil} entfernen`, "aria-label": `${info.teil} entfernen`, onclick: () => {
        if (!confirm(`„${teil.titel || info.teil}“ entfernen?`)) return;
        const l = liste(); const i = l.indexOf(teil); l.splice(i, 1);
        Z.auswahl = l[Math.max(0, i - 1)]?.id || null;
        if (!Z.auswahl) Z.ansicht = "angaben";
        navigatorZeichnen(); editorZeichnen(); geaendert();
      } }, icon("loeschen")))));

  if (chronik) {
    ed.append(h("div", { class: "metazeile" },
      datumsfeld(teil, auffrischen),
      feld(teil, "zusatz", "Zusatz über dem Titel", "text", { erklaerung: "zusatz", attrs: { placeholder: "z. B. Winter 2038 · Zehn Jahre später" } }),
      feld(teil, "hervorheben", "Als Wendepunkt hervorheben", "checkbox", { erklaerung: "wendepunkt" })));
  }
  ed.append(feld(teil, "titel", "Titel", "text", { klasse: "titelfeld", versteckt: true, danach: auffrischen, attrs: { placeholder: "Titel" } }));
  if (!chronik) {
    if (Z.werk.typ === "band") {
      ed.append(h("div", { class: "raster" },
        feld(teil, "gruppe", "Oberthema", "text", { erklaerung: "oberthema", danach: navigatorZeichnen, attrs: { list: "oberthemen", placeholder: "z. B. Stadt" } }),
        feld(teil, "untertitel", "Untertitel"),
        h("datalist", { id: "oberthemen" }, ...[...new Set(Z.werk.teile.map((t) => t.gruppe).filter(Boolean))].map((g) => h("option", { value: g })))));
    } else {
      ed.append(h("div", { class: "raster" },
        feld(teil, "untertitel", Z.werk.typ === "tagebuch" ? "Zeitraum" : "Untertitel", "text",
          { attrs: { placeholder: Z.werk.typ === "tagebuch" ? "z. B. März bis Mai 2031" : "" } })));
    }
  }

  ed.append(bildEditor(teil, chronik ? "Bild zum Eintrag" : "Bild zum Kapitel"));

  const textfeld = h("textarea", { class: "fliesstext", spellcheck: true, lang: Z.werk.angaben?.sprache || "de", "aria-label": "Text",
    placeholder: "Text hier schreiben oder einfügen.\n\nLeerzeile = neuer Absatz · *kursiv* · **fett** · * * * = Szenenwechsel · ## Zwischentitel" });
  textfeld.value = teil.text;
  const zaehler = h("span");
  const zaehlen = () => {
    const w = (teil.text.match(/[\p{L}\p{N}]+/gu) || []).length;
    zaehler.textContent = `${w.toLocaleString("de-DE")} Wörter · ${(teil.text.length / 1800).toFixed(1).replace(".", ",")} Normseiten`;
  };
  textfeld.addEventListener("input", () => { teil.text = textfeld.value; zaehlen(); geaendert(); });
  textfeld.addEventListener("paste", (e) => einfuegenAlsAuszeichnung(e, textfeld, teil, zaehlen));
  zaehlen();
  ed.append(h("div", { class: "schreibflaeche" }, werkzeugleiste(textfeld), textfeld),
    h("div", { class: "zaehler" }, h("span", { class: "feld-titel" }, zaehler, erklaerKnopf("normseite")), h("span", {}, "Strg+I kursiv · Strg+B fett")));
}

function datumsfeld(teil, auffrischen) {
  const el = feld(teil, "datum", "Datum", "text", { erklaerung: "datum", danach: auffrischen, attrs: { placeholder: "1989 · 9. November 1989 · Herbst 2028" } });
  // Beim Verlassen des Feldes rueckt der Eintrag an seinen Platz in der Zeit.
  $("input", el).addEventListener("change", zeitleisteOrdnen);
  return el;
}

/** Text an der Einfügemarke einsetzen – so, dass Strg+Z ihn wieder zurücknimmt. */
function textEinsetzen(feldEl, text, a = feldEl.selectionStart, b = feldEl.selectionEnd) {
  feldEl.focus();
  feldEl.setSelectionRange(a, b);
  if (!text || !document.execCommand("insertText", false, text)) {
    feldEl.setRangeText(text, a, b, "end");
    feldEl.dispatchEvent(new Event("input"));
  }
}

function werkzeugleiste(feldEl) {
  const umschliessen = (vorne, hinten = vorne) => {
    const { selectionStart: a, selectionEnd: b, value } = feldEl;
    const auswahl = value.slice(a, b) || "Text";
    textEinsetzen(feldEl, vorne + auswahl + hinten, a, b);
    feldEl.setSelectionRange(a + vorne.length, a + vorne.length + auswahl.length);
  };
  const zeileEinfuegen = (zeile) => textEinsetzen(feldEl, `\n\n${zeile}\n\n`);
  const leiste = h("div", { class: "werkzeuge", role: "toolbar", "aria-label": "Auszeichnung" },
    h("button", { type: "button", class: "kursiv", title: "Kursiv (Strg+I)", "aria-label": "Kursiv", onclick: () => umschliessen("*") }, "K"),
    h("button", { type: "button", class: "fett", title: "Fett (Strg+B)", "aria-label": "Fett", onclick: () => umschliessen("**") }, "F"),
    h("span", { class: "trenner", "aria-hidden": "true" }),
    h("button", { type: "button", title: "Szenenwechsel (* * *)", "aria-label": "Szenenwechsel", onclick: () => zeileEinfuegen("* * *") }, "* * *"),
    h("button", { type: "button", title: "Zwischentitel (## …)", onclick: () => zeileEinfuegen("## Zwischentitel") }, "Zwischentitel"),
    Z.werk.typ === "tagebuch" ? h("button", { type: "button", title: "Datumszeile eines Tagebucheintrags (### …)", onclick: () => zeileEinfuegen("### Datum") }, "Datumszeile") : null,
    h("button", { type: "button", title: "Zitat oder Brief (> …)", onclick: () => umschliessen("> ", "") }, "Zitat"),
    h("span", { class: "trenner", "aria-hidden": "true" }),
    h("button", { type: "button", title: "Bild an dieser Stelle im Text", onclick: () => bildWaehlen((name) => zeileEinfuegen(`![Bildunterschrift](${name})`)) }, icon("bild"), "Bild im Text"));
  feldEl.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "i") { e.preventDefault(); umschliessen("*"); }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") { e.preventDefault(); umschliessen("**"); }
  });
  return leiste;
}

/** Eingefuegtes HTML (Zwilling, Word, Browser) wird zu Druckreif-Auszeichnung. */
function einfuegenAlsAuszeichnung(e, feldEl) {
  const html = e.clipboardData.getData("text/html");
  if (!html) return;  // reiner Text: Browser fuegt selbst ein
  e.preventDefault();
  const doc = new DOMParser().parseFromString(html, "text/html");
  // Auszeichnung nur an Wortgrenzen: Leerzeichen bleiben ausserhalb der Sternchen.
  const marke = (innen, z) => { const m = innen.match(/^(\s*)([\s\S]*?)(\s*)$/); return m[2] ? `${m[1]}${z}${m[2]}${z}${m[3]}` : innen; };
  const inline = (n) => {
    if (n.nodeType === 3) return n.textContent.replace(/\s+/g, " ");
    if (n.nodeType !== 1) return "";
    const tag = n.tagName.toLowerCase();
    if (tag === "br") return "\n";
    let innen = [...n.childNodes].map(inline).join("");
    const stil = n.getAttribute("style") || "";
    // Google Docs umschliesst alles mit <b style="font-weight:normal"> - das ist nicht fett.
    const fett = tag === "b" || tag === "strong" ? !/font-weight:\s*(normal|[1-5]00)\b/.test(stil) : /font-weight:\s*(bold|[6-9]00)/.test(stil);
    const kursiv = tag === "i" || tag === "em" ? !/font-style:\s*normal/.test(stil) : /font-style:\s*italic/.test(stil);
    if (kursiv) innen = marke(innen, "*");
    if (fett) innen = marke(innen, "**");
    return innen;
  };
  const INLINE = new Set(["a", "abbr", "b", "bdi", "bdo", "cite", "code", "del", "dfn", "em", "font", "i", "ins", "kbd", "mark", "q", "s",
    "samp", "small", "span", "strong", "sub", "sup", "time", "u", "var", "br"]);
  const BLOCK = "p,div,h1,h2,h3,h4,h5,h6,li,ul,ol,blockquote,hr,table,pre,section,article,figure";
  const bloecke = [];
  const geh = (n) => {
    // Aufeinanderfolgender Text und Inline-Elemente bilden zusammen einen Absatz.
    let lauf = [];
    const laufSchliessen = () => {
      const t = lauf.map(inline).join("").split("\n").map((z) => z.trim()).join("\n").trim();
      if (t) bloecke.push(t);
      lauf = [];
    };
    for (const k of n.childNodes) {
      if (k.nodeType === 3) { lauf.push(k); continue; }
      if (k.nodeType !== 1) continue;
      const tag = k.tagName.toLowerCase();
      if (INLINE.has(tag) && !k.dataset?.b && !k.querySelector(BLOCK)) { lauf.push(k); continue; }
      laufSchliessen();
      if (k.dataset?.b === "linie") { bloecke.push("* * *"); continue; }
      if (k.dataset?.b === "chbild") continue;
      if (/^h[1-6]$/.test(tag)) bloecke.push((tag === "h3" ? "### " : "## ") + inline(k).trim());
      else if (tag === "p" || tag === "li") { const t = inline(k).split("\n").map((z) => z.trim()).join("\n").trim(); if (t) bloecke.push((tag === "li" ? "• " : "") + t); }
      else if (tag === "blockquote") {
        const zeilen = k.querySelector("p") ? [...k.querySelectorAll("p")].map((x) => inline(x).trim()).join("\n") : inline(k).trim();
        bloecke.push(zeilen.split("\n").map((z) => "> " + z.trim()).join("\n"));
      }
      else if (tag === "hr") bloecke.push("* * *");
      else geh(k);
    }
    laufSchliessen();
  };
  geh(doc.body);
  textEinsetzen(feldEl, bloecke.join("\n\n"));
}

/* ---------------------------------------------------------- Bilder */

/** Bild eines Kapitels, Eintrags oder der Umschlag: Platz, Datei, Unterschrift, Lage, Herkunft. */
function bildEditor(ziel, ueberschrift, schluessel = "bild", optionen = {}) {
  const box = h("div", { class: "bildblock" });
  const neu = () => { zeichnen(); navigatorZeichnen(); optionen.danach?.(); geaendert(); };
  const zeichnen = () => {
    const bild = ziel[schluessel];
    if (!bild) {
      fuelle(box, h("button", { type: "button", class: "bild-leer", "data-fokus": `bild-${schluessel}`, onclick: () => {
        ziel[schluessel] = { datei: "", beschreibung: "", unterschrift: "", lage: "oben" };
        if (optionen.titelbild) bildWaehlen((name) => { ziel[schluessel].datei = name; neu(); }); else neu();
      } }, icon("plus"), optionen.titelbild ? "Titelbild wählen" : `${ueberschrift} hinzufügen`));
      return;
    }
    const offen = !bild.datei;
    const vorschau = h("div", { class: "vorschaubild" }, bild.datei
      ? h("img", { src: `/api/werke/${Z.werk.id}/bilder/${encodeURIComponent(bild.datei)}?klein=1`, alt: "" })
      : icon("bild"));
    const aufloesung = h("span", { class: "chip", hidden: true });
    const aufloesungHinweis = h("p", { class: "hinweis", hidden: true });
    if (bild.datei) {
      api(`/api/werke/${Z.werk.id}/bilder/${encodeURIComponent(bild.datei)}/info`).then((i) => {
        const stufe = i.dpi_textbreite < 200 ? "fehler" : i.dpi_textbreite < 300 ? "warn" : "gut";
        aufloesung.textContent = `${i.dpi_textbreite} dpi`;
        aufloesung.className = `chip ${stufe}`;
        aufloesung.title = `${i.breite} × ${i.hoehe} px · ${i.dpi_textbreite} dpi auf Satzbreite`;
        aufloesung.hidden = false;
        if (i.dpi_textbreite < 300) {
          aufloesungHinweis.textContent = `${i.breite} × ${i.hoehe} px – für 300 dpi höchstens ${i.max_breite_mm_300dpi} mm breit drucken.`;
          aufloesungHinweis.className = `hinweis ${stufe === "fehler" ? "fehler" : "warn"}`;
          aufloesungHinweis.hidden = false;
        }
      }).catch(() => {});
    }
    const angabe = bild.datei ? bildangabe(bild.datei) : null;
    const herkunftChip = angabe ? h("span", { class: "chip" }) : null;
    const chipNeu = () => {
      if (!angabe) return;
      herkunftChip.textContent = angabe.herkunft ? Z.vorgaben.bild_herkunft[angabe.herkunft] || angabe.herkunft : "Herkunft fehlt";
      herkunftChip.className = "chip" + (angabe.herkunft ? "" : " warn");
    };
    chipNeu();
    fuelle(box, h("div", { class: "bildkarte" + (offen ? " offen" : "") },
      vorschau,
      h("div", { class: "bild-rechts" },
        h("div", { class: "bild-zeile" },
          h("h3", { class: "feld-titel" }, offen ? "Offener Bildplatz" : ueberschrift, offen ? erklaerKnopf("bildplatz") : null),
          h("span", { class: "knopfreihe" }, aufloesung, bild.datei ? erklaerKnopf("aufloesung") : null,
            h("button", { type: "button", class: "klein", "data-fokus": `bild-${schluessel}`, onclick: () => bildWaehlen((name) => { bild.datei = name; neu(); }) },
              bild.datei ? "Anderes Bild" : "Bild wählen"),
            h("button", { type: "button", class: "symbol klein gefahr", title: optionen.titelbild ? "Titelbild entfernen" : "Bildplatz entfernen",
              "aria-label": optionen.titelbild ? "Titelbild entfernen" : "Bildplatz entfernen", onclick: () => { ziel[schluessel] = null; neu(); } }, icon("loeschen")))),
        offen ? (bild.beschreibung ? h("p", { class: "bildidee" }, `„${bild.beschreibung}“`) : h("p", { class: "hinweis" }, "Noch kein Bild gewählt – im Druck erscheint hier nichts.")) : null,
        aufloesungHinweis,
        optionen.titelbild ? null : h("div", { class: "bild-unten" },
          feld(bild, "unterschrift", "Bildunterschrift"),
          feld(bild, "lage", "Lage", "select", { erklaerung: "lage", optionen: { oben: "vor dem Text", unten: "nach dem Text", seite: "neben dem Text (halbe Breite)", ganzseitig: "ganzseitig" } })),
        h("details", { class: "aufklapp" },
          h("summary", {}, bild.datei ? "Herkunft, Alternativtext & Bildidee" : "Bildidee", herkunftChip),
          h("div", { class: "stapel" },
            bild.datei ? herkunftFelder(bild.datei, chipNeu) : null,
            feld(bild, "beschreibung", "Bildidee", "textarea", { rows: 2, vorschau: false, erklaerung: "bildidee", hinweis: "Erscheint nicht im Buch." }))))));
  };
  zeichnen();
  return box;
}

/** Bildauswahl: Bilder des Werks, Eingangsordner, Hochladen.
 *  Mit `gewaehlt` waehlt man ein Bild aus; ohne verwaltet man die Bilder des Werks. */
async function bildWaehlen(gewaehlt = null) {
  const werk = Z.werk;
  const inhalt = h("div", { class: "stapel" });
  oeffneSeitenfenster(gewaehlt ? "Bild wählen" : "Bilder des Werks", inhalt);
  const zeichnen = async () => {
    const [bilder, eingang] = await Promise.all([api(`/api/werke/${werk.id}/bilder`), api("/api/eingang").catch(() => [])]);
    if (Z.werk !== werk || !inhalt.isConnected) return;
    Z.bilder = bilder;
    const kachel = (src, name, onclick) => {
      const kinder = [h("img", { src, alt: "", loading: "lazy" }), h("span", {}, name)];
      return onclick ? h("button", { type: "button", title: name, onclick }, ...kinder) : h("figure", { title: name }, ...kinder);
    };
    fuelle(inhalt,
      ablage(async () => { await zeichnen(); }, werk),
      gewaehlt ? null : platzVorschlag(zeichnen),
      h("section", {},
        h("h3", {}, `Im Werk (${Z.bilder.length})`),
        Z.bilder.length ? h("div", { class: "bildraster" }, ...Z.bilder.map((n) =>
          kachel(`/api/werke/${werk.id}/bilder/${encodeURIComponent(n)}?klein=1`, n, gewaehlt ? () => { gewaehlt(n); schliesseSeitenfenster(); } : null)))
          : h("p", { class: "hinweis" }, "Noch keine Bilder im Werk."),
        gewaehlt ? null : h("p", { class: "hinweis" }, "Einem Kapitel oder Eintrag ordnest du ein Bild unter „Bild“ zu, Herkunft und Alternativtext unter „Veröffentlichung“.")),
      h("section", {},
        h("h3", {}, "Bilder-Eingang"),
        h("p", { class: "hinweis" }, "Bilder, die du in den Ordner „eingang“ bei deinen Werken legst – z. B. vom Laptop über die Netzwerkfreigabe –, erscheinen hier."),
        eingang.length ? h("div", { class: "bildraster" }, ...eingang.map((n) =>
          kachel(`/api/eingang/${encodeURIComponent(n)}`, n, async () => {
            try {
              const r = await api(`/api/werke/${werk.id}/bilder/aus-eingang`, { method: "POST", body: { name: n } });
              if (Z.werk !== werk) return;
              if (gewaehlt) { gewaehlt(r.bilder[0]); schliesseSeitenfenster(); } else { melde("Ins Werk übernommen."); await zeichnen(); }
            } catch (fehler) { melde(fehler.message, true); }
          })))
          : h("p", { class: "hinweis" }, "Der Bilder-Eingang ist leer.")));
  };
  await zeichnen();
}

/**
 * Offene Bildplätze der Reihe nach füllen: Wer seine Bilder in der Reihenfolge
 * des Buchs benennt (01-…, 02-…), ordnet sie mit einem Klick zu. Ein Bild mit
 * „titel“, „cover“ oder „umschlag“ im Namen wird das Titelbild.
 */
function platzVorschlag(danach) {
  const w = Z.werk;
  const benutzt = new Set(bilderImWerk());
  const frei = (Z.bilder || []).filter((n) => !benutzt.has(n)).sort((a, b) => a.localeCompare(b, "de", { numeric: true }));
  const paare = [];
  if (w.titelbild && !w.titelbild.datei) {
    const titel = frei.find((n) => /titel|cover|umschlag/i.test(n));
    if (titel) { paare.push(["Titelbild", w.titelbild, titel]); frei.splice(frei.indexOf(titel), 1); }
  }
  const rest = frei.filter((n) => !/titel|cover|umschlag/i.test(n));
  liste().forEach((t, i) => {
    if (t.bild && !t.bild.datei && rest.length) {
      const name = istChronik() ? [t.datum, t.titel].filter(Boolean).join(" ") : t.titel || `Teil ${i + 1}`;
      paare.push([name || `Eintrag ${i + 1}`, t.bild, rest.shift()]);
    }
  });
  if (!paare.length) return null;
  return h("section", { class: "platzvorschlag" },
    h("h3", {}, "Offene Bildplätze füllen"),
    h("p", { class: "hinweis" }, "Die Bilder, die noch nirgends stehen, der Reihe nach – sortiert nach Dateinamen. Jede Zuordnung lässt sich danach am Bildplatz ändern."),
    h("ul", { class: "zuordnung" }, ...paare.map(([platz, , datei]) => h("li", {}, h("span", {}, platz), h("span", { class: "pfeil", "aria-hidden": "true" }, "←"), h("span", { class: "dateiname" }, datei)))),
    h("button", { type: "button", class: "primaer", onclick: async () => {
      for (const [, bild, datei] of paare) bild.datei = datei;
      geaendert(true);
      navigatorZeichnen();
      editorZeichnen();
      melde(paare.length === 1 ? "1 Bildplatz gefüllt." : `${paare.length} Bildplätze gefüllt.`);
      await danach();
    } }, paare.length === 1 ? "Zuordnen" : `Alle ${paare.length} zuordnen`));
}

function ablage(fertig, werk = Z.werk) {
  const eingabe = h("input", { type: "file", accept: "image/*", multiple: true, hidden: true });
  const text = h("span", {}, "Bilder hierher ziehen oder klicken, um sie vom Rechner zu laden");
  const feldEl = h("div", { class: "ablage", tabindex: 0, role: "button",
    onclick: () => eingabe.click(), onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); eingabe.click(); } } },
  icon("hochladen"), text, eingabe);
  const hochladen = async (dateien) => {
    if (!dateien.length) return;
    const daten = new FormData();
    for (const d of dateien) daten.append("bild", d);
    text.textContent = "Lade hoch …";
    try { await api(`/api/werke/${werk.id}/bilder`, { method: "POST", body: daten }); melde(dateien.length === 1 ? "Bild übernommen." : "Bilder übernommen."); }
    catch (fehler) { melde(fehler.message, true); }
    await fertig();
  };
  eingabe.addEventListener("change", () => hochladen([...eingabe.files]));
  feldEl.addEventListener("dragover", (e) => { e.preventDefault(); feldEl.classList.add("ueber"); });
  feldEl.addEventListener("dragleave", () => feldEl.classList.remove("ueber"));
  feldEl.addEventListener("drop", (e) => { e.preventDefault(); feldEl.classList.remove("ueber"); hochladen([...e.dataTransfer.files]); });
  return feldEl;
}

/* ------------------------------------------------------ Titel & Angaben, Texte */

function angabenZeichnen(ed) {
  const w = Z.werk;
  const umschlagPlatz = h("div", { class: "umschlag-spalte" });
  const umschlagNeu = () => fuelle(umschlagPlatz, umschlag({
    id: w.id, typ: w.typ, titel: w.titel, untertitel: w.untertitel, autor: w.autor, gattung: w.gattung,
    format: w.satz.format, akzent: w.satz.akzentfarbe, titelbild: w.titelbild?.datei || "" }, true));
  umschlagNeu();
  const titelNeu = () => { kopfZeichnen(); umschlagNeu(); };
  const werkart = h("select", { id: `feld-${++feldNummer}`, "data-fokus": "typ" }, ...Object.entries(Z.vorgaben.typen).map(([k, v]) => h("option", { value: k }, v)));
  werkart.value = w.typ;
  werkart.addEventListener("change", () => typWechseln(werkart.value));
  ed.append(
    seitenkopf("Inhalt", "Titel & Angaben", "Was auf Umschlag, Titelseite und im Impressum steht."),
    h("div", { class: "angaben" },
      umschlagPlatz,
      h("div", { class: "stapel" },
        h("div", { class: "feld" }, h("span", { class: "feld-titel" }, h("label", { for: werkart.id }, "Werkart"), erklaerKnopf("werkart")), werkart),
        feld(w, "titel", "Titel", "text", { danach: titelNeu }),
        feld(w, "untertitel", "Untertitel", "text", { danach: umschlagNeu }),
        h("div", { class: "raster" },
          feld(w, "autor", "Autor", "text", { danach: umschlagNeu }),
          feld(w, "gattung", "Gattung", "text", { danach: () => { umschlagNeu(); kopfZeichnen(); navigatorZeichnen(); }, attrs: { placeholder: w.typ === "band" ? "z. B. Roman" : "z. B. Novelle" }, hinweis: "Steht auf der Titelseite unter dem Titel." }),
          feld(w, "jahr", "Jahr"),
          feld(w, "verlag", "Verlag", "text", { attrs: { placeholder: "leer = Selbstverlag" } }),
          feld(w, "reihe", "Reihe", "text", { hinweis: "Nur wenn das Werk zu einer Buchreihe gehört." }),
          feld(w, "isbn", "ISBN Druckausgabe", "text", { erklaerung: "isbn", attrs: { placeholder: "978-…" } })))),
    abschnitt("titelbild", "Titelbild", "Für Umschlag, E-Book und Lese-Webseite. Ohne Bild setzt Druckreif einen typografischen Umschlag.",
      bildEditor(w, "Titelbild", "titelbild", { titelbild: true, danach: umschlagNeu })),
    w.quelle ? h("p", { class: "hinweis" }, `Quelle: ${w.quelle}`) : null);
}

function texteZeichnen(ed) {
  const w = Z.werk;
  const text = { klasse: "textfeld" };
  ed.append(
    seitenkopf("Inhalt", "Widmung, Vor- & Nachwort", "Texte vor und nach dem Hauptteil. Leer gelassen, erscheinen sie nicht im Buch. Willst du eine eigene Überschrift, schreib sie in die erste Zeile, zum Beispiel „# Danksagung“."),
    feld(w, "widmung", "Widmung", "textarea", { ...text, rows: 3, attrs: { placeholder: "Für …" } }),
    feld(w, "vorbemerkung", "Vorbemerkung / Vorwort", "textarea", { ...text, rows: 8 }),
    feld(w, "nachwort", "Nachwort / Dank", "textarea", { ...text, rows: 8 }));
}

function typWechseln(neu) {
  const w = Z.werk;
  if (neu === w.typ) return;
  const alsEintraege = () => w.teile.map((t) => ({ id: t.id, datum: (t.titel.match(/\b\d{3,4}\b/) || [""])[0],
    zusatz: t.untertitel || "", titel: t.titel, text: t.text, bild: t.bild, hervorheben: false }));
  const alsTeile = () => w.eintraege.map((e) => ({ id: e.id, titel: e.titel, untertitel: e.zusatz || e.datum,
    gruppe: "", text: e.text, bild: e.bild }));
  const hatInhalt = (l) => l.some((x) => (x.text || "").trim() || x.titel);
  // Zwischen Chronik und den anderen Arten wechselt die Liste (Eintraege <-> Kapitel).
  // Was gerade zu sehen ist, wird mitgenommen; eine fruehere Liste nur auf Wunsch.
  if ((neu === "chronik") !== (w.typ === "chronik")) {
    const zielAlt = neu === "chronik" ? w.eintraege : w.teile;
    const art = neu === "chronik" ? "Einträge der Zeitleiste" : "Kapitel";
    const uebernehmen = !hatInhalt(zielAlt) ||
      confirm(`Es gibt aus einem früheren Wechsel noch ${zielAlt.length} ${art}.\n\nOK: die jetzigen Texte als ${art} übernehmen.\nAbbrechen: die früheren ${art} wieder hervorholen.`);
    if (uebernehmen) {
      if (neu === "chronik") w.eintraege = alsEintraege(); else w.teile = alsTeile();
    }
  }
  // Die Gattung folgt der Werkart, solange sie nicht selbst gewählt wurde.
  const gattungen = Z.vorgaben.gattungen || {};
  if ((w.gattung || "") === (gattungen[w.typ] || "")) w.gattung = gattungen[neu] || "";
  w.typ = neu;
  Z.auswahl = liste()[0]?.id || null;
  if (!Z.auswahl && Z.ansicht === "teil") Z.ansicht = "angaben";
  kopfZeichnen(); navigatorZeichnen(); editorZeichnen(); geaendert();
}

/* ---------------------------------------------------------- Gestaltung */

/** Bildhafte Auswahl: jede Option mit Probe, Name und kurzer Angabe. */
function musterWahl(obj, schluessel, eintraege, beschriftung, danach) {
  const name = `muster-${schluessel}-${++feldNummer}`;
  const gruppe = h("div", { class: "muster", role: "radiogroup", "aria-label": beschriftung });
  const markieren = () => $$(".muster-karte", gruppe).forEach((k) => k.classList.toggle("an", k.dataset.wert === String(obj[schluessel])));
  for (const e of eintraege) {
    const eingabe = h("input", { type: "radio", name, value: e.wert, "data-fokus": `${schluessel}=${e.wert}` });
    eingabe.checked = obj[schluessel] === e.wert;
    eingabe.addEventListener("change", () => { obj[schluessel] = e.wert; markieren(); geaendert(); danach?.(); });
    gruppe.append(h("label", { class: "muster-karte", dataset: { wert: e.wert } }, eingabe,
      h("span", { class: "probe", "aria-hidden": "true" }, e.probe), h("b", {}, e.name), e.info ? h("small", {}, e.info) : null));
  }
  markieren();
  return gruppe;
}

const SCHRIFT_GELADEN = new Set();
function schriftProbe(schluessel, datei) {
  const familie = `Probe ${schluessel}`;
  if (!SCHRIFT_GELADEN.has(schluessel) && window.FontFace) {
    SCHRIFT_GELADEN.add(schluessel);
    const f = new FontFace(familie, `url(/statisch/schriften/${datei}-400.ttf)`);
    f.load().then((geladen) => document.fonts.add(geladen)).catch(() => {});
  }
  return h("span", { class: "aa", style: `font-family: "${familie}", var(--f-text)` }, "Aa");
}

const AKZENTE = [["#b4623a", "Kupfer"], ["#1f1e1d", "Tinte"], ["#2d5a3d", "Tannengrün"], ["#2b4a6f", "Nachtblau"], ["#7a2e3a", "Bordeaux"], ["#8a6a2f", "Ocker"]];

function gestaltungZeichnen(ed) {
  const s = Z.werk.satz;
  const v = Z.vorgaben;
  const masse = v.formatmasse || {};
  const formatName = (name) => {
    const klammer = name.match(/^(.*?)\s*\((.*)\)$/);
    if (klammer) return [klammer[1], klammer[2]];
    const mass = name.match(/^(.*?)\s+([\d,.]+\s*×.*)$/);
    return mass ? [mass[1], mass[2]] : [name, ""];
  };
  const schriftInfo = h("p", { class: "hinweis" });
  const schriftInfoNeu = () => { schriftInfo.textContent = v.schriften[s.schrift]?.beschreibung || ""; };
  schriftInfoNeu();

  const farben = h("div", { class: "farben", role: "group", "aria-label": "Akzentfarbe" });
  const farbeWaehler = h("input", { type: "color", "aria-label": "Eigene Akzentfarbe", title: "Eigene Farbe" });
  const farbenNeu = () => {
    farbeWaehler.value = s.akzentfarbe;
    $$(".farbe", farben).forEach((k) => k.setAttribute("aria-pressed", String(k.dataset.farbe === s.akzentfarbe.toLowerCase())));
  };
  const farbeSetzen = (wert) => { s.akzentfarbe = wert.toLowerCase(); farbenNeu(); geaendert(); };
  farben.append(...AKZENTE.map(([wert, name]) => h("button", { type: "button", class: "farbe", dataset: { farbe: wert }, title: name, "aria-label": name,
    style: `background: ${wert}`, onclick: () => farbeSetzen(wert) })), farbeWaehler);
  farbeWaehler.addEventListener("change", () => farbeSetzen(farbeWaehler.value));
  farbenNeu();

  const satzSchalter = [
    ["blocksatz", "Blocksatz", "Gerader rechter Rand", "blocksatz"],
    ["silbentrennung", "Silbentrennung", "Nach deutschen Trennregeln", "silbentrennung"],
    ["mikrotypografie", "Mikrotypografie", "Richtige Anführungszeichen, Striche und Abstände", "mikrotypografie"],
    ["initial", "Initial", "Großer Anfangsbuchstabe am Kapitelanfang", "initial"],
    ["kolumnentitel", "Kolumnentitel", "Kopfzeile mit Werk- und Kapiteltitel", "kolumnentitel"],
    ["seitenzahlen", "Seitenzahlen", null],
    ["titelei", "Titelei", "Titelseiten und Impressum vor dem Text", "titelei"],
    ["inhaltsverzeichnis", "Inhaltsverzeichnis", null],
    ["kapitel_rechts", "Kapitel beginnen rechts", "Wie im klassischen Buchdruck", "kapitel_rechts"],
  ];

  ed.append(...[
    seitenkopf("Gestaltung", "Gestaltung", "Wie das Buch aussieht – für Druck, E-Book und Lese-Webseite zugleich."),
    abschnitt("stil", "Stil", "Der Grundcharakter des Buchs: wie die Titel stehen, ob es Schmuck gibt und wie viel Freiraum bleibt.",
      musterWahl(s, "stil", Object.entries(v.stile).map(([k, text]) => {
        const [name, info] = text.split(" – ");
        const probe = h("span", { class: `stilprobe ${k}` },
          k === "klassisch" ? [h("i", { class: "k" }), h("i", { class: "t" }), h("i", { class: "ini" }), h("i"), h("i"), h("i")]
            : k === "modern" ? [h("i", { class: "k" }), h("i", { class: "t" }), h("i"), h("i"), h("i"), h("i")]
              : [h("i", { class: "t" }), h("i"), h("i"), h("i")]);
        return { wert: k, name, info, probe };
      }), "Stil")),
    abschnitt("format", "Format", "Die Größe des Buchs. Die Proben zeigen die Formate im richtigen Größenverhältnis.",
      musterWahl(s, "format", Object.entries(v.formate).map(([k, text]) => {
        const [name, info] = formatName(text);
        const [b, hoehe] = masse[k] || [120, 190];
        const faktor = 76 / 240;
        return { wert: k, name, info, probe: h("span", { class: "seitchen", style: `width: ${Math.round(b * faktor)}px; height: ${Math.round(hoehe * faktor)}px` }) };
      }), "Buchformat")),
    abschnitt("schrift", "Schrift", "Die Schrift für den Text des Buchs. Jede Probe zeigt die Schrift selbst.",
      musterWahl(s, "schrift", Object.entries(v.schriften).map(([k, x]) => ({ wert: k, name: x.name, probe: schriftProbe(k, x.datei) })), "Schrift", schriftInfoNeu),
      schriftInfo,
      h("div", { class: "raster drei" },
        feld(s, "grad", "Schriftgröße", "number", { einheit: "pt", erklaerung: "schriftgroesse", attrs: { min: 7, max: 16, step: 0.25 } }),
        feld(s, "durchschuss", "Zeilenabstand", "number", { einheit: "×", erklaerung: "zeilenabstand", attrs: { min: 1.1, max: 2, step: 0.02 }, hinweis: "Vielfaches der Schriftgröße" }),
        h("div", { class: "feld" }, h("span", { class: "feld-titel" }, h("span", {}, "Akzentfarbe"), erklaerKnopf("akzentfarbe")), farben,
          h("span", { class: "hinweis" }, "Für Linien, Initial und Jahreszahlen")))),
    abschnitt("satz", "Satz", "Regeln für den Satz und welche Teile das Buch hat.",
      h("div", { class: "schalterliste" }, ...satzSchalter.map(([k, titel, hinweis, erklaerung]) => feld(s, k, titel, "checkbox", { hinweis, erklaerung })))),
    istChronik() ? abschnitt("zeitleiste", "Zeitleiste", "Wie die Einträge der Chronik stehen.",
      wahl(s, "zeitleiste_stil", { kapitel: "Kapitel", linie: "Zeitleiste mit Linie", spalten: "Zeitleiste ohne Linie" },
        { kapitel: "Jeder Eintrag beginnt ein eigenes Kapitel.", linie: "Fortlaufend, Daten an einer senkrechten Linie.", spalten: "Fortlaufend, das Datum steht über jedem Eintrag." },
        () => { const oben = $("#werkbereich").scrollTop; editorZeichnen(); $("#werkbereich").scrollTop = oben; }, null, "", "Darstellung der Zeitleiste"),
      h("div", { class: "schalterliste" },
        feld(s, "zeitleiste_sortieren", "Nach Datum ordnen", "checkbox", { danach: () => { zeitleisteOrdnen(); navigatorZeichnen(); }, hinweis: "Neue Einträge rücken an ihren Platz in der Zeit." }),
        // Die Jahresachse steht ueber Chronik-Kapiteln; in den fortlaufenden Formen gibt es sie nicht.
        s.zeitleiste_stil === "kapitel"
          ? feld(s, "zeitachse", "Jahresachse", "checkbox", { erklaerung: "jahresachse", hinweis: "Über jedem Kapitel die Lage in der Zeit" }) : null)) : null,
    druckAbschnitt(s, v),
    umschlagAbschnitt(v)].filter(Boolean));   // ohne Chronik gibt es keinen Abschnitt Zeitleiste
}

/** Druckdienst, Bindung, Papier: daraus folgen Beschnitt, Farbprofil, Rückenbreite und Strichcode. */
function druckAbschnitt(s, v) {
  const d = Z.werk.druck;
  const dienste = v.druckdienste;
  const neuZeichnen = () => { const oben = $("#werkbereich").scrollTop; editorZeichnen(); $("#werkbereich").scrollTop = oben; };
  const innen = (k) => dienste[k].innen_beschnitt === null ? "Beschnitt wie unten eingestellt" : dienste[k].innen_beschnitt ? `Innenteil mit ${zahlDe(dienste[k].innen_beschnitt)} mm Beschnitt` : "Innenteil ohne Beschnitt";
  const strich = { eigen: "Druckreif setzt den Strichcode", dienst: "den Strichcode setzt der Dienst selbst" };
  const ausfuehrlich = Object.fromEntries(Object.entries(dienste).map(([k, x]) => [k,
    k === "allgemein" ? `Für jede andere Druckerei: ${x.pdfx} mit Farbprofil, Beschnitt und Schnittmarken nach deiner Wahl. Frag deine Druckerei nach Beschnitt und Rückenbreite.`
      : `${x.pdfx} · ${innen(k)} · Umschlag mit ${zahlDe(x.umschlag_beschnitt)} mm Beschnitt · ${strich[x.barcode]}.`]));
  return abschnitt("druck", "Druck", "Für welchen Druckdienst Druckreif die Druckdaten vorbereitet. Beschnitt, Farben, Rückenbreite und Strichcode richten sich danach.",
    wahl(d, "dienst", Object.fromEntries(Object.entries(dienste).map(([k, x]) => [k, x.name])),
      Object.fromEntries(Object.entries(dienste).map(([k, x]) => [k, x.kurz])), neuZeichnen, ausfuehrlich, "", "Druckdienst"),
    h("div", { class: "raster drei" },
      feld(d, "bindung", "Bindung", "select", { optionen: { softcover: "Taschenbuch (Softcover)", hardcover: "Gebunden (Hardcover)" }, vorschau: false, danach: umschlagMasseNeu }),
      feld(d, "papier", "Papier", "select", { optionen: { creme: "Cremeweiß", weiss: "Weiß" }, vorschau: false, danach: umschlagMasseNeu, erklaerung: "papier" }),
      feld(d, "innen", "Innenteil", "select", { optionen: { sw: "Schwarz-Weiß", farbig: "Farbig" }, erklaerung: "innenteil", danach: umschlagMasseNeu })),
    d.dienst === "allgemein" ? h("div", { class: "raster" },
      feld(s, "anschnitt", "Beschnittzugabe", "number", { einheit: "mm", erklaerung: "beschnitt", attrs: { min: 0, max: 5, step: 1 }, hinweis: "Meist 3 mm – frag deine Druckerei." })) : null,
    h("div", { class: "schalterliste" },
      d.dienst === "allgemein" ? feld(s, "schnittmarken", "Schnittmarken", "checkbox", { erklaerung: "schnittmarken", hinweis: "In Druck-PDF und Umschlag" }) : null,
      feld(s, "bildplaetze_zeigen", "Offene Bildplätze zeigen", "checkbox", { erklaerung: "bildplaetze", hinweis: "Im Druck- und Digital-PDF" })),
    h("p", { class: "hinweis" }, d.innen === "sw"
      ? "Die Vorschau zeigt das Buch in Graustufen, so wie es gedruckt wird."
      : "Farben werden für den Druck umgerechnet (Farbprofil FOGRA39, wie im Offset- und Digitaldruck üblich)."));
}

const UM = { masse: null, werk: null };
function zahlDe(x) { return String(Math.round(x * 10) / 10).replace(".", ","); }

/** Fragt die Maße des Umschlags ab - für den Vergleich mit dem Umschlagrechner des Druckdienstes. */
async function umschlagMasseNeu() {
  const ziel = $("#umschlag-masse");
  if (!ziel || !Z.werk) return;
  const werk = Z.werk;
  ziel.textContent = "Maße werden berechnet …";
  try {
    await speichernJetzt();
    const m = await api(`/api/werke/${werk.id}/umschlag`);
    if (Z.werk !== werk || !ziel.isConnected) return;
    fuelle(ziel,
      h("div", { class: "umschlag-zahlen" },
        h("div", {}, h("b", {}, `${zahlDe(m.breite)} × ${zahlDe(m.hoehe)} mm`), h("small", {}, "Umschlag mit Beschnitt")),
        h("div", {}, h("b", {}, `${zahlDe(m.ruecken)} mm`), h("small", {}, m.hardcover ? "Rücken (Hardcover)" : "Buchrücken")),
        h("div", {}, h("b", {}, m.seiten), h("small", {}, "Seiten"))),
      h("p", { class: "hinweis" }, Z.werk.druck.ruecken_mm
        ? `Eigener Wert für den Rücken. Aus Seitenzahl und Papier ergäben sich ${zahlDe(m.ruecken_berechnet)} mm.`
        : "Rücken aus Seitenzahl und Papier berechnet. Vergleiche ihn mit dem Umschlagrechner deines Druckdienstes – er ist maßgeblich."));
  } catch (fehler) {
    if (ziel.isConnected) fuelle(ziel, meldezeile(fehler.message));
  }
}

/** Vorder-, Rückseite und Rücken in einer Datei: Stil, Strichcode, Rücken. */
function umschlagAbschnitt(v) {
  const d = Z.werk.druck;
  const dienst = v.druckdienste[d.dienst];
  const vorgabeBeschnitt = d.bindung === "hardcover" ? dienst.einschlag : dienst.umschlag_beschnitt;
  const barcodeAuto = dienst.barcode === "eigen" ? "Druckreif setzt ihn" : `${dienst.name} setzt ihn, die Fläche bleibt frei`;
  const knopf = h("button", { type: "button", class: "geist", "data-symbol": "vorschau",
    onclick: () => { umfangWaehlen("umschlag"); if (!Z.vorschau) vorschauZeigen(true); } }, h("span", {}, "In der Vorschau ansehen"));
  const bereich = abschnitt("umschlag", "Umschlag", "Vorderseite, Buchrücken und Rückseite in einer Druckdatei. Klappentext, Kurzvita, Preis und ISBN trägst du unter „Veröffentlichung“ ein.",
    wahl(d, "umschlag_stil", v.umschlag_stile,
      { typografisch: "Weißer Grund, Titel in der Buchschrift, das Titelbild gerahmt.", bild: "Das Titelbild füllt die Vorderseite bis zum Rand.", farbe: "Die Akzentfarbe als Fläche, Schrift in Weiß." },
      umschlagVorschauNeu, null, "", "Stil des Umschlags"),
    h("div", { class: "umschlag-masse", id: "umschlag-masse" }),
    h("div", { class: "raster" },
      feld(d, "ruecken_mm", "Rückenbreite", "number", { einheit: "mm", erklaerung: "rueckenbreite", attrs: { min: 0, max: 120, step: 0.1 },
        hinweis: "0 = aus Seitenzahl und Papier. Sonst den Wert aus dem Umschlagrechner eintragen.", vorschau: false, danach: () => { umschlagMasseNeu(); umschlagVorschauNeu(); } }),
      feld(d, "beschnitt_mm", "Beschnitt des Umschlags", "number", { einheit: "mm", erklaerung: "umschlag_beschnitt", attrs: { min: 0, max: 25, step: 0.1 },
        hinweis: `0 = Vorgabe des Druckdienstes (${zahlDe(vorgabeBeschnitt)} mm${d.bindung === "hardcover" ? " Einschlag" : ""}).`, vorschau: false, danach: () => { umschlagMasseNeu(); umschlagVorschauNeu(); } }),
      feld(d, "barcode", "Strichcode (ISBN)", "select", { erklaerung: "strichcode", vorschau: false, danach: umschlagVorschauNeu,
        optionen: { auto: `Wie der Druckdienst (${barcodeAuto})`, eigen: "Druckreif setzt ihn", dienst: "Fläche freihalten", ohne: "Kein Strichcode" } }),
      feld(d, "ruecken_richtung", "Rückenschrift", "select", { erklaerung: "rueckenschrift", vorschau: false, danach: umschlagVorschauNeu,
        optionen: { abwaerts: "Von oben nach unten", aufwaerts: "Von unten nach oben" } })),
    h("div", { class: "schalterliste" },
      feld(d, "preis_zeigen", "Preis auf der Rückseite", "checkbox", { vorschau: false, danach: umschlagVorschauNeu, hinweis: "Der Ladenpreis aus „Veröffentlichung“" }),
      feld(d, "vita_zeigen", "Kurzvita auf der Rückseite", "checkbox", { vorschau: false, danach: umschlagVorschauNeu, hinweis: "Unter dem Klappentext" })),
    h("div", { class: "knopfreihe" }, knopf));
  requestAnimationFrame(umschlagMasseNeu);
  return bereich;
}
function umschlagVorschauNeu() { if (Z.umfang === "umschlag") vorschauPlanen(300); }

/** Umfang der Vorschau: Ausschnitt, ganzes Werk oder Umschlag. */
function umfangWaehlen(umfang) {
  Z.umfang = umfang;
  $$(".vorschau-kopf [data-umfang]").forEach((x) => x.setAttribute("aria-pressed", String(x.dataset.umfang === umfang)));
  vorschauPlanen(0);
}

/* ---------------------------------------------------- Veroeffentlichung */

/** Auswahl als Karten: jede Option mit kurzer Erklaerung, die gewaehlte hervorgehoben. */
function wahl(obj, schluessel, optionen, erklaerungen = {}, danach, ausfuehrlich = null, klasse = "", beschriftung = "") {
  const name = "wahl-" + schluessel + "-" + (++feldNummer);
  const gruppe = h("div", { class: "wahl " + klasse, role: "radiogroup", "aria-label": beschriftung || null });
  const erklaerung = h("p", { class: "wahl-erklaerung" });
  const markieren = () => {
    gruppe.querySelectorAll(".wahl-karte").forEach((k) => k.classList.toggle("an", k.dataset.wert === obj[schluessel]));
    erklaerung.textContent = ausfuehrlich?.[obj[schluessel]] || "";
    erklaerung.hidden = !erklaerung.textContent;
  };
  for (const [wert, text] of Object.entries(optionen)) {
    if (!wert) continue;
    const eingabe = h("input", { type: "radio", name, value: wert, "data-fokus": `${schluessel}=${wert}` });
    eingabe.checked = obj[schluessel] === wert;
    eingabe.addEventListener("change", () => { obj[schluessel] = wert; markieren(); geaendert(); danach?.(); });
    gruppe.append(h("label", { class: "wahl-karte", dataset: { wert } }, eingabe,
      h("strong", {}, text), erklaerungen[wert] ? h("span", {}, erklaerungen[wert]) : null));
  }
  markieren();
  return ausfuehrlich ? h("div", {}, gruppe, erklaerung) : gruppe;
}

/** Herkunft, Rechte und Alternativtext einer Bilddatei - gilt ueberall, wo sie im Werk steht. */
function bildangabe(datei) {
  Z.werk.bilder ||= {};
  return (Z.werk.bilder[datei] ||= { herkunft: "", werkzeug: "", urheber: "", lizenz: "", alttext: "" });
}
/** Unterschrift oder Bildidee einer Bilddatei - dient ohne eigenen Alternativtext als Alternativtext. */
function bildtextFuer(datei) {
  const w = Z.werk;
  for (const b of [w.titelbild, ...liste().map((t) => t.bild)]) {
    if (b?.datei === datei && (b.unterschrift || b.beschreibung)) return b.unterschrift || b.beschreibung;
  }
  for (const t of [w.widmung, w.vorbemerkung, ...liste().map((x) => x.text), w.nachwort]) {
    for (const m of (t || "").matchAll(/^\s*!\[([^\]]*)\]\(([^)\s]+)\)\s*$/gm)) if (m[2] === datei && m[1].trim()) return m[1].trim();
  }
  return "";
}

/** `alle`: die Bilder der Liste - dann laesst sich die Herkunft auf die übrigen ohne Angabe übertragen. */
function herkunftFelder(datei, danach = null, alle = null) {
  const a = bildangabe(datei);
  const v = Z.vorgaben;
  const box = h("div", { class: "herkunft" });
  const ersatz = bildtextFuer(datei);
  const uebrige = () => (alle || []).filter((n) => n !== datei && !(Z.werk.bilder?.[n]?.herkunft));
  const uebertragen = () => {
    const ziele = uebrige();
    if (!ziele.length) { danach?.({ neu: true }); return; }
    for (const n of ziele) {
      const b = bildangabe(n);
      for (const k of ["herkunft", "werkzeug", "urheber", "lizenz"]) b[k] = a[k];
    }
    geaendert(true);
    melde(ziele.length === 1 ? "Herkunft auch für 1 anderes Bild gesetzt." : `Herkunft auch für ${ziele.length} andere Bilder gesetzt.`);
    danach?.({ neu: true });
  };
  const zeichnen = () => {
    const rest = a.herkunft ? uebrige().length : 0;
    fuelle(box,
      h("div", { class: "raster" },
        feld(a, "herkunft", "Herkunft (KI-Kennzeichnung)", "select", { optionen: v.bild_herkunft, klasse: "ganz", erklaerung: "herkunft",
          danach: () => { zeichnen(); $("select", box)?.focus(); danach?.(); }, hinweis: a.herkunft ? v.erklaerungen.bild_herkunft[a.herkunft] || "" : null }),
        a.herkunft.startsWith("ki") ? feld(a, "werkzeug", "KI-Werkzeug", "text", { attrs: { placeholder: "z. B. Stable Diffusion, lokal" } }) : null,
        a.herkunft && a.herkunft !== "ki_generiert" ? feld(a, "urheber", a.herkunft === "fremd" ? "Urheber / Quelle" : "Urheber", "text",
          { attrs: { placeholder: a.herkunft === "fremd" ? "" : "leer = Autor" } }) : null,
        a.herkunft === "fremd" ? feld(a, "lizenz", "Lizenz", "text", { attrs: { placeholder: "z. B. CC BY 4.0, gekauft bei …" } }) : null,
        rest ? h("div", { class: "ganz" }, h("button", { type: "button", class: "knopf klein uebertragen", onclick: uebertragen,
          title: "Herkunft, Werkzeug, Urheber und Lizenz für alle Bilder übernehmen, die noch keine Herkunft haben" },
        icon("kopie"), rest === 1 ? "Auf 1 weiteres Bild übertragen" : `Auf ${rest} weitere Bilder übertragen`)) : null,
        feld(a, "alttext", "Alternativtext", "text", { klasse: "ganz", vorschau: false, erklaerung: "alttext",
          attrs: ersatz ? { placeholder: `leer = „${ersatz}“` } : {},
          hinweis: ersatz ? "Was zeigt das Bild? Bleibt das Feld leer, nimmt Druckreif die Bildbeschreibung." : "Was zeigt das Bild? Für E-Book und Webseite." })));
  };
  zeichnen();
  return box;
}

/** Alle Bilddateien, die im Werk stehen, in Lesereihenfolge. */
function bilderImWerk() {
  const w = Z.werk;
  const namen = [];
  const dazu = (n) => { if (n && !namen.includes(n)) namen.push(n); };
  const ausText = (t) => { for (const m of (t || "").matchAll(/^\s*!\[[^\]]*\]\(([^)\s]+)\)\s*$/gm)) dazu(m[1]); };
  dazu(w.titelbild?.datei);
  [w.widmung, w.vorbemerkung].forEach(ausText);
  for (const t of liste()) { dazu(t.bild?.datei); ausText(t.text); }
  ausText(w.nachwort);
  return namen;
}

function kiStimmig(ki) {
  const r = ki.urheberrecht, t = ki.text;
  if (!t || !r) return "";
  if (t === "ohne" && r !== "eigen") return "„Texte ohne KI“ passt nicht zu einer KI-Nutzung beim Urheberrecht.";
  if (t === "unterstuetzt" && r === "eigen") return "Mit KI-Unterstützung entstanden, beim Urheberrecht aber „ohne KI“ – bitte angleichen.";
  if (t === "unterstuetzt" && r === "generiert") return "Vollständige Generierung beim Urheberrecht, aber nur „KI-Unterstützung“ als Kennzeichnung – das widerspricht sich.";
  if (t === "generiert" && r !== "generiert") return "Vollständig KI-generierte Texte sind nicht urheberrechtlich geschützt – die Urheberrechtsangabe sollte „Vollständige Textgenerierung“ sein.";
  return "";
}

const VER = { timer: null };
function veroeffentlichungZeichnen(ed) {
  const w = Z.werk;
  const a = w.angaben;
  const ki = w.ki;
  const v = Z.vorgaben;
  const s = w.satz;
  const neu = () => { const oben = $("#werkbereich").scrollTop; editorZeichnen(); $("#werkbereich").scrollTop = oben; };

  // --- KI und Urheberrecht
  const vorschau = h("div", { class: "buchzitat", "aria-live": "polite" });
  const stimmig = h("p", { class: "meldezeile" });
  let vorschauNr = 0;
  clearTimeout(VER.timer);
  const hinweisZeigen = async () => {
    if (!vorschau.isConnected && vorschauNr) return;
    const text = kiStimmig(ki);
    fuelle(stimmig, icon("warn"), h("span", {}, text));
    stimmig.hidden = !text;
    abschnittStatus();
    const nr = ++vorschauNr;
    await speichernJetzt();
    const t = await api(`/api/werke/${w.id}/rechtstexte`).catch(() => null);
    if (!t || nr !== vorschauNr || Z.werk !== w) return;
    fuelle(vorschau,
      h("span", { class: "buchzitat-titel" }, "So steht es im Impressum"),
      ...t.vermerk.map((z) => h("p", {}, z)),
      t.ki ? h("p", {}, h("span", { class: "kapitaelchen" }, "Zur Entstehung"), h("br"), t.ki)
        : h("p", { class: "leise" }, "Noch keine Angabe zur KI-Nutzung – dann steht im Buch kein Hinweis zur Entstehung."));
  };
  const spaeter = () => { clearTimeout(VER.timer); VER.timer = setTimeout(hinweisZeigen, 900); };
  const vorschlag = !ki.text || !ki.urheberrecht ? h("div", { class: "vorschlag" }, icon("info"),
    h("span", {}, "Deine übliche Angabe: Texte mit KI-Unterstützung, KI als Hilfsmittel und Inspiration."),
    h("button", { type: "button", class: "klein", "data-fokus": "text=unterstuetzt", onclick: () => { ki.text = "unterstuetzt"; ki.urheberrecht = "beides"; geaendert(); neu(); } }, "Übernehmen")) : null;

  // --- Bilder
  const namen = bilderImWerk().filter((n) => (Z.bilder || []).includes(n));

  ed.append(
    seitenkopf("Veröffentlichung", "Veröffentlichung", "Was neben dem Text in ein Buch gehört – und was Verlag und Handel erwarten."),
    abschnitt("ki", "KI-Kennzeichnung und Urheberrecht", "Wie KI am Text beteiligt war. Daraus entstehen der Hinweis zur Entstehung im Impressum und der Rechtevermerk.",
      vorschlag,
      h("p", { class: "unterkopf" }, "Kennzeichnung der Texte"),
      wahl(ki, "text", v.ki_text, v.kurz.ki_text, hinweisZeigen, v.erklaerungen.ki_text, "liste", "Kennzeichnung der Texte"),
      h("p", { class: "unterkopf" }, "Urheberrecht – wie war die KI beteiligt?"),
      wahl(ki, "urheberrecht", v.urheberrecht, v.kurz.urheberrecht, hinweisZeigen, v.erklaerungen.urheberrecht, "liste", "Urheberrecht – wie war die KI beteiligt?"),
      stimmig,
      feld(ki, "werkzeuge", "Eingesetzte KI-Werkzeuge", "text", { attrs: { placeholder: "z. B. ChatGPT oder Claude" }, danach: spaeter, hinweis: "Erscheinen im Hinweis zur Entstehung." }),
      feld(ki, "erlaeuterung", "Eigene Ergänzung zum Hinweis", "textarea", { rows: 2, danach: spaeter, attrs: { placeholder: "z. B. Jede Szene habe ich selbst neu geschrieben." }, hinweis: "Freiwillig." }),
      vorschau,
      h("details", { class: "quellen aufklapp" }, h("summary", {}, "Rechtsgrundlagen und Quellen"),
        h("p", { class: "hinweis" },
          "Urheber kann nur ein Mensch sein (§ 2 Abs. 2, § 7 UrhG; EuGH C-5/08 Infopaq). Bleibt deine Schöpfung prägend, bist du Urheber – auch wenn KI geholfen hat (OLG Frankfurt a. M., 1.10.2026, 11 U 2/26). " +
          "Bei Zweifeln musst du den Schaffensprozess darlegen können: Entwürfe und Fassungen aufheben. " +
          "Belletristik fällt in der Regel nicht unter die Text-Kennzeichnungspflicht der KI-Verordnung (Art. 50 Abs. 4); tolino media verlangt die Angabe dennoch, BoD bietet Label dafür. Keine Rechtsberatung."),
        h("ul", {}, ...v.quellen.map(([titel, url]) => h("li", {}, h("a", { href: url, target: "_blank", rel: "noopener" }, titel)))))),
    abschnitt("bilder", "Bilder: Herkunft und Kennzeichnung", "Für jedes Bild im Werk: woher es stammt, wer die Rechte hat, was es zeigt.",
      h("p", { class: "unterkopf feld-titel" }, "KI-Bilder kennzeichnen", erklaerKnopf("ki_bilder")),
      wahl(s, "ki_bildmarke", { bild: "Am Bild", nachweis: "Nur im Bildnachweis" },
        { bild: "Eine kleine Marke direkt am Bild.", nachweis: "Ein Vermerk im Bildnachweis des Impressums." }, neu, null, "", "KI-Bilder kennzeichnen"),
      s.ki_bildmarke === "nachweis" && w.typ === "chronik"
        ? meldezeile("In einer Chronik (Sachtext) sollten fotorealistische KI-Bilder realer Orte oder Ereignisse am Bild selbst gekennzeichnet sein.") : null,
      feld(s, "bildnachweis", "Bildnachweis im Impressum", "checkbox", { erklaerung: "bildnachweis", hinweis: "Listet alle Bilder mit Herkunft und Urheber." }),
      namen.length ? h("div", { class: "bildliste" }, ...namen.map((n) => h("div", { class: "bildzeile" },
        h("img", { src: `/api/werke/${w.id}/bilder/${encodeURIComponent(n)}?klein=1`, alt: "", loading: "lazy" }),
        h("div", {}, h("p", { class: "dateiname" }, n), herkunftFelder(n, (o) => { abschnittStatus(); if (o?.neu) neu(); }, namen)))))
        : h("p", { class: "hinweis" }, "Noch keine Bilder im Werk.")),
    abschnitt("impressum", "Impressum und Herstellerangaben",
      "Pflicht im gedruckten Buch (Landespressegesetze) und für den Handel (Produktsicherheitsverordnung GPSR): Name, Postanschrift und eine E-Mail-Adresse. Ein Postfach genügt nicht.",
      h("div", { class: "raster" },
        feld(a, "klarname", "Bürgerlicher Name", "text", { hinweis: "Nur nötig, wenn du unter Pseudonym schreibst." }),
        feld(a, "kontakt", "E-Mail", "email", { hinweis: "Für die Herstellerangabe." }),
        feld(a, "anschrift", "Postanschrift", "textarea", { klasse: "ganz", rows: 2 }),
        feld(a, "auflage", "Auflage", "text", { attrs: { placeholder: "1. Auflage" } }),
        feld(a, "band", "Band in der Reihe"),
        feld(a, "isbn_ebook", "ISBN E-Book", "text", { erklaerung: "isbn", hinweis: "Jede Ausgabe braucht eine eigene." }),
        feld(a, "sprache", "Sprache", "text", { hinweis: "Als Kürzel: de für Deutsch, en für Englisch." }),
        feld(a, "druckerei", "Druck und Bindung", "text", { klasse: "ganz", attrs: { placeholder: "z. B. Books on Demand GmbH, Norderstedt" } }),
        feld(a, "lektorat", "Lektorat", "text", { hinweis: "Wer den Text inhaltlich überarbeitet hat." }),
        feld(a, "korrektorat", "Korrektorat", "text", { hinweis: "Wer Rechtschreibung und Zeichensetzung geprüft hat." }),
        feld(a, "umschlag", "Umschlaggestaltung"),
        feld(a, "satzvermerk", "Buchsatz", "text", { hinweis: "Wer das Buch gestaltet und gesetzt hat." }),
        feld(s, "druckvermerk", "Platz für den Vermerk des Dienstleisters", "select",
          { klasse: "ganz", erklaerung: "druckvermerk", optionen: { "": "kein Platz nötig", unten: "unten freihalten (tolino media)", oben: "oben freihalten (BoD: FSC-Logo)" } }),
        feld(w, "impressum", "Weitere Zeilen im Impressum", "textarea", { klasse: "ganz", rows: 3, hinweis: "Frei, z. B. Danksagungen an Förderer oder Rechte an Zitaten." })),
      h("div", { class: "schalterliste" },
        feld(a, "dnb_hinweis", "Hinweis der Deutschen Nationalbibliothek", "checkbox", { erklaerung: "dnb", hinweis: "Üblich in Büchern mit ISBN." }),
        feld(a, "tdm_vorbehalt", "Text und Data Mining untersagen", "checkbox", { erklaerung: "tdm", hinweis: "Verbietet die automatische Auswertung, etwa zum Training von KI." })),
      h("div", { class: "raster" },
        feld(a, "fiktion", "Hinweis zur Fiktion", "select", { optionen: v.fiktion, danach: neu, klasse: a.fiktion === "eigen" ? "" : "ganz" }),
        a.fiktion === "eigen" ? feld(a, "fiktion_text", "Eigener Hinweis", "textarea", { rows: 2 }) : null)),
    abschnitt("handel", "Für Verlag und Handel", "Erscheint nicht im Buch. Daraus entsteht unter „Exportieren“ das Exposé mit Leseprobe – mit den Angaben, die ein Verlag oder das Verzeichnis lieferbarer Bücher (VLB) erwartet.",
      h("div", { class: "raster" },
        feld(w, "klappentext", "Klappentext", "textarea", { klasse: "ganz", rows: 4, vorschau: false, hinweis: "Für Buchrückseite und Shop." }),
        feld(a, "kurzbeschreibung", "Kurzbeschreibung (Pitch)", "textarea", { klasse: "ganz", rows: 2, vorschau: false, erklaerung: "pitch", hinweis: "Das Buch in zwei, drei Sätzen." }),
        feld(a, "synopsis", "Synopsis", "textarea", { klasse: "ganz", rows: 5, vorschau: false, erklaerung: "synopsis", hinweis: "Der ganze Inhalt, mit Ende." }),
        feld(a, "genre", "Genre", "text", { vorschau: false, attrs: { placeholder: "z. B. Gegenwartsroman, Chronik" } }),
        feld(a, "zielgruppe", "Zielgruppe", "text", { vorschau: false, attrs: { placeholder: "z. B. alle, die gern Familiengeschichten lesen" } }),
        feld(a, "thema", "Thema-Klassifikation", "text", { vorschau: false, erklaerung: "thema", attrs: { placeholder: "z. B. FBA" } }),
        feld(a, "schlagwoerter", "Schlagwörter", "text", { vorschau: false, hinweis: "Mit Komma getrennt." }),
        feld(a, "vita", "Kurzvita", "textarea", { klasse: "ganz", rows: 3, vorschau: false, hinweis: "Ein paar Sätze über dich, in der dritten Person." }),
        feld(a, "vergleichstitel", "Vergleichstitel", "textarea", { klasse: "ganz", rows: 2, vorschau: false, erklaerung: "vergleichstitel" }),
        feld(a, "preis_druck", "Ladenpreis Buch", "text", { vorschau: false, einheit: "€" }),
        feld(a, "preis_ebook", "Ladenpreis E-Book", "text", { vorschau: false, einheit: "€" }),
        feld(a, "erscheinungstermin", "Erscheinungstermin", "text", { vorschau: false, attrs: { placeholder: "z. B. März 2027" } }),
        feld(a, "barrierefreiheit", "Barrierefreiheit des E-Books", "textarea", { klasse: "ganz", rows: 2, vorschau: false, erklaerung: "barrierefreiheit", hinweis: "Eigene Beschreibung, freiwillig." }))));
  hinweisZeigen();
}

/* -------------------------------------------------------------- Vorschau */

/* Es laeuft hoechstens ein Satzauftrag; Aenderungen waehrenddessen setzen danach einmal neu. */
const V = { timer: null, laeuft: false, nochmal: false };
function vorschauPlanen(ms) {
  clearTimeout(V.timer);
  V.timer = setTimeout(vorschauSetzen, ms);
}
function vorschauLeeren() {
  const rahmen = $("#vorschau");
  rahmen.src = "about:blank";
  if (rahmen.dataset.url) { URL.revokeObjectURL(rahmen.dataset.url); delete rahmen.dataset.url; }
  $("#vorschau-info").textContent = "";
}

async function vorschauSetzen() {
  if (!Z.werk || $("#arbeitsplatz").hidden || !Z.vorschau) return;
  if (V.laeuft) { V.nochmal = true; return; }
  V.laeuft = true; V.nochmal = false;
  const werk = Z.werk;
  try {
    await speichernJetzt();
    const umschlag = Z.umfang === "umschlag";
    const nur = Z.umfang === "werk" || umschlag ? "" : Z.ansicht === "teil" && Z.auswahl ? Z.auswahl : "anfang";
    $("#vorschau-info").textContent = "setze …";
    const beginn = performance.now();
    const antwort = await fetch(umschlag ? `/api/werke/${werk.id}/umschlag-vorschau.pdf`
      : `/api/werke/${werk.id}/vorschau.pdf${nur ? `?nur=${encodeURIComponent(nur)}` : ""}`);
    if (antwort.status === 401) { location.href = "/anmelden"; return; }
    if (!antwort.ok) throw new Error((await antwort.json().catch(() => ({}))).fehler || "Satz fehlgeschlagen");
    const blob = await antwort.blob();
    if (Z.werk !== werk) return;
    const rahmen = $("#vorschau");
    const alt = rahmen.dataset.url;
    const url = URL.createObjectURL(blob);
    rahmen.dataset.url = url;
    // Beim Schreiben gleich beim Kapitel oeffnen, nicht bei Titel- und Leerseiten davor.
    const seite = nur && nur !== "anfang" ? antwort.headers.get("X-Kapitelseite") || 1 : 1;
    rahmen.src = `${url}#page=${seite}&view=${umschlag ? "Fit" : "FitH"}&pagemode=none&navpanes=0`;
    if (alt) setTimeout(() => URL.revokeObjectURL(alt), 5000);
    const umfang = umschlag ? "Umschlag mit Hilfslinien" : !nur ? "Ganzes Werk" : nur === "anfang" ? "Titelei und Anfang" : "Dieser Teil";
    $("#vorschau-info").textContent = `${umfang} · gesetzt in ${((performance.now() - beginn) / 1000).toFixed(1).replace(".", ",")} s`;
  } catch (fehler) {
    if (Z.werk === werk) $("#vorschau-info").textContent = fehler.message;
  } finally {
    V.laeuft = false;
    if (V.nochmal) vorschauPlanen(0);
  }
}

function vorschauZeigen(an, merkenAuch = true) {
  Z.vorschau = an;
  $("#arbeitsplatz").classList.toggle("ohne-vorschau", !an);
  const k = $("#knopf-vorschau-zeigen");
  k.setAttribute("aria-pressed", String(an));
  if (merkenAuch) merken("vorschau", an ? "an" : "aus");
  if (an) {
    vorschauPlanen(0);
    requestAnimationFrame(() => $("#vorschau-griff").setAttribute("aria-valuenow", String($("#vorschau-spalte").getBoundingClientRect().width | 0)));
  }
}

/** Die Vorschau laesst sich breiter oder schmaler ziehen; die Breite bleibt gemerkt. */
function spaltengriffVorbereiten() {
  const griff = $("#vorschau-griff"), platz = $("#arbeitsplatz");
  // Die Grenzen haelt auch das CSS (minmax): eine gemerkte Breite passt sich kleineren Fenstern an.
  const setzen = (breite) => {
    const gesamt = platz.getBoundingClientRect().width;
    const nav = $("#navigator").getBoundingClientRect().width;
    const hoechstens = Math.max(320, Math.round(gesamt - nav - 340));
    const b = Math.round(Math.max(320, Math.min(breite, hoechstens)));
    platz.style.setProperty("--vorschau-b", `${b}px`);
    griff.setAttribute("aria-valuemax", String(hoechstens));
    griff.setAttribute("aria-valuenow", String(b));
    return b;
  };
  griff.setAttribute("aria-valuemin", "320");
  const alt = Number(gemerkt("vorschaubreite"));
  if (alt > 0) platz.style.setProperty("--vorschau-b", `${alt}px`);
  griff.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    griff.setPointerCapture(e.pointerId);
    griff.classList.add("zieht"); platz.classList.add("zieht");
    const rechts = platz.getBoundingClientRect().right;
    const bewegen = (m) => setzen(rechts - m.clientX);
    const los = () => {
      griff.classList.remove("zieht"); platz.classList.remove("zieht");
      griff.removeEventListener("pointermove", bewegen); griff.removeEventListener("pointerup", los); griff.removeEventListener("pointercancel", los);
      merken("vorschaubreite", String($("#vorschau-spalte").getBoundingClientRect().width | 0));
    };
    griff.addEventListener("pointermove", bewegen);
    griff.addEventListener("pointerup", los);
    griff.addEventListener("pointercancel", los);
  });
  griff.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const jetzt = $("#vorschau-spalte").getBoundingClientRect().width;
    merken("vorschaubreite", String(setzen(jetzt + (e.key === "ArrowLeft" ? 32 : -32))));
  });
}

/* --------------------------------------------------------- Seitenfenster */

let fokusVorher = null, fokusVorherMerk = null;
function oeffneSeitenfenster(titel, inhalt) {
  if ($("#seitenfenster").hidden) { fokusVorher = document.activeElement; fokusVorherMerk = fokusMerken(); }
  // In schmalen Fenstern liegt die Vorschau als Ebene über dem Inhalt - nie zwei Ebenen übereinander.
  if (Z.vorschau && getComputedStyle($("#vorschau-spalte")).position === "fixed") vorschauZeigen(false, false);
  $("#seitenfenster-titel").textContent = titel;
  $("#seitenfenster-inhalt").replaceChildren(inhalt);
  $("#seitenfenster").hidden = false;
  $("#seitenfenster-zu").focus();
}
function schliesseSeitenfenster() {
  const fenster = $("#seitenfenster");
  if (fenster.hidden) return;
  const zurueck = fenster.contains(document.activeElement) || document.activeElement === document.body;
  fenster.hidden = true;
  if (zurueck) {   // Fokus dorthin zurueck, wo er herkam
    if (fokusVorher?.isConnected) fokusVorher.focus(); else fokusSetzen(fokusVorherMerk);
  }
  fokusVorher = fokusVorherMerk = null;
}

/* -------------------------------------------------------------- Menues */

/* Hoechstens ein Menue ist offen; Klick daneben, Esc oder Tab schliesst es. */
let offenesMenue = null;
function menueVerbinden(knopf, liste) {
  const zu = (fokus = false) => {
    liste.hidden = true; knopf.setAttribute("aria-expanded", "false");
    if (offenesMenue?.liste === liste) offenesMenue = null;
    if (fokus) knopf.focus();
  };
  const auf = () => {
    offenesMenue?.zu();
    menueSchliessen();
    liste.hidden = false; knopf.setAttribute("aria-expanded", "true");
    offenesMenue = { liste, zu };
    $("button", liste)?.focus();
  };
  knopf.addEventListener("click", (e) => { e.preventDefault(); e.stopPropagation(); if (liste.hidden) auf(); else zu(); });
  liste.addEventListener("click", (e) => { e.stopPropagation(); if (e.target.closest("button")) zu(); });
  liste.addEventListener("keydown", (e) => {
    const knoepfe = $$("button", liste), i = knoepfe.indexOf(document.activeElement);
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); knoepfe[(i + (e.key === "ArrowDown" ? 1 : knoepfe.length - 1)) % knoepfe.length].focus();
    } else if (e.key === "Escape") { e.stopPropagation(); zu(true); }
    else if (e.key === "Tab") zu();
  });
}
document.addEventListener("click", () => offenesMenue?.zu());

/* -------------------------------------------------------------- Programm: Aktualisierung im Hintergrund */

async function programmNachsehen() {
  try { standZeigen(await api("/api/programm/pruefen", { method: "POST" })); }
  catch { /* still - ohne Netz arbeitet Druckreif mit dem vorhandenen Stand */ }
}

async function warteAufNeustart(alterStand) {
  for (let i = 0; i < 120; i++) {
    await new Promise((r) => setTimeout(r, 2000));
    try {
      const g = await (await fetch("/gesund", { cache: "no-store" })).json();
      if (g.stand && g.stand !== alterStand) { location.reload(); return; }
    } catch { /* Druckreif startet gerade neu */ }
  }
}

/* -------------------------------------------------------------- Pruefung */

/* Zwei Reiter: die Druckprüfung (Satz, Bilder, Angaben) und Rechtschreibung
   und Grammatik. Der zuletzt gewählte bleibt beim nächsten Öffnen. */
async function pruefen(reiter = Z.pruefReiter || "druck") {
  Z.pruefReiter = reiter;
  const inhalt = h("div", { class: "stapel" });
  const knopf = (art, text) => h("button", { type: "button", role: "tab", "aria-selected": String(reiter === art), "aria-pressed": String(reiter === art),
    "data-fokus": `reiter:${art}`, onclick: () => { if (reiter !== art) pruefen(art).then(() => $(`#seitenfenster [data-fokus="reiter:${art}"]`)?.focus()); } }, text);
  oeffneSeitenfenster("Prüfen", h("div", { class: "stapel" },
    h("div", { class: "segment klein pruef-reiter", role: "tablist", "aria-label": "Art der Prüfung" }, knopf("druck", "Druck und Angaben"), knopf("sprache", "Rechtschreibung")),
    inhalt));
  if (reiter === "sprache") return sprachReiter(inhalt);
  fuelle(inhalt, h("p", { class: "leise" }, "Setze das ganze Werk und prüfe …"));
  await speichernJetzt();
  const werk = Z.werk;
  try {
    const p = await api(`/api/werke/${werk.id}/pruefung`);
    if (Z.werk !== werk || !inhalt.isConnected) return;
    Z.befunde = p;
    const u = p.umfang;
    const zahl = $("#pruefzahl");
    const offen = p.zaehler.fehler + p.zaehler.warnung;
    zahl.hidden = !offen;
    zahl.textContent = offen;
    zahl.classList.toggle("nur-warn", !p.zaehler.fehler);
    zahl.classList.remove("veraltet"); zahl.title = "";
    const springen = (m) => {
      if (m.id) waehle("teil", m.id);
      else if (m.art === "veroeffentlichung" || m.art === "gestaltung") { waehle(m.art); if (m.abschnitt) springeZu(m.abschnitt); }
      else if (m.ort === "Titelbild" || m.ort === "Werk") waehle("angaben");
    };
    const gruppe = (stufe, titel) => {
      const ms = p.meldungen.filter((m) => m.stufe === stufe);
      return ms.length ? h("div", { class: "befundgruppe" }, h("h3", {}, `${titel} (${ms.length})`),
        ...ms.map((m) => h("button", { type: "button", class: `befund ${m.stufe}`, onclick: () => springen(m) }, h("span", {}, m.text),
          h("small", {}, m.abschnitt ? `${m.ort} › ${Object.fromEntries(abschnitte(m.art === "gestaltung" ? "gestaltung" : "veroeffentlichung"))[m.abschnitt] || m.abschnitt}` : m.ort)))) : null;
    };
    const stand = p.zaehler.fehler ? ["fehler", "warn", `${p.zaehler.fehler} Fehler vor dem Druck beheben`]
      : p.zaehler.warnung ? ["offen", "warn", `${p.zaehler.warnung} ${p.zaehler.warnung === 1 ? "Punkt" : "Punkte"} prüfen`]
        : ["", "haken", "Keine Auffälligkeiten – das Werk ist druckreif."];
    fuelle(inhalt,
      h("div", { class: `pruefstand ${stand[0]}` }, icon(stand[1]), h("span", {}, stand[2])),
      h("div", { class: "umfang" },
        h("div", {}, h("b", {}, u.seiten ?? "–"), h("small", {}, "Seiten")),
        h("div", {}, h("b", {}, u.woerter.toLocaleString("de-DE")), h("small", {}, "Wörter")),
        h("div", {}, h("b", {}, `${u.lesezeit_min} min`), h("small", {}, "Lesezeit"))),
      u.umschlag ? h("p", { class: "hinweis" }, `Umschlag für ${u.umschlag.dienst}: ${zahlDe(u.umschlag.breite)} × ${zahlDe(u.umschlag.hoehe)} mm, `
        + `Buchrücken ${zahlDe(u.umschlag.ruecken)} mm${u.umschlag.eigener_ruecken ? " (eigener Wert)" : ""}.`) : null,
      gruppe("fehler", "Fehler"), gruppe("warnung", "Warnungen"), gruppe("hinweis", "Hinweise"));
  } catch (fehler) {
    fuelle(inhalt, meldezeile(fehler.message));
  }
}

/* -------------------------------------------------------------- Rechtschreibung und Grammatik */

/* Geprüft wird, was im Buch steht: Titel, Texte, Bildunterschriften,
   Klappentext und Exposé. Die Oberfläche schickt den aktuellen Text (auch
   ungespeicherten) in Portionen an /api/sprache/pruefen und zeigt die
   Befunde, sobald sie da sind. Ein Vorschlag ersetzt die Stelle so, dass
   Strg+Z ihn zurücknimmt. */
const SPR = { werk: null, befunde: [], laeuft: false, fertig: 0, gesamt: 0, art: "alle", stand: null, lauf: 0, fehler: "" };

function sprachFelder() {
  const w = Z.werk, a = w.angaben, info = werkInfo(w), felder = [];
  const dazu = (obj, feld, ort, ansicht, extra = {}) => {
    if (!obj || typeof obj[feld] !== "string" || !/\p{L}/u.test(obj[feld])) return;
    felder.push({ schluessel: `${extra.kennung || ansicht}:${extra.unter || ""}${feld}`, obj, feld, ort, ansicht, ...extra });
  };
  dazu(w, "titel", "Titel", "angaben");
  dazu(w, "untertitel", "Untertitel", "angaben");
  dazu(w, "widmung", "Widmung", "texte");
  dazu(w, "vorbemerkung", "Vorbemerkung", "texte");
  liste().forEach((t, i) => {
    const name = `${info.teil} ${i + 1}` + (t.titel ? ` · ${t.titel}` : "");
    const ziel = { kennung: t.id };
    if (istChronik()) dazu(t, "zusatz", `${name} · Zusatz`, "teil", ziel);
    dazu(t, "titel", `${name} · Titel`, "teil", ziel);
    dazu(t, "untertitel", `${name} · Untertitel`, "teil", ziel);
    if (t.bild) dazu(t.bild, "unterschrift", `${name} · Bildunterschrift`, "teil", { ...ziel, unter: "bild." });
    dazu(t, "text", name, "teil", { ...ziel, fokus: "fliesstext" });
  });
  dazu(w, "nachwort", "Nachwort", "texte");
  dazu(w, "impressum", "Impressum", "veroeffentlichung", { abschnitt: "impressum" });
  if (a.fiktion === "eigen") dazu(a, "fiktion_text", "Hinweis zur Fiktion", "veroeffentlichung", { abschnitt: "impressum" });
  dazu(w, "klappentext", "Klappentext", "veroeffentlichung", { abschnitt: "handel" });
  dazu(a, "kurzbeschreibung", "Kurzbeschreibung", "veroeffentlichung", { abschnitt: "handel" });
  dazu(a, "synopsis", "Synopsis", "veroeffentlichung", { abschnitt: "handel" });
  dazu(a, "vita", "Kurzvita", "veroeffentlichung", { abschnitt: "handel" });
  return felder;
}

/** Das Eingabefeld eines Textes, wenn es gerade zu sehen ist. */
function sichtbaresFeld(f) {
  if (Z.ansicht !== f.ansicht || (f.kennung && Z.auswahl !== f.kennung)) return null;
  if (f.fokus === "fliesstext") return $("#editor textarea.fliesstext");
  if (f.unter === "bild.") return $('#editor .bild-unten [data-fokus="unterschrift"]');
  return $(`#editor [data-fokus="${f.feld}"]`);
}

/** Wo die Stelle jetzt steht - der Text kann sich seit der Prüfung geändert haben. */
function befundStelle(b) {
  const text = b.f.obj[b.f.feld] || "";
  if (text.slice(b.offset, b.offset + b.laenge) === b.wort) return b.offset;
  const muster = b.vor + b.wort + b.nach, i = text.indexOf(muster);
  if (i < 0 || text.indexOf(muster, i + 1) >= 0) return -1;
  return i + b.vor.length;
}

function caretHoehe(el, pos) {
  const stil = getComputedStyle(el), spiegel = h("div");
  for (const k of ["boxSizing", "width", "paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "borderTopWidth", "borderRightWidth",
    "borderBottomWidth", "borderLeftWidth", "fontFamily", "fontSize", "fontWeight", "fontStyle", "letterSpacing", "lineHeight", "wordSpacing",
    "textIndent", "tabSize", "fontFeatureSettings", "fontKerning", "fontVariantLigatures"]) spiegel.style[k] = stil[k];
  Object.assign(spiegel.style, { position: "absolute", visibility: "hidden", whiteSpace: "pre-wrap", overflowWrap: "break-word", top: "0", left: "-9999px", borderStyle: "solid" });
  spiegel.textContent = el.value.slice(0, pos);
  const marke = h("span", {}, el.value.slice(pos, pos + 1) || ".");
  spiegel.append(marke);
  document.body.append(spiegel);
  const y = marke.offsetTop;
  spiegel.remove();
  return y;
}

async function zurTextstelle(b) {
  const f = b.f;
  if (f.ansicht === "teil") { if (Z.ansicht !== "teil" || Z.auswahl !== f.kennung) waehle("teil", f.kennung); }
  else if (Z.ansicht !== f.ansicht) waehle(f.ansicht);
  if (f.abschnitt) springeZu(f.abschnitt);
  const el = sichtbaresFeld(f);
  const start = befundStelle(b);
  if (!el) return;
  if (start < 0) { el.focus(); melde("Die Stelle hat sich inzwischen geändert – bitte neu prüfen.", true); return; }
  el.focus({ preventScroll: true });
  el.setSelectionRange(start, start + b.laenge);
  if (el.tagName !== "TEXTAREA") { el.scrollIntoView({ block: "center", behavior: "instant" }); return; }
  const y = caretHoehe(el, start);
  if (el.scrollHeight > el.clientHeight + 2 && getComputedStyle(el).overflowY !== "hidden") el.scrollTop = Math.max(0, y - el.clientHeight / 3);
  else {
    const bereich = $("#werkbereich"), oben = el.getBoundingClientRect().top - bereich.getBoundingClientRect().top + bereich.scrollTop;
    bereich.scrollTo({ top: Math.max(0, oben + y - bereich.clientHeight / 3), behavior: "instant" });
  }
}

function befundEntfernen(b) {
  SPR.befunde = SPR.befunde.filter((x) => x !== b);
  sprachListeZeichnen();
}

function befundAnwenden(b, vorschlag) {
  const f = b.f, start = befundStelle(b);
  if (start < 0) { melde("Die Stelle hat sich inzwischen geändert – bitte neu prüfen.", true); return; }
  const el = sichtbaresFeld(f);
  if (el) textEinsetzen(el, vorschlag, start, start + b.laenge);   // Strg+Z nimmt es zurück
  else {
    const text = f.obj[f.feld];
    f.obj[f.feld] = text.slice(0, start) + vorschlag + text.slice(start + b.laenge);
    geaendert();
    if (f.ansicht === "teil" || f.feld === "titel") navigatorZeichnen();
  }
  // Was dahinter steht, rückt um den Unterschied; was sich überschneidet, ist erledigt.
  const ende = start + b.laenge, delta = vorschlag.length - b.laenge;
  SPR.befunde = SPR.befunde.filter((x) => x === b || x.f.schluessel !== f.schluessel || x.offset >= ende || x.offset + x.laenge <= start);
  for (const x of SPR.befunde) if (x !== b && x.f.schluessel === f.schluessel && x.offset >= ende) x.offset += delta;
  befundEntfernen(b);
}

function befundIgnorieren(b) {
  const liste = Z.werk.sprachpruefung.ignoriert;
  if (!liste.includes(b.kennung)) liste.push(b.kennung);
  geaendert(false);
  befundEntfernen(b);
}

async function insWoerterbuch(b) {
  const wort = b.wort.replace(/^[\s.,;:!?"'„“‚‘»«()[\]]+|[\s.,;:!?"'„“‚‘»«()[\]]+$/g, "");
  try {
    await api("/api/woerterbuch", { method: "POST", body: { dazu: [wort] } });
    SPR.befunde = SPR.befunde.filter((x) => !(x.art === "rechtschreibung" && x.wort.toLowerCase().includes(wort.toLowerCase())));
    sprachListeZeichnen();
    melde(`„${wort}“ steht jetzt im Wörterbuch.`);
  } catch (fehler) { melde(fehler.message, true); }
}

/* Umgebung eines Befunds: höchstens etwa 40 Zeichen, an Wortgrenzen gekürzt. */
const kontextVor = (t) => t.length <= 40 ? t : "… " + t.slice(-40).replace(/^\S*\s+/, "");
const kontextNach = (t) => t.length <= 40 ? t : t.slice(0, 40).replace(/\s+\S*$/, "") + " …";

function sprachBefundKarte(b) {
  const arten = SPR.stand?.arten || {};
  const sichtbar = (s) => s.replace(/\u00a0/g, "\u2423").replace(/\u202f/g, "\u2423") || "(entfernen)";
  const vorschlaege = b.vorschlaege.slice(0, 4).map((v) => h("button", { type: "button", class: "klein vorschlag", title: `Durch „${v}“ ersetzen`,
    onclick: () => befundAnwenden(b, v) }, sichtbar(v)));
  return h("article", { class: `sprachbefund ${b.art}` },
    h("div", { class: "sprachbefund-kopf" }, h("span", { class: `chip art-${b.art}` }, arten[b.art] || b.art), h("small", {}, b.f.ort)),
    h("button", { type: "button", class: "sprachbefund-stelle", title: "Zur Stelle im Text", onclick: () => zurTextstelle(b) },
      kontextVor(b.vor), h("mark", {}, b.wort), kontextNach(b.nach)),
    h("p", { class: "sprachbefund-meldung" }, b.meldung),
    h("div", { class: "knopfreihe" }, ...vorschlaege,
      h("span", { class: "abstandhalter" }),
      b.art === "rechtschreibung" ? h("button", { type: "button", class: "klein geist", title: "Dieses Wort künftig in allen Werken als richtig ansehen", onclick: () => insWoerterbuch(b) }, "Ins Wörterbuch") : null,
      h("button", { type: "button", class: "klein geist", title: "Diese Stelle in diesem Werk nicht mehr melden", onclick: () => befundIgnorieren(b) }, "Ignorieren")));
}

function sprachListeZeichnen() {
  const ort = $("#sprachliste");
  if (!ort) return;
  const alle = SPR.befunde, arten = SPR.stand?.arten || {};
  const zahl = (art) => alle.filter((b) => art === "alle" || b.art === art).length;
  if (SPR.art !== "alle" && !zahl(SPR.art)) SPR.art = "alle";
  const sichtbar = alle.filter((b) => SPR.art === "alle" || b.art === SPR.art);
  const fertig = !SPR.laeuft && SPR.gesamt && SPR.fertig >= SPR.gesamt;
  const knopf = $("#sprachknopf");
  if (knopf) {
    knopf.disabled = SPR.laeuft;
    fuelle(knopf, icon("rechtschreibung"), SPR.laeuft ? "Prüft …" : SPR.gesamt ? "Erneut prüfen" : "Text prüfen");
  }
  const kopf = SPR.laeuft
    ? h("div", { class: "pruefstand laeuft" }, h("span", {}, `Prüfe ${SPR.fertig} von ${SPR.gesamt} Texten …`),
      h("progress", { max: SPR.gesamt || 1, value: SPR.fertig }))
    : SPR.fehler ? meldezeile(SPR.fehler)
      : fertig ? (alle.length ? h("div", { class: "pruefstand offen" }, icon("warn"), h("span", {}, `${alle.length} ${alle.length === 1 ? "Stelle" : "Stellen"} ansehen`))
        : h("div", { class: "pruefstand" }, icon("haken"), h("span", {}, "Keine Auffälligkeiten in Rechtschreibung und Grammatik.")))
        : null;
  const filter = alle.length > 1 ? h("div", { class: "filterreihe", role: "group", "aria-label": "Nach Art filtern" },
    ...["alle", ...Object.keys(arten)].filter((art) => art === "alle" || zahl(art)).map((art) =>
      h("button", { type: "button", class: "filter", "aria-pressed": String(SPR.art === art), onclick: () => { SPR.art = art; sprachListeZeichnen(); } },
        art === "alle" ? "Alle" : arten[art], h("span", { class: "zahl" }, zahl(art))))) : null;
  fuelle(ort, kopf, filter, ...sichtbar.map(sprachBefundKarte));
}

async function sprachpruefungStarten(streng) {
  if (SPR.laeuft) return;
  const werk = Z.werk, lauf = ++SPR.lauf;
  const felder = sprachFelder();
  Object.assign(SPR, { werk: werk.id, befunde: [], laeuft: true, fertig: 0, gesamt: felder.length, fehler: "", art: "alle" });
  sprachListeZeichnen();
  // Portionen von höchstens ~20 000 Zeichen: Fortschritt sichtbar, keine Anfrage zu lang.
  const portionen = [];
  let portion = [], laenge = 0;
  for (const f of felder) {
    const text = f.obj[f.feld];
    if (portion.length && laenge + text.length > 20000) { portionen.push(portion); portion = []; laenge = 0; }
    portion.push({ f, text }); laenge += text.length;
  }
  if (portion.length) portionen.push(portion);
  const ignoriert = new Set(werk.sprachpruefung.ignoriert);
  try {
    for (const p of portionen) {
      const antwort = await api("/api/sprache/pruefen", { method: "POST", body: {
        sprache: werk.angaben.sprache || "de", streng, typografie: werk.satz.mikrotypografie !== false,
        texte: p.map((x) => ({ schluessel: x.f.schluessel, text: x.text })) } });
      if (lauf !== SPR.lauf || Z.werk !== werk) return;
      for (const x of p) {
        // Zwischendurch geändert? Dann gelten die Befunde dieses Textes nicht mehr sicher - befundStelle sucht sie neu.
        for (const b of antwort.ergebnisse[x.f.schluessel] || []) if (!ignoriert.has(b.kennung)) SPR.befunde.push({ ...b, f: x.f });
      }
      SPR.fertig += p.length;
      sprachListeZeichnen();
    }
  } catch (fehler) {
    if (lauf === SPR.lauf) SPR.fehler = fehler.message;
  } finally {
    if (lauf === SPR.lauf) { SPR.laeuft = false; sprachListeZeichnen(); }
  }
}

async function sprachReiter(inhalt) {
  let stand;
  try { stand = SPR.stand = await api("/api/sprache"); }
  catch (fehler) { fuelle(inhalt, meldezeile(fehler.message)); return; }
  if (!inhalt.isConnected) return;
  if (!stand.paket) {
    fuelle(inhalt,
      h("p", {}, "Rechtschreibung, Grammatik und Zeichensetzung prüft Druckreif mit dem Sprachpaket – auf diesem Rechner, ohne Internet und ohne KI."),
      h("p", { class: "hinweis" }, stand.kann_laden ? "Das Sprachpaket lädst du einmal unter Einstellungen › Rechtschreibung."
        : "Das Sprachpaket wird an dem Rechner geladen, auf dem Druckreif läuft (Einstellungen › Rechtschreibung)."),
      stand.kann_laden ? h("div", { class: "knopfreihe" }, h("a", { class: "knopf primaer", href: "#einstellungen/rechtschreibung", onclick: schliesseSeitenfenster }, "Zu den Einstellungen")) : null);
    return;
  }
  if (SPR.werk !== Z.werk.id) Object.assign(SPR, { werk: Z.werk.id, befunde: [], fertig: 0, gesamt: 0, fehler: "", laeuft: false, lauf: SPR.lauf + 1 });
  const streng = feld({ streng: gemerkt("streng") === "an" }, "streng", "Streng prüfen", "checkbox", { erklaerung: "streng", vorschau: false,
    danach: () => merken("streng", $("input", streng).checked ? "an" : "aus") });
  const knopf = h("button", { type: "button", class: "primaer", id: "sprachknopf", "data-fokus": "sprachknopf", onclick: () => sprachpruefungStarten($("input", streng).checked) });
  fuelle(inhalt,
    h("p", { class: "hinweis" }, "Prüft Titel, Texte, Bildunterschriften, Impressum, Klappentext und Exposé. Was Druckreif beim Setzen ohnehin richtet – Anführungszeichen, Striche, Leerzeichen –, bleibt außen vor."),
    h("div", { class: "knopfreihe sprachsteuerung" }, knopf, streng),
    h("div", { class: "stapel", id: "sprachliste", "aria-live": "polite" }));
  sprachListeZeichnen();
}

/* Einstellungen › Rechtschreibung */
async function rechtschreibungSeite(seite, nr) {
  const [stand, wb] = await Promise.all([api("/api/sprache"), api("/api/woerterbuch")]);
  if (nr !== NAV.nr) return;
  const neu = () => { if (nr === NAV.nr) rechtschreibungSeite(seite, nr).catch((f) => melde(f.message, true)); };
  const p = stand.paket, laden = stand.laden || {};
  const groesse = (b) => `${Math.round(b / 1048576)} MB`;
  let paketZeile;
  if (laden.laeuft) {
    const prozent = laden.gesamt ? Math.round(100 * laden.geladen / laden.gesamt) : 0;
    paketZeile = einstZeile("Sprachpaket wird geladen", laden.gesamt ? `${groesse(laden.geladen)} von ${groesse(laden.gesamt)}` : "Verbindung zu GitHub …",
      null, h("progress", { max: 100, value: prozent, class: "einst-fortschritt" }));
    setTimeout(neu, 1000);
  } else {
    const ladeKnopf = stand.kann_laden ? h("button", { type: "button", class: p ? "klein" : "primaer klein",
      onclick: async () => {
        try { await api("/api/programm/sprachpaket", { method: "POST", body: { aktion: "laden" } }); neu(); }
        catch (fehler) { melde(fehler.message, true); }
      } }, icon(p ? "aktualisieren" : "hochladen"), p ? "Neu laden" : "Laden") : null;
    paketZeile = einstZeile("Sprachpaket",
      p ? `LanguageTool ${p.languagetool} mit Deutsch und Englisch ist installiert.`
        : stand.kann_laden ? "Noch nicht installiert. Druckreif lädt es einmal von GitHub (rund 150 MB)."
          : "Noch nicht installiert. Das Sprachpaket wird an dem Rechner geladen, auf dem Druckreif läuft.",
      ladeKnopf, p ? h("p", { class: "einst-wert" }, h("span", { class: "chip gut" }, "bereit"),
        stand.dienst.zustand === "bereit" ? h("span", { class: "chip" }, "läuft gerade") : null) : null);
  }
  const wortId = `feld-${++feldNummer}`;
  const wortfeld = h("input", { type: "text", id: wortId, autocomplete: "off", spellcheck: false, placeholder: "z. B. Lindwerder", "data-fokus": "einst:wort" });
  const hinzu = h("button", { type: "button", class: "klein", disabled: true, onclick: async () => {
    try { await api("/api/woerterbuch", { method: "POST", body: { dazu: [wortfeld.value.trim()] } }); neu(); }
    catch (fehler) { melde(fehler.message, true); }
  } }, icon("plus"), "Hinzufügen");
  wortfeld.addEventListener("input", () => { hinzu.disabled = !wortfeld.value.trim(); });
  wortfeld.addEventListener("keydown", (e) => { if (e.key === "Enter" && !hinzu.disabled) hinzu.click(); });
  const weg = async (wort) => {
    try { await api("/api/woerterbuch", { method: "POST", body: { weg: [wort] } }); neu(); }
    catch (fehler) { melde(fehler.message, true); }
  };
  fuelle(seite,
    einstKopf("Rechtschreibung", "Druckreif prüft Rechtschreibung, Grammatik und Zeichensetzung mit LanguageTool – einem Prüfprogramm aus Wörterbüchern und Regeln, ohne KI. Es läuft auf diesem Rechner; deine Texte verlassen ihn nicht."),
    einstGruppe(
      paketZeile,
      laden.fehler ? h("div", { class: "einst-zeile" }, meldezeile(laden.fehler)) : null,
      stand.dienst.fehler ? h("div", { class: "einst-zeile" }, meldezeile(stand.dienst.fehler)) : null,
      einstZeile("Arbeitsspeicher", `Während der Prüfung belegt LanguageTool bis zu etwa ${stand.speicher_mb} MB. Nach zehn Minuten ohne Prüfung gibt Druckreif den Speicher wieder frei.`),
      p && stand.kann_laden ? einstZeile("Sprachpaket entfernen", "Gibt den Platz auf der Festplatte frei. Dein Wörterbuch bleibt.",
        h("button", { type: "button", class: "klein gefahr", onclick: async () => {
          if (!confirm("Sprachpaket entfernen? Die Rechtschreibprüfung ist danach nicht mehr verfügbar.")) return;
          try { await api("/api/programm/sprachpaket", { method: "POST", body: { aktion: "entfernen" } }); melde("Sprachpaket entfernt."); neu(); }
          catch (fehler) { melde(fehler.message, true); }
        } }, icon("loeschen"), "Entfernen")) : null),
    h("h3", { class: "einst-zwischentitel" }, "Mein Wörterbuch"),
    einstGruppe(
      einstZeile("Eigene Wörter", "Namen, Orte und Begriffe, die die Prüfung nicht kennt. Sie gelten in allen Werken. Am schnellsten kommen sie mit „Ins Wörterbuch“ direkt aus einem Befund hierher.",
        null, h("div", { class: "eingabezeile" }, h("label", { class: "unsichtbar", for: wortId }, "Wort"), wortfeld, hinzu)),
      h("div", { class: "einst-zeile" }, wb.woerter.length
        ? h("ul", { class: "wortliste", "aria-label": "Wörter im Wörterbuch" }, ...wb.woerter.map((w) => h("li", {}, h("span", {}, w),
          h("button", { type: "button", class: "symbol klein", "aria-label": `„${w}“ entfernen`, title: "Entfernen", onclick: () => weg(w) }, icon("x")))))
        : h("p", { class: "leise" }, "Noch keine eigenen Wörter."))));
}

/* Ordnet die Zeitleiste wie der Satz (der Server kennt alle Datumsformen). */
async function zeitleisteOrdnen() {
  if (!istChronik() || !Z.werk.satz.zeitleiste_sortieren) return;
  const werk = Z.werk;
  try {
    const folge = await api("/api/datumsfolge", { method: "POST", body: { daten: werk.eintraege.map((e) => e.datum) } });
    if (Z.werk !== werk || folge.length !== werk.eintraege.length) return;
    const neu = folge.map((i) => werk.eintraege[i]);
    if (neu.some((e, i) => e !== werk.eintraege[i])) {
      werk.eintraege.splice(0, neu.length, ...neu);
      navigatorZeichnen();
      const kicker = $(".teilkopf .kicker");
      const teil = werk.eintraege.find((x) => x.id === Z.auswahl);
      if (kicker && teil) kicker.textContent = teilPosition(teil);
    }
  } catch (fehler) { melde(fehler.message, true); }
}

/* -------------------------------------------------------------- Leiste */

function leisteVorbereiten() {
  $$("#modi button").forEach((b) => b.addEventListener("click", () => modusWechseln(b.dataset.modus)));
  $("#knopf-neu").addEventListener("click", () => neuDialogOeffnen());
  $("#projekt-leer-neu").addEventListener("click", () => neuDialogOeffnen());
  $("#projekt-mehr").addEventListener("click", (e) => {
    e.stopPropagation();
    const p = L.projekte.find((x) => x.id === Z.projekt);
    if (p) menueOeffnen(projektMenue(p, $("#werktitel")), e.currentTarget);
  });
  $("#kopf-zurueck").addEventListener("click", (e) => { e.preventDefault(); einstellungenVerlassen(); });
  const dialog = $("#neu-dialog");
  $$("[data-schliessen]", dialog).forEach((k) => k.addEventListener("click", () => dialog.close()));
  dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });
  $("#knopf-pruefen").addEventListener("click", () => pruefen());
  $("#knopf-bilder").addEventListener("click", () => bildWaehlen());
  $("#knopf-lesen").addEventListener("click", async () => {
    const tab = window.open("about:blank", "_blank");   // sofort, sonst blockiert der Browser das Fenster
    await speichernJetzt();
    const ziel = `/api/werke/${Z.werk.id}/export/web.html?ansehen=1#lesen`;
    if (tab) tab.location.href = ziel; else location.assign(ziel);
  });
  $("#seitenfenster-zu").addEventListener("click", schliesseSeitenfenster);
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || $("#seitenfenster").hidden || $("dialog[open]")) return;
    if (e.target.matches?.("#seitenfenster textarea") && e.target.value.trim()) return;   // eingefügter Text geht nicht mit Esc verloren
    schliesseSeitenfenster();
  });
  $("#knopf-vorschau").addEventListener("click", () => vorschauPlanen(0));
  $("#knopf-vorschau-zeigen").addEventListener("click", () => vorschauZeigen(!Z.vorschau));
  $$(".vorschau-kopf [data-umfang]").forEach((b) => b.addEventListener("click", () => umfangWaehlen(b.dataset.umfang)));
  const menue = $("#exportmenue");
  menueVerbinden($("#knopf-export"), menue);
  $$("button", menue).forEach((knopf) => knopf.addEventListener("click", () => herunterladen(knopf.dataset.art, $("b", knopf).textContent)));
  spaltengriffVorbereiten();
  vorschauZeigen(window.innerWidth > 1100 ? gemerkt("vorschau") !== "aus" : false, false);
}

/* Export: im Hintergrund setzen, dann herunterladen - mit Meldung, solange es dauert, und lesbarem Fehler. */
async function herunterladen(art, name) {
  await speichernJetzt();
  const werk = Z.werk;
  melde(`${name} wird gesetzt …`, false, 0);
  try {
    const antwort = await fetch(`/api/werke/${werk.id}/export/${art}`);
    if (antwort.status === 401) { location.href = "/anmelden"; return; }
    if (!antwort.ok) throw new Error((await antwort.json().catch(() => ({}))).fehler || `${name}: Fehler ${antwort.status}`);
    const kopf = antwort.headers.get("Content-Disposition") || "";
    const utf8 = kopf.match(/filename\*=UTF-8''([^;]+)/i)?.[1];
    const datei = (utf8 && decodeURIComponent(utf8)) || kopf.match(/filename="?([^";]+)"?/i)?.[1] || `druckreif-${art}`;
    const url = URL.createObjectURL(await antwort.blob());
    const verweis = h("a", { href: url, download: datei, hidden: true });
    document.body.append(verweis);
    verweis.click();
    verweis.parentNode.removeChild(verweis);
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    melde(`Fertig: ${datei}`);
  } catch (fehler) {
    melde(fehler.message, true);
  }
}

function anhaengenDialog() {
  const id = `feld-${++feldNummer}`;
  const feldEl = h("textarea", { id, rows: 14, placeholder: istChronik()
    ? "Text einfügen. Eine Zeile „## 1989 – Titel“ beginnt einen neuen Eintrag." : "Text einfügen. Eine Zeile „## Titel“ beginnt ein neues Kapitel." });
  // Das HTML des Zwillings (mit seiner Gliederung) gilt nur, solange der Text
  // im Feld genau der eingefuegte ist - wer danach aendert, haengt den Text an.
  let html = "", eingefuegt = null, dateien = null, bereit = false;
  const werk = Z.werk;
  const knopf = h("button", { type: "button", class: "primaer", disabled: true }, "Anhängen");
  const erkannt = h("div", { class: "erkannt", hidden: true });
  const fehlerzeile = h("p", { class: "hinweis fehler", role: "alert", hidden: true });
  const fehlerZeigen = (text = "") => { fehlerzeile.textContent = text; fehlerzeile.hidden = !text; };
  const pruefe = () => {
    knopf.disabled = dateien ? !bereit : !feldEl.value.trim();
    textteil.hidden = ablageEl.hidden = Boolean(dateien);
    erkannt.hidden = !dateien;
  };
  const dateiWeg = () => { dateien = null; bereit = false; eingabe.value = ""; fehlerZeigen(); pruefe(); };
  const dateienNehmen = async (alle) => {
    try {
      if (dateiArt(alle) !== "word") throw new Error("Hier öffnest du Word-Dokumente (.docx). Anderen Text fügst du unten ein.");
    } catch (fehler) { eingabe.value = ""; fehlerZeigen(fehler.message); return; }
    const gefragt = dateien = alle;
    bereit = false; fehlerZeigen();
    const zeile = (stand) => h("div", { class: "erkannt-datei" }, icon("datei"), h("span", { class: "name" }, alle.length > 1 ? `${alle.length} Dateien` : alle[0].name),
      stand ? h("small", {}, stand) : null,
      h("button", { type: "button", class: "symbol klein", "aria-label": "Datei entfernen", title: "Datei entfernen", onclick: dateiWeg }, icon("x")));
    fuelle(erkannt, zeile("wird gelesen …"));
    pruefe();
    try {
      const { berichte } = await wordSenden(alle, { ansehen: "1", in_werk: werk.id });
      if (dateien !== gefragt) return;
      bereit = berichte.some((b) => b.aufbau.length);
      fuelle(erkannt, zeile(), ...berichte.flatMap((b) => erkanntesZeigen(b, true)));
    } catch (fehler) {
      if (dateien !== gefragt) return;
      fuelle(erkannt, zeile(), h("p", { class: "hinweis fehler", role: "alert" }, fehler.message));
    }
    pruefe();
  };
  const eingabe = h("input", { type: "file", class: "unsichtbar", accept: ".docx,.docm,.dotx,.doc,.odt,.rtf", multiple: true,
    onchange: () => { if (eingabe.files.length) dateienNehmen([...eingabe.files]); } });
  const ablageEl = h("label", { class: "ablage datei-ablage klein" }, icon("datei"), h("b", {}, "Word-Dokument öffnen oder hierher ziehen"), eingabe);
  const textteil = h("div", { class: "feld textfeld" }, h("label", { for: id }, "oder Text einfügen"), feldEl);
  feldEl.addEventListener("paste", (e) => {
    const roh = e.clipboardData.getData("text/html");
    html = roh ? eingefuegtesSaeubern(roh).innerHTML : "";
    setTimeout(() => { eingefuegt = feldEl.value; pruefe(); });
  });
  feldEl.addEventListener("input", pruefe);
  knopf.addEventListener("click", async () => {
    if (dateien ? !bereit : !feldEl.value.trim()) return;
    knopf.disabled = true; knopf.textContent = "Wird angehängt …"; fehlerZeigen();
    try {
      await speichernJetzt();
      if (ungesichert()) throw new Error("Die letzten Änderungen sind noch nicht gespeichert – bitte erst das klären, dann anhängen.");
      const vorher = new Set(liste().map((x) => x.id));
      const mitHtml = html && feldEl.value === eingefuegt ? html : "";
      if (dateien) await wordSenden(dateien, { in_werk: werk.id });
      else await api("/api/einlesen", { method: "POST", body: { text: feldEl.value, html: mitHtml, typ: werk.typ, in_werk: werk.id } });
      schliesseSeitenfenster();
      if (Z.werk === werk) {
        await werkNeuLaden();
        const neu = liste().find((x) => !vorher.has(x.id));
        if (neu) waehle("teil", neu.id);
      }
      melde("Angehängt.");
    } catch (fehler) {
      fehlerZeigen(fehler.message); knopf.textContent = "Anhängen"; pruefe();
    }
  });
  const inhalt = h("div", { class: "stapel" },
    h("p", { class: "hinweis" }, `Hängt weitere ${istChronik() ? "Einträge" : "Kapitel"} an dieses Werk an, aus einem Word-Dokument oder einem Text. Jede Überschrift 1 beginnt ${istChronik() ? "einen neuen Eintrag" : "ein neues Kapitel"}.`),
    ablageEl, fehlerzeile, erkannt, textteil,
    h("div", { class: "knopfreihe" }, knopf));
  dateienAnnehmen(inhalt, () => ablageEl, dateienNehmen);
  oeffneSeitenfenster("Text anhängen", inhalt);
}

start().catch((fehler) => melde(fehler.message, true));
