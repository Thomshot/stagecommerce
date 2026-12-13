"use strict";
// StageCommerce : site statique, lit data/jobs.json (mis à jour chaque jour par GitHub Actions).
// Favoris, offres masquées / vues, notes et filtres sont gardés dans le navigateur (localStorage).

const DOMAINS = {
  marketing: "Marketing", communication: "Communication / événementiel", commercial: "Commercial / vente",
  finance: "Finance / audit / contrôle", conseil: "Conseil / stratégie", rh: "Ressources humaines",
  achats: "Achats / supply chain", projet: "Projet / produit / ops", data: "Data / études / BI",
  juridique: "Juridique", autre: "Autre / non classé",
};
const DEPTS = {
  "75": "Paris (75)", "92": "Hauts-de-Seine (92)", "93": "Seine-Saint-Denis (93)", "94": "Val-de-Marne (94)",
  "78": "Yvelines (78)", "91": "Essonne (91)", "95": "Val-d'Oise (95)", "77": "Seine-et-Marne (77)",
  "IDF": "Île-de-France (ville non précisée)", "remote": "Télétravail (France)",
};
const SOURCES = { unjeune: "1jeune1solution", greenhouse: "Site carrière", lever: "Site carrière", ashby: "Site carrière",
  smartrecruiters: "Site carrière", workday: "Site carrière", jsearch: "Google Jobs" };
const MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const PAGE = 60;

