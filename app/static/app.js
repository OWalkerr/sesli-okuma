"use strict";
const $ = (s) => document.querySelector(s);
const audio = $("#audio");
const store = {
  get(k, d) { try { const v = localStorage.getItem("so." + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("so." + k, JSON.stringify(v)); } catch {} },
};

let engines = [];
let book = null;           // aktif kitap
let pos = { chapter: 0, chunk: 0 };
let playing = false;
let cache = new Map();     // "ci/ki|ayar" -> Promise<blobURL>
let saveTimer = null;

const settings = Object.assign(
  { engine: "edge", voiceTr: "tr-TR-EmelNeural", voiceEn: "en-US-AndrewMultilingualNeural", mode: "auto", speed: 1 },
  store.get("settings", {}));

function status(msg) { $("#status").textContent = msg || ""; }

// ------------------------------------------------------------------ motorlar / ayarlar
async function loadEngines() {
  const r = await fetch("/api/engines").then((r) => r.json());
  engines = r.engines;
  const sel = $("#engine");
  sel.innerHTML = "";
  for (const e of engines) {
    const o = new Option(e.label + (e.available ? "" : " — kullanılamıyor"), e.name);
    o.disabled = !e.available;
    sel.add(o);
  }
  if (!engines.find((e) => e.name === settings.engine && e.available)) {
    const first = engines.find((e) => e.available);
    if (first) settings.engine = first.name;
  }
  sel.value = settings.engine;
  fillVoices();
}

function fillVoices() {
  const e = engines.find((x) => x.name === settings.engine);
  $("#engineNote").textContent = e ? e.note : "";
  for (const [id, lang, key] of [["#voiceTr", "tr", "voiceTr"], ["#voiceEn", "en", "voiceEn"]]) {
    const sel = $(id);
    sel.innerHTML = "";
    const vs = (e ? e.voices : []).filter((v) => v.lang === lang);
    const all = vs.length ? vs : (e ? e.voices : []);
    for (const v of all) sel.add(new Option(v.name, v.id));
    if (all.find((v) => v.id === settings[key])) sel.value = settings[key];
    settings[key] = sel.value;
  }
  $("#mode").value = settings.mode;
  $("#speed").value = String(settings.speed);
  store.set("settings", settings);
}

function onSettingsChange() {
  settings.engine = $("#engine").value;
  settings.voiceTr = $("#voiceTr").value;
  settings.voiceEn = $("#voiceEn").value;
  settings.mode = $("#mode").value;
  fillVoices();
  cache.clear();
  if (playing) playCurrent();
}

function audioUrl(ci, ki) {
  const q = new URLSearchParams({ engine: settings.engine, voice_tr: settings.voiceTr,
    voice_en: settings.voiceEn, mode: settings.mode, rate: 1 });
  return `/api/books/${book.id}/audio/${ci}/${ki}?${q}`;
}

// ------------------------------------------------------------------ kitaplık
async function loadLibrary() {
  const list = await fetch("/api/books").then((r) => r.json());
  const ul = $("#library");
  ul.innerHTML = "";
  if (!list.length) ul.innerHTML = '<li class="muted">Henüz kitap yok</li>';
  for (const b of list) {
    const li = document.createElement("li");
    li.className = book && book.id === b.id ? "active" : "";
    li.innerHTML = `<span class="t"></span><span class="muted">${b.page_count} s.</span><button class="del" title="Sil">✕</button>`;
    li.querySelector(".t").textContent = b.title;
    li.onclick = () => openBook(b.id);
    li.querySelector(".del").onclick = async (ev) => {
      ev.stopPropagation();
      if (!confirm(`"${b.title}" silinsin mi?`)) return;
      await fetch(`/api/books/${b.id}`, { method: "DELETE" });
      if (book && book.id === b.id) { book = null; stop(); render(); }
      loadLibrary();
    };
    ul.appendChild(li);
  }
}

async function upload(file) {
  const fd = new FormData();
  fd.append("file", file);
  $("#uploadStatus").textContent = "PDF işleniyor… (büyük veya taranmış PDF'lerde biraz sürebilir)";
  const r = await fetch("/api/books", { method: "POST", body: fd });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { $("#uploadStatus").textContent = j.detail || "Yükleme başarısız"; return; }
  $("#uploadStatus").textContent = "";
  await openBook(j.id);
}

async function openBook(id) {
  stop();
  cache.clear();
  book = await fetch(`/api/books/${id}`).then((r) => r.json());
  const saved = store.get("pos." + id, null) || book.progress || { chapter: 0, chunk: 0 };
  pos = { chapter: Math.min(saved.chapter, book.chapters.length - 1), chunk: saved.chunk };
  store.set("lastBook", id);
  render();
  loadLibrary();
  $("#side").classList.remove("open");
}

// ------------------------------------------------------------------ çizim
function render() {
  $("#empty").hidden = !!book;
  $("#text").hidden = !book;
  $("#chapterSec").hidden = !book;
  $("#bookTitle").textContent = book ? book.title : "Sesli Okuma";
  if (!book) return;
  const ul = $("#chapters");
  ul.innerHTML = "";
  book.chapters.forEach((ch, i) => {
    const li = document.createElement("li");
    li.innerHTML = '<span class="t"></span>';
    li.querySelector(".t").textContent = ch.title;
    li.title = `Sayfa ${ch.start_page + 1}`;
    li.className = i === pos.chapter ? "active" : "";
    li.onclick = () => { goto(i, 0); $("#side").classList.remove("open"); };
    ul.appendChild(li);
  });
  renderChapter();
}

function renderChapter() {
  const ch = book.chapters[pos.chapter];
  const art = $("#text");
  art.innerHTML = "";
  const h = document.createElement("h2");
  h.textContent = ch.title;
  art.appendChild(h);
  let p = document.createElement("p");
  let lastPage = null;
  ch.chunks.forEach((c, ki) => {
    if (c.page !== lastPage) {
      if (p.childNodes.length) { art.appendChild(p); p = document.createElement("p"); }
      const pg = document.createElement("span");
      pg.className = "pg";
      pg.textContent = `— sayfa ${c.page + 1} —`;
      art.appendChild(pg);
      lastPage = c.page;
    }
    const s = document.createElement("span");
    s.className = "c";
    s.dataset.k = ki;
    s.textContent = c.text + " ";
    s.onclick = () => { pos.chunk = ki; playing = true; playCurrent(); };
    s.ondblclick = () => editChunk(ki);
    p.appendChild(s);
    if (c.par_end) { art.appendChild(p); p = document.createElement("p"); }
  });
  if (p.childNodes.length) art.appendChild(p);
  highlight(true);
}

function highlight(scroll) {
  document.querySelectorAll("span.c.cur").forEach((e) => e.classList.remove("cur"));
  const el = document.querySelector(`span.c[data-k="${pos.chunk}"]`);
  if (el) {
    el.classList.add("cur");
    if (scroll) el.scrollIntoView({ block: "center", behavior: "smooth" });
  }
  const total = book.chapters.reduce((a, c) => a + c.chunks.length, 0);
  const done = book.chapters.slice(0, pos.chapter).reduce((a, c) => a + c.chunks.length, 0) + pos.chunk;
  $("#bar").style.width = (100 * done / Math.max(total, 1)).toFixed(2) + "%";
  document.querySelectorAll("#chapters li").forEach((li, i) => li.classList.toggle("active", i === pos.chapter));
  saveProgress();
}

function saveProgress() {
  if (!book) return;
  store.set("pos." + book.id, pos);
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => fetch(`/api/books/${book.id}/progress`, {
    method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(pos) }), 1500);
}

