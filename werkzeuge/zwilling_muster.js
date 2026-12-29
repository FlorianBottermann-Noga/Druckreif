// Musterbuecher aus dem Digitalen Zwilling fuer die Tests von Druckreif.
//
// Fuehrt die echten Buch-Generatoren des Zwillings (Phase „Buch“: wkBookHtml mit
// Chronik, Kurzgeschichtenband, Tagebuchnovelle, Kurzgeschichte) mit Beispielwerken
// aus und schreibt je Buchvorlage das Buch-HTML sowie eine Datensicherung in den
// Formaten des Zwillings (roh, Drive-Sicherung, Drive-Sicherung in zwei Teilen),
// dazu alle uebrigen Bausteine des Texte-Editors (bausteine.html).
//
// Aendern sich die Buchvorlagen im Zwilling, die index.html des Artefakts
// herunterladen und neu erzeugen:
//   node werkzeuge/zwilling_muster.js pfad/zu/index.html tests/zwilling
// Danach zeigen die Tests (tests/test_zwilling.py), ob Druckreif noch alles liest.
// Kommt eine neue Buchvorlage hinzu, hier ein Beispielwerk ergaenzen.
"use strict";
const fs = require("fs");
const zlib = require("zlib");
const [, , quellpfad, ziel] = process.argv;
if (!quellpfad || !ziel) { console.error("Aufruf: node zwilling_muster.js index.html zielordner"); process.exit(2); }
const quelle = fs.readFileSync(quellpfad, "utf8");
const zeilen = quelle.split("\n");

function holen(name) {
  const i = zeilen.findIndex((z) => z.startsWith(`function ${name}(`) || z.startsWith(`const ${name} =`) || z.startsWith(`async function ${name}(`));
  if (i < 0) throw new Error("nicht gefunden: " + name);
  if (zeilen[i].startsWith("const ")) return zeilen[i];
  let tiefe = 0, out = [];
  for (let j = i; j < zeilen.length; j++) {
    out.push(zeilen[j]);
    for (const c of zeilen[j]) { if (c === "{") tiefe++; else if (c === "}") tiefe--; }
    if (tiefe === 0 && j > i - 1 && out.join("").includes("{")) break;
  }
  return out.join("\n");
}
const namen = ["str", "wkEsc", "WK_ROEM", "wkRoem", "wkBand", "wkTb", "wkKg", "wkThemen", "wkBandGruppen", "wkTbZeitraum", "wkTbSzName",
  "wkEinheiten", "wkBookHtml", "wkBandBookHtml", "wkTbBookHtml", "wkKgBookHtml"];
// Seit dem Szenenwechsel im Buch-HTML (Trennlinie zwischen Szenen); aeltere Staende kennen ihn nicht.
const vielleicht = ["wkKapHtml"].filter((n) => zeilen.some((z) => z.startsWith(`function ${n}(`)));
const code = [...namen, ...vielleicht].map(holen).join("\n") + "\nmodule.exports = { wkBookHtml };";
const m = { exports: {} };
new Function("module", "exports", code)(m, m.exports);
const { wkBookHtml } = m.exports;

const lang = (n) => Array.from({ length: n }, (_, i) =>
  `Absatz ${i + 1}. Der Morgen roch nach Eisen und nassem Laub, und niemand im Haus sprach über das, was gestern geschehen war. ` +
  `Sie stellte die Tasse ab, ging zum Fenster und zählte die Laternen bis zur Ecke, wie früher, als das noch etwas bedeutet hatte.`).join("\n\n");