const $ = (s) => document.querySelector(s);
const store = {
  get(k, d) { try { const v = localStorage.getItem("sc_" + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { localStorage.setItem("sc_" + k, JSON.stringify(v)); },
};

let JOBS = [], META = {};
let fav = new Set(store.get("fav", [])), hidden = new Set(store.get("hidden", [])), seen = new Set(store.get("seen", []));
let notes = store.get("notes", {});
// candidatures : id → { date, job } ; une copie de l'offre est gardée car elle peut disparaître de jobs.json
let applied = store.get("applied", {});
let tab = "all", shown = PAGE, current = null, filtered = [];
const prevVisit = store.get("last_visit", null);

const DEFAULTS = {
  q: "", dmin: 2, dmax: 3, durOk: true, durUnknown: true, durLong: false, summerOnly: false,
  domainOff: [], deptOff: [], viaOff: [], hideStale: true, hideSeen: false, onlyNew: false, hideFt: false, sort: "mix",
};
let F = { ...DEFAULTS, ...store.get("filters", {}) };

// ------------------------------------------------------------------ helpers
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fold = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const viaOf = (j) => j.via || SOURCES[j.source] || j.source;
const fmtMonths = (n) => (Number.isInteger(n) ? n : n.toFixed(1).replace(".", ",")) + " mois";
function fmtDur(d) {
  if (!d) return null;
  const [a, b] = d;
  if (a < 1 && b < 1) return `${Math.round(a * 4.33)} sem.`;
  return a === b ? fmtMonths(a) : `${fmtMonths(a).replace(" mois", "")}–${fmtMonths(b)}`;
}
function fmtStart(s) {
  if (!s) return null;
  const [y, m] = s.split("-").map(Number);
  return m ? `${MONTHS[m - 1]} ${y}` : s;
}
function fmtDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" });
}
function daysAgo(iso) {
  if (!iso) return null;
  return Math.floor((Date.now() - new Date(iso + "T00:00:00").getTime()) / 864e5);
}
// durée compatible : chevauche [min - 0,5 ; max + 0,5] mois
function durClass(j) {
  if (!j.dur) return "unknown";
  const lo = Number(F.dmin) - 0.5, hi = Number(F.dmax) + 0.5;
  return j.dur[1] >= lo && j.dur[0] <= hi ? "ok" : "long";
}
const isNew = (j) => prevVisit && j.first_seen > prevVisit;
const isFt = (j) => (j.tags || []).some((t) => t === "fin d'études" || t === "césure");

// ------------------------------------------------------------------ chargement
async function load() {
  try {
    const [jr, mr] = await Promise.all([fetch("data/jobs.json", { cache: "no-cache" }), fetch("data/meta.json", { cache: "no-cache" })]);
    JOBS = await jr.json();
    META = mr.ok ? await mr.json() : {};
  } catch (e) {
    $("#list").innerHTML = `<li class="empty">Impossible de charger les offres (${esc(e.message)}).</li>`;
    return;
  }
  JOBS.forEach((j) => { j._text = fold(`${j.title} ${j.company} ${j.location} ${j.desc}`); });
  store.set("last_visit", new Date().toISOString().slice(0, 10));
  if (META.updated_at) $("#updated").textContent = "Mis à jour le " + new Date(META.updated_at).toLocaleString("fr-FR", { dateStyle: "medium", timeStyle: "short" });
  setupRefreshLink();
  buildChecks();
  bindFilters();
  render();
  const id = decodeURIComponent(location.hash.slice(1));
  if (id) { const j = findJob(id); if (j) openDetail(j); }
}

function setupRefreshLink() {
  const a = $("#refresh-link");
  const m = location.hostname.match(/^([\w-]+)\.github\.io$/);
  const repo = location.pathname.split("/").filter(Boolean)[0];
  if (m && repo) a.href = `https://github.com/${m[1]}/${repo}/actions/workflows/fetch.yml`;
  else a.hidden = true;
}

// ------------------------------------------------------------------ filtres
function buildChecks() {
  const groups = { domain: Object.keys(DOMAINS), dept: Object.keys(DEPTS), via: [...new Set(JOBS.map(viaOf))].sort((a, b) => a.localeCompare(b)) };
  const labels = { domain: DOMAINS, dept: DEPTS, via: {} };
  for (const [g, keys] of Object.entries(groups)) {
    const off = new Set(F[g + "Off"]);
    $("#f-" + g).innerHTML = keys.map((k) => `<label data-k="${esc(k)}"><input type="checkbox" data-g="${g}" value="${esc(k)}" ${off.has(k) ? "" : "checked"}> ${esc(labels[g][k] || k)} <span class="c"></span></label>`).join("");
  }
}

function bindFilters() {
  const map = { q: "#q", dmin: "#dmin", dmax: "#dmax", durOk: "#dur-ok", durUnknown: "#dur-unknown", durLong: "#dur-long",
    summerOnly: "#summer-only", hideStale: "#hide-stale", hideSeen: "#hide-seen", onlyNew: "#only-new", hideFt: "#hide-ft", sort: "#sort" };
  for (const [k, sel] of Object.entries(map)) {
    const el = $(sel);
    if (el.type === "checkbox") el.checked = !!F[k]; else el.value = F[k];
    el.addEventListener(el.type === "search" ? "input" : "change", () => {
      F[k] = el.type === "checkbox" ? el.checked : el.type === "number" ? Number(el.value) : el.value;
      changed();
    });
  }
  document.querySelectorAll(".checks").forEach((box) => box.addEventListener("change", (e) => {
    const g = e.target.dataset.g;
    F[g + "Off"] = [...box.querySelectorAll("input:not(:checked)")].map((i) => i.value);
    changed();
  }));
  document.querySelectorAll("[data-all],[data-none]").forEach((b) => b.addEventListener("click", () => {
    const g = b.dataset.all || b.dataset.none, on = !!b.dataset.all;
    document.querySelectorAll(`#f-${g} input`).forEach((i) => { i.checked = on; });
    F[g + "Off"] = on ? [] : [...document.querySelectorAll(`#f-${g} input`)].map((i) => i.value);
    changed();
  }));
  $("#reset").addEventListener("click", () => { F = { ...DEFAULTS }; store.set("filters", F); location.reload(); });
  document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("on", x === t));
    tab = t.dataset.tab; shown = PAGE; render();
  }));
  $("#more").addEventListener("click", () => { shown += PAGE; renderList(); });
  $("#export").addEventListener("click", exportCsv);
  $("#filters-open").addEventListener("click", () => $("#filters").classList.add("open"));
  $("#filters-close").addEventListener("click", () => $("#filters").classList.remove("open"));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeDetail(); });
}

let timer;
function changed() {
  store.set("filters", F);
  clearTimeout(timer);
  timer = setTimeout(() => { shown = PAGE; render(); }, 120);
}