async function editChunk(ki) {
  const c = book.chapters[pos.chapter].chunks[ki];
  const t = prompt("Bu parçanın metnini düzeltin (boş bırakırsanız atlanır):", c.text);
  if (t === null) return;
  await fetch(`/api/books/${book.id}/chunks/${pos.chapter}/${ki}`, {
    method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: t }) });
  c.text = t.trim();
  cache.clear();
  renderChapter();
}

// ------------------------------------------------------------------ oynatma
function fetchChunk(ci, ki) {
  const key = `${ci}/${ki}|${settings.engine}|${settings.voiceTr}|${settings.voiceEn}|${settings.mode}`;
  if (!cache.has(key)) {
    const pr = fetch(audioUrl(ci, ki)).then(async (r) => {
      if (r.status === 204) return null;
      if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.detail || r.statusText); }
      return URL.createObjectURL(await r.blob());
    });
    pr.catch(() => cache.delete(key));
    cache.set(key, pr);
    if (cache.size > 40) cache.delete(cache.keys().next().value);
  }
  return cache.get(key);
}

function nextPos(p) {
  const ch = book.chapters[p.chapter];
  if (p.chunk + 1 < ch.chunks.length) return { chapter: p.chapter, chunk: p.chunk + 1 };
  if (p.chapter + 1 < book.chapters.length) return { chapter: p.chapter + 1, chunk: 0 };
  return null;
}