const werke = {
  chronik: {
    id: "w-chronik", genre: "chronik",
    data: {
      idee: { titel: "Die Mühle am Wehr", untertitel: "Chronik eines Dorfes", start: { jahr: 2026 }, ende: { jahr: 2050 } },
      buch: { autor: "Kunigunde Ochsenknecht", bilder: true, cover: "Bleistiftzeichnung: eine Wassermühle mit offenem Tor" },
      plan: { kapitel: [
        { id: "k1", jahr: 2026, jahreszeit: "Herbst", titel: "Der Grundstein", sprung: "", bild: "Ein Mühlrad im Herbstlaub", szenen: [] },
        { id: "k2", jahr: 2031, jahreszeit: "Winter", titel: "Das Hochwasser", sprung: "Fünf Jahre später", bild: "", szenen: [] },
        { id: "k3", jahr: 2050, jahreszeit: "Frühjahr", titel: "Das Dorffest", sprung: "Neunzehn Jahre später", bild: "Ein Festzelt, leer", szenen: [] },
      ] },
    },
    kap: [{ text: lang(3) }, { text: lang(2) + "\n\nEine Zeile\nmit Umbruch im Speicher." }, { text: lang(2) }],
  },
  kurzgeschichten: {
    id: "w-band", genre: "kurzgeschichten",
    data: {
      idee: { titel: "Nachbarn", untertitel: "Geschichten", pitch: "Geschichten von der anderen Flussseite." },
      buch: { autor: "", bilder: true },
      welt: { themen: [{ id: "t1", titel: "Oberlauf" }, { id: "t2", titel: "Unterlauf" }] },
      plan: { kapitel: [
        { id: "a", titel: "Die Schleuse", teil: "t1", bild: "Eine Schleuse im Nebel", szenen: [] },
        { id: "b", titel: "Fünf Uhr", teil: "t1", szenen: [] },
        { id: "c", titel: "Der Kahn", teil: "t2", szenen: [] },
      ] },
    },
    kap: [{ text: lang(2) }, { text: lang(1) }, { text: lang(2) }],
  },
  tagebuch: {
    id: "w-tb", genre: "tagebuch",
    data: {
      idee: { titel: "Notizen aus dem Gärtnerhaus", untertitel: "" },
      buch: { autor: "", bilder: true },
      plan: { kapitel: [
        { id: "k1", titel: "Anreise", sprung: "März bis Mai", szenen: [{ id: "s1", zeit: "14. März, nachts", titel: "x" }, { id: "s2", zeit: "2. April", titel: "y" }] },
        { id: "k2", titel: "Der Riss", sprung: "", jahreszeit: "", jahr: "", szenen: [{ id: "s3", zeit: "", titel: "z" }, { id: "s4", zeit: "", titel: "w" }] },
      ] },
    },
    kap: [{ sz: { s1: { text: lang(2) }, s2: { text: lang(1) } } }, { sz: { s3: { text: lang(1) }, s4: { text: "Später, ohne Datum. " + lang(1) } } }],
  },
  kurzgeschichte: {
    id: "w-kg", genre: "kurzgeschichte",
    data: {
      idee: { titel: "Seegang", untertitel: "" },
      buch: { autor: "Kunigunde Ochsenknecht", bilder: true, cover: "Ein Ruderboot am Steg" },
      plan: { kapitel: [{ id: "k1", titel: "Seegang", bild: "Ein Tau auf einem Steg", szenen: [{ id: "q1", titel: "Morgen" }, { id: "q2", titel: "Abend" }] }] },
    },
    // Zwei Szenen: der Kapiteltext ist ihre Fuge (kapFuge), im Buch steht dazwischen der Szenenwechsel.
    kap: [{ text: lang(3) + "\n\nAm Abend. " + lang(1), sz: { q1: { text: lang(3) }, q2: { text: "Am Abend. " + lang(1) } } }],
  },
};

fs.mkdirSync(ziel, { recursive: true });
for (const [name, w] of Object.entries(werke)) {
  fs.writeFileSync(`${ziel}/${name}.html`, wkBookHtml(w));
}
// Datensicherung wie im Zwilling: so, wie bkCollect sie schreibt (werke mit id), einmal roh, einmal als Drive-Sicherung.
const kopien = Object.values(werke).map((w) => {
  const c = JSON.parse(JSON.stringify(w));
  for (const k of c.kap || []) if (k && k.sz) delete k.text;
  return c;
});
const roh = JSON.stringify({ app: "digitaler-zwilling", format: 2, exportiert: "2026-12-22T08:00:00.000Z", anzahl: 4, daten: { werke: kopien, topics: [] } });
fs.writeFileSync(`${ziel}/sicherung-roh.json`, roh);
const gz = zlib.gzipSync(Buffer.from(roh)).toString("base64");
fs.writeFileSync(`${ziel}/Zwilling-Sicherung 2026-12-22.json`, JSON.stringify({ app: "digitaler-zwilling", typ: "drive-sicherung", gz }));
const halb = Math.ceil(gz.length / 2);
fs.writeFileSync(`${ziel}/Zwilling-Sicherung 2026-12-22 (1 von 2).json`, JSON.stringify({ app: "digitaler-zwilling", typ: "drive-sicherung", teil: 1, von: 2, gz: gz.slice(0, halb) }));
fs.writeFileSync(`${ziel}/Zwilling-Sicherung 2026-12-22 (2 von 2).json`, JSON.stringify({ app: "digitaler-zwilling", typ: "drive-sicherung", teil: 2, von: 2, gz: gz.slice(halb) }));
// Alle Bausteine des Texte-Editors (TXB) ausser den Buchbausteinen: so kommen sie
// an, wenn man sie in ein Buch einfuegt und es kopiert.
{
  const start = zeilen.findIndex((l) => l.startsWith("const TXB = (() => {"));
  if (start < 0) throw new Error("nicht gefunden: TXB");
  const teil = []; let tiefe = 0;
  for (let j = start; j < zeilen.length; j++) {
    teil.push(zeilen[j]);
    for (const c of zeilen[j]) { if (c === "{") tiefe++; else if (c === "}") tiefe--; }
    if (tiefe === 0 && j > start) break;
  }
  const TXB = new Function(teil.join("\n").replace("const TXB =", "return"))();
  const bausteine = Object.entries(TXB).filter(([k]) => !k.startsWith("ch"))
    .map(([k, v]) => `<!-- ${k} -->\n${v.html}`).join("\n");
  fs.writeFileSync(`${ziel}/bausteine.html`, bausteine + "\n");
}
console.log("ok", Object.keys(werke).join(", "), "+ bausteine");