// Une offre passe-t-elle les filtres ? `skip` ignore un groupe (pour calculer les compteurs de ce groupe).
function pass(j, skip) {
  if (tab === "applied") return applied[j.id] && matchQ(j);
  if (tab === "fav" && !fav.has(j.id)) return false;
  if (tab === "hidden" ? !hidden.has(j.id) : hidden.has(j.id)) return false;
  if (skip !== "dur") {
    const c = durClass(j);
    if ((c === "ok" && !F.durOk) || (c === "unknown" && !F.durUnknown) || (c === "long" && !F.durLong)) return false;
    if (F.summerOnly && !j.summer) return false;
  }
  if (skip !== "domain" && F.domainOff.includes(j.domain)) return false;
  if (skip !== "dept" && F.deptOff.includes(j.dept)) return false;
  if (skip !== "via" && F.viaOff.includes(viaOf(j))) return false;
  if (skip !== "stale" && F.hideStale && j.stale) return false;
  if (skip !== "new" && F.onlyNew && !isNew(j)) return false;
  if (skip !== "ft" && F.hideFt && isFt(j)) return false;
  if (F.hideSeen && tab === "all" && seen.has(j.id) && j.id !== current?.id) return false;
  return matchQ(j);
}

function matchQ(j) {
  if (!F.q) return true;
  const words = fold(F.q).split(/\s+/).filter(Boolean);
  return words.every((w) => j._text.includes(w));
}

// offres de l'onglet Candidatures : offre actuelle si elle existe encore, sinon la copie gardée
function appliedJobs() {
  const byId = new Map(JOBS.map((j) => [j.id, j]));
  return Object.entries(applied).map(([id, a]) => {
    const j = byId.get(id);
    if (j) return j;
    const c = { ...a.job, id, gone: true };
    c._text = fold(`${c.title} ${c.company} ${c.location}`);
    return c;
  });
}

function counts() {
  const c = { domain: {}, dept: {}, via: {}, dur: { ok: 0, unknown: 0, long: 0, summer: 0 }, stale: 0, new: 0, ft: 0 };
  for (const j of JOBS) {
    if (pass(j, "domain")) c.domain[j.domain] = (c.domain[j.domain] || 0) + 1;
    if (pass(j, "dept")) c.dept[j.dept] = (c.dept[j.dept] || 0) + 1;
    if (pass(j, "via")) c.via[viaOf(j)] = (c.via[viaOf(j)] || 0) + 1;
    if (pass(j, "dur")) { c.dur[durClass(j)]++; if (j.summer) c.dur.summer++; }
    if (j.stale && pass(j, "stale")) c.stale++;
    if (isNew(j) && pass(j, "new")) c.new++;
    if (isFt(j) && pass(j, "ft")) c.ft++;
  }
  for (const g of ["domain", "dept", "via"]) {
    document.querySelectorAll(`#f-${g} label`).forEach((l) => {
      const n = c[g][l.dataset.k] || 0;
      l.querySelector(".c").textContent = n;
      l.style.opacity = n ? 1 : 0.5;
    });
  }
  $("#c-dur-ok").textContent = c.dur.ok; $("#c-dur-unknown").textContent = c.dur.unknown;
  $("#c-dur-long").textContent = c.dur.long; $("#c-summer").textContent = c.dur.summer;
  $("#c-stale").textContent = c.stale; $("#c-new").textContent = prevVisit ? c.new : "";
  $("#c-ft").textContent = c.ft;
}

// ------------------------------------------------------------------ tri
function sortJobs(list) {
  const byRecent = (a, b) => (b.posted || b.first_seen || "").localeCompare(a.posted || a.first_seen || "");
  const rank = { ok: 0, unknown: 1, long: 2 };
  if (F.sort === "recent") return list.sort(byRecent);
  if (F.sort === "company") return list.sort((a, b) => a.company.localeCompare(b.company) || byRecent(a, b));
  if (F.sort === "duration") return list.sort((a, b) => rank[durClass(a)] - rank[durClass(b)] || (a.dur?.[0] ?? 99) - (b.dur?.[0] ?? 99) || byRecent(a, b));
  // « varier » : durée compatible d'abord, puis une offre par entreprise à tour de rôle
  const groups = new Map();
  for (const j of list.sort((a, b) => rank[durClass(a)] - rank[durClass(b)] || byRecent(a, b))) {
    const k = `${rank[durClass(j)]}|${fold(j.company) || j.id}`;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(j);
  }
  const out = [];
  for (const r of [0, 1, 2]) {
    const qs = [...groups.entries()].filter(([k]) => k.startsWith(r + "|")).map(([, v]) => v);
    for (let i = 0; qs.some((q) => i < q.length); i++) for (const q of qs) if (i < q.length) out.push(q[i]);
  }
  return out;
}