function prefetch() {
  let p = pos;
  for (let i = 0; i < 3; i++) {
    p = nextPos(p);
    if (!p) break;
    fetchChunk(p.chapter, p.chunk).catch(() => {});
  }
}

let playToken = 0;
async function playCurrent() {
  if (!book) return;
  const token = ++playToken;
  updatePlayBtn();
  highlight(true);
  status("Ses hazırlanıyor…");
  let url;
  try {
    url = await fetchChunk(pos.chapter, pos.chunk);
  } catch (e) {
    if (token !== playToken) return;
    status("Hata: " + e.message);
    playing = false;
    updatePlayBtn();
    return;
  }
  if (token !== playToken || !playing) return;
  status("");
  if (url === null) return advance();
  audio.src = url;
  audio.playbackRate = settings.speed;
  audio.preservesPitch = true;
  try { await audio.play(); } catch (e) { status("Oynatılamadı: " + e.message); }
  prefetch();
  mediaSession();
}

function advance() {
  const n = nextPos(pos);
  if (!n) { playing = false; updatePlayBtn(); status("Kitap bitti 🎉"); return; }
  const chapterChanged = n.chapter !== pos.chapter;
  pos = n;
  if (chapterChanged) render();
  playCurrent();
}

audio.addEventListener("ended", () => { if (playing) advance(); });

function toggle() {
  if (!book) return;
  if (playing) { playing = false; audio.pause(); playToken++; status(""); }
  else {
    playing = true;
    if (audio.src && audio.currentTime > 0 && !audio.ended) { audio.play(); updatePlayBtn(); }
    else playCurrent();
  }
  updatePlayBtn();
}

function stop() { playing = false; playToken++; audio.pause(); audio.removeAttribute("src"); updatePlayBtn(); }

function updatePlayBtn() { $("#play").textContent = playing ? "⏸" : "▶"; }

function goto(ci, ki) {
  if (!book) return;
  ci = Math.max(0, Math.min(ci, book.chapters.length - 1));
  const len = book.chapters[ci].chunks.length;
  ki = Math.max(0, Math.min(ki, len - 1));
  const changed = ci !== pos.chapter;
  pos = { chapter: ci, chunk: ki };
  audio.removeAttribute("src");
  if (changed) render(); else highlight(true);
  if (playing) playCurrent();
}

function step(d) {
  if (!book) return;
  let { chapter, chunk } = pos;
  chunk += d;
  if (chunk < 0 && chapter > 0) { chapter--; chunk = book.chapters[chapter].chunks.length - 1; }
  else if (chunk >= book.chapters[chapter].chunks.length && chapter + 1 < book.chapters.length) { chapter++; chunk = 0; }
  goto(chapter, chunk);
}