// ------------------------------------------------------------------ rendu
function render() {
  filtered = tab === "applied"
    ? appliedJobs().filter((j) => pass(j)).sort((a, b) => applied[b.id].date.localeCompare(applied[a.id].date))
    : sortJobs(JOBS.filter((j) => pass(j)));
  counts();
  $("#count-all").textContent = JOBS.filter((j) => !hidden.has(j.id)).length;
  $("#count-fav").textContent = fav.size || "";
  $("#count-hidden").textContent = hidden.size || "";
  $("#count-applied").textContent = Object.keys(applied).length || "";
  $("#export").hidden = tab !== "applied" || !Object.keys(applied).length;
  const ok = filtered.filter((j) => durClass(j) === "ok").length;
  $("#summary").innerHTML = `<b>${filtered.length}</b> offre${filtered.length > 1 ? "s" : ""}` +
    (ok ? ` · <span style="color:var(--ok)">${ok} de ${F.dmin}–${F.dmax} mois</span>` : "");
  const errs = Object.keys(META.errors || {});
  const n = $("#notice");
  n.hidden = !errs.length;
  if (errs.length) n.textContent = `Dernière mise à jour : ${errs.length} source(s) en erreur (${errs.slice(0, 4).join(", ")}${errs.length > 4 ? "…" : ""}) — leurs offres précédentes sont conservées.`;
  renderList();
}

function badges(j) {
  const out = [];
  if (applied[j.id]) out.push(`<span class="b ok">✓ postulé le ${fmtDate(applied[j.id].date)}</span>`);
  if (j.gone) out.push(`<span class="b warn" title="L'offre n'est plus publiée sur la source">offre retirée</span>`);
  const c = durClass(j), d = fmtDur(j.dur);
  if (c === "ok") out.push(`<span class="b ok" title="Durée lue dans l'annonce">⏱ ${d}</span>`);
  else if (c === "long") out.push(`<span class="b bad" title="Durée lue dans l'annonce">⏱ ${d}</span>`);
  else out.push(`<span class="b" title="Aucune durée trouvée : à demander à l'entreprise">⏱ durée ?</span>`);
  if (j.summer) out.push(`<span class="b sun">☀ été</span>`);
  if (j.start) out.push(`<span class="b" title="Date de début devinée">▶ ${fmtStart(j.start)}</span>`);
  out.push(`<span class="b">${esc(DOMAINS[j.domain] || j.domain)}</span>`);
  for (const t of j.tags || []) out.push(`<span class="b">${esc(t)}</span>`);
  if (j.stale) out.push(`<span class="b warn" title="L'annonce ne cite que des dates passées">⚠ sans doute périmée</span>`);
  if (isNew(j)) out.push(`<span class="b new">nouveau</span>`);
  return out.join("");
}

function renderList() {
  const ul = $("#list");
  if (!filtered.length) {
    ul.innerHTML = `<li class="empty">${tab === "applied" ? "Aucune candidature pour l'instant : bouton ✓ sur une offre." : tab === "fav" ? "Aucun favori pour l'instant (★ sur une offre)." : tab === "hidden" ? "Aucune offre masquée." : "Aucune offre avec ces filtres."}</li>`;
    $("#more").hidden = true;
    return;
  }
  ul.innerHTML = filtered.slice(0, shown).map((j) => {
    const age = daysAgo(j.posted || j.first_seen);
    const when = age == null ? "" : j.posted ? ` · publiée ${age === 0 ? "aujourd'hui" : `il y a ${age} j`}` : ` · vue depuis ${age === 0 ? "aujourd'hui" : `${age} j`}`;
    return `<li class="job ${seen.has(j.id) ? "seen" : ""} ${current?.id === j.id ? "on" : ""}" data-id="${esc(j.id)}">
      <div class="title">${esc(j.title)}</div>
      <div class="actions">
        <button class="icon-btn applied ${applied[j.id] ? "on" : ""}" data-act="applied" title="${applied[j.id] ? "Retirer de mes candidatures" : "J'ai postulé"}">✓</button>
        <button class="icon-btn fav ${fav.has(j.id) ? "on" : ""}" data-act="fav" title="Favori">${fav.has(j.id) ? "★" : "☆"}</button>
        <button class="icon-btn" data-act="hide" title="${hidden.has(j.id) ? "Ne plus masquer" : "Masquer"}">${hidden.has(j.id) ? "↺" : "✕"}</button>
      </div>
      <div class="meta"><b>${esc(j.company || "Entreprise non précisée")}</b> · ${esc(j.location || DEPTS[j.dept] || "")} · ${esc(viaOf(j))}${when}</div>
      <div class="badges">${badges(j)}</div>
    </li>`;
  }).join("");
  $("#more").hidden = filtered.length <= shown;
  $("#more").textContent = `Afficher plus (${filtered.length - shown} restantes)`;
}

$("#list").addEventListener("click", (e) => {
  const li = e.target.closest(".job");
  if (!li) return;
  const j = findJob(li.dataset.id);
  const act = e.target.closest("[data-act]")?.dataset.act;
  if (act === "applied") { toggleApplied(j); render(); if (current?.id === j.id) openDetail(j); return; }
  if (act === "fav") { toggle(fav, "fav", j.id); render(); return; }
  if (act === "hide") { toggle(hidden, "hidden", j.id); if (current?.id === j.id) closeDetail(); render(); return; }
  openDetail(j);
});

const findJob = (id) => JOBS.find((x) => x.id === id) || appliedJobs().find((x) => x.id === id);

function toggleApplied(j) {
  if (applied[j.id]) {
    if (!confirmRemove(j)) return;
    delete applied[j.id];
  } else {
    const { _text, desc, gone, ...copy } = j;
    applied[j.id] = { date: new Date().toISOString().slice(0, 10), job: copy };
  }
  store.set("applied", applied);
}
// retirer une candidature efface sa date : on demande confirmation dans la page (pas de boîte de dialogue)
let pendingRemove = null;
function confirmRemove(j) {
  if (pendingRemove === j.id) { pendingRemove = null; return true; }
  pendingRemove = j.id;
  toast("Clique encore sur ✓ pour retirer cette candidature.");
  setTimeout(() => { if (pendingRemove === j.id) pendingRemove = null; }, 4000);
  return false;
}
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg; t.hidden = false;
  clearTimeout(t._h); t._h = setTimeout(() => { t.hidden = true; }, 3500);
}