function mediaSession() {
  if (!("mediaSession" in navigator)) return;
  navigator.mediaSession.metadata = new MediaMetadata({ title: book.chapters[pos.chapter].title, artist: book.title });
  navigator.mediaSession.setActionHandler("play", toggle);
  navigator.mediaSession.setActionHandler("pause", toggle);
  navigator.mediaSession.setActionHandler("previoustrack", () => step(-1));
  navigator.mediaSession.setActionHandler("nexttrack", () => step(1));
}

// ------------------------------------------------------------------ dışa aktarma
async function startExport() {
  const scope = document.querySelector('input[name="scope"]:checked').value;
  const body = { engine: settings.engine, voice_tr: settings.voiceTr, voice_en: settings.voiceEn,
    mode: settings.mode, rate: Number(settings.speed),
    chapters: scope === "chapter" ? [pos.chapter] : null, single_file: scope !== "split" };
  $("#exportLinks").innerHTML = "";
  const r = await fetch(`/api/books/${book.id}/export`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const { job } = await r.json();
  const poll = async () => {
    const j = await fetch(`/api/jobs/${job}`).then((r) => r.json());
    $("#exportProg").textContent = j.status === "error" ? "Hata: " + j.error
      : `${j.done} / ${j.total} parça seslendirildi` + (j.status === "done" ? " — hazır!" : "…");
    if (j.status === "running") return setTimeout(poll, 1000);
    if (j.status === "done") {
      for (const f of j.files) {
        const a = document.createElement("a");
        a.href = `/api/exports/${book.id}/${encodeURIComponent(f)}`;
        a.textContent = "⬇ " + f;
        a.download = f;
        $("#exportLinks").appendChild(a);
      }
    }
  };
  poll();
}

// ------------------------------------------------------------------ olaylar
$("#fileInput").onchange = (e) => { if (e.target.files[0]) upload(e.target.files[0]); e.target.value = ""; };
$("#play").onclick = toggle;
$("#prev").onclick = () => step(-1);
$("#next").onclick = () => step(1);
$("#prevCh").onclick = () => book && goto(pos.chapter - (pos.chunk > 0 ? 0 : 1), 0);
$("#nextCh").onclick = () => book && goto(pos.chapter + 1, 0);
$("#speed").onchange = (e) => { settings.speed = Number(e.target.value); audio.playbackRate = settings.speed; store.set("settings", settings); };
$("#menuBtn").onclick = () => $("#side").classList.toggle("open");
$("#settingsBtn").onclick = () => $("#settings").showModal();
for (const id of ["#engine", "#voiceTr", "#voiceEn", "#mode"]) $(id).onchange = onSettingsChange;
$("#testVoice").onclick = async () => {
  if (book) { playing = true; playCurrent(); $("#settings").close(); }
  else alert("Önce bir kitap açın.");
};
$("#exportBtn").onclick = () => { if (book) { $("#exportProg").textContent = ""; $("#exportLinks").innerHTML = ""; $("#exportDlg").showModal(); } };
$("#startExport").onclick = startExport;
document.addEventListener("keydown", (e) => {
  if (e.target.matches("input, select, textarea") || document.querySelector("dialog[open]")) return;
  if (e.code === "Space") { e.preventDefault(); toggle(); }
  else if (e.code === "ArrowRight") step(1);
  else if (e.code === "ArrowLeft") step(-1);
});
// sürükle bırak
document.addEventListener("dragover", (e) => e.preventDefault());
document.addEventListener("drop", (e) => {
  e.preventDefault();
  const f = [...e.dataTransfer.files].find((f) => f.name.toLowerCase().endsWith(".pdf"));
  if (f) upload(f);
});

(async () => {
  await loadEngines();
  await loadLibrary();
  const last = store.get("lastBook", null);
  if (last) openBook(last).catch(() => {});
})();