// ------------------------------------------------------------------ export CSV
function exportCsv() {
  const cols = ["Date de candidature", "Entreprise", "Intitulé", "Lieu", "Durée", "Début", "Domaine", "Source",
    "Lien de l'annonce", "Lien de candidature", "Note", "Statut de l'offre"];
  const cell = (v) => {
    let s = String(v ?? "");
    if (/^[=+\-@\t\r]/.test(s)) s = "'" + s; // pas de formule exécutée à l'ouverture dans Excel
    return /[";\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const rows = appliedJobs()
    .sort((a, b) => applied[a.id].date.localeCompare(applied[b.id].date))
    .map((j) => [applied[j.id].date, j.company, j.title, j.location || DEPTS[j.dept] || "", fmtDur(j.dur) || "",
      fmtStart(j.start) || "", DOMAINS[j.domain] || j.domain || "", viaOf(j), j.url, j.apply_url || "",
      notes[j.id] || "", j.gone ? "retirée" : "en ligne"]);
  // « ; » et BOM UTF-8 : ouverture directe dans Excel en français, accents compris
  const csv = "\ufeff" + [cols, ...rows].map((r) => r.map(cell).join(";")).join("\r\n");
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  a.download = `candidatures-stage-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function toggle(set, key, id) {
  set.has(id) ? set.delete(id) : set.add(id);
  store.set(key, [...set]);
}

const HL = /(\b\d+(?:[.,]5)?\s*(?:à|-|–)?\s*\d*\s*(?:mois|semaines?|months?|weeks?)\b|juillet|août|stage d'été|summer|bac\s*\+\s*\d|début|à partir d[eu]|dès que possible|asap)/gi;

function openDetail(j) {
  current = j;
  if (!seen.has(j.id)) { seen.add(j.id); store.set("seen", [...seen]); }
  history.replaceState(null, "", "#" + encodeURIComponent(j.id));
  const d = $("#detail");
  const desc = esc(j.desc || "Pas de description récupérée : ouvre l'annonce.").replace(HL, "<mark>$1</mark>");
  const more = (j.desc || "").length >= 1500 ? `<p class="muted">… suite sur l'annonce.</p>` : "";
  d.innerHTML = `
    <button class="icon-btn close" aria-label="Fermer">✕</button>
    <h2>${esc(j.title)}</h2>
    <div class="company"><b>${esc(j.company || "Entreprise non précisée")}</b> · ${esc(j.location || "")}</div>
    <div class="badges">${badges(j)}</div>
    <div class="cta">
      <a class="btn primary" href="${esc(j.url)}" target="_blank" rel="noopener">Voir l'annonce ↗</a>
      ${j.apply_url && j.apply_url !== j.url ? `<a class="btn" href="${esc(j.apply_url)}" target="_blank" rel="noopener">Postuler sur ${esc(j.via || "le site d'origine")} ↗</a>` : ""}
      <button data-act="applied" class="${applied[j.id] ? "done" : ""}">${applied[j.id] ? `✓ Postulé le ${fmtDate(applied[j.id].date)}` : "✓ J'ai postulé"}</button>
      <button data-act="fav">${fav.has(j.id) ? "★ Favori" : "☆ Favori"}</button>
      <button data-act="hide">${hidden.has(j.id) ? "↺ Ne plus masquer" : "✕ Masquer"}</button>
    </div>
    <dl>
      <dt>Durée</dt><dd>${fmtDur(j.dur) || "non précisée"}${j.summer ? " (été)" : ""}</dd>
      <dt>Début</dt><dd>${fmtStart(j.start) || "non précisé"}</dd>
      <dt>Lieu</dt><dd>${esc(DEPTS[j.dept] || j.dept)}</dd>
      <dt>Source</dt><dd>${esc(viaOf(j))}${j.source === "unjeune" ? " via 1jeune1solution" : ""}</dd>
      <dt>${j.posted ? "Publiée" : "Vue la 1re fois"}</dt><dd>${fmtDate(j.posted || j.first_seen)}</dd>
    </dl>
    <h4>Ma note</h4>
    <textarea id="note" placeholder="Contact, date de candidature, relance…">${esc(notes[j.id] || "")}</textarea>
    <h4>Description</h4>
    <div class="desc">${desc}</div>${more}`;
  d.hidden = false;
  $("#main").classList.add("with-detail");
  d.querySelector(".close").addEventListener("click", closeDetail);
  d.querySelector("#note").addEventListener("input", (e) => {
    const v = e.target.value.trim();
    if (v) notes[j.id] = v; else delete notes[j.id];
    store.set("notes", notes);
  });
  d.querySelectorAll("[data-act]").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.act === "applied") toggleApplied(j);
    else if (b.dataset.act === "fav") toggle(fav, "fav", j.id); else toggle(hidden, "hidden", j.id);
    render(); openDetail(j);
  }));
  d.scrollTop = 0;
  document.querySelectorAll(".job").forEach((li) => {
    li.classList.toggle("on", li.dataset.id === j.id);
    if (li.dataset.id === j.id) li.classList.add("seen");
  });
}

function closeDetail() {
  current = null;
  $("#detail").hidden = true;
  $("#main").classList.remove("with-detail");
  history.replaceState(null, "", location.pathname + location.search);
  document.querySelectorAll(".job.on").forEach((li) => li.classList.remove("on"));
}

load();
