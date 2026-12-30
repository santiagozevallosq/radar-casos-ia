import { initializeApp } from "https://www.gstatic.com/firebasejs/11.6.0/firebase-app.js";
import {
  getAuth,
  GoogleAuthProvider,
  onAuthStateChanged,
  signInWithPopup,
  signOut,
} from "https://www.gstatic.com/firebasejs/11.6.0/firebase-auth.js";
import {
  collection,
  deleteDoc,
  doc,
  getFirestore,
  onSnapshot,
  setDoc,
} from "https://www.gstatic.com/firebasejs/11.6.0/firebase-firestore.js";

const state = {
  kind: "todos",
  scope: "todos",
  industry: "todas",
  pattern: "todos",
  profile: "todos",
  tool: "todas",
  onlyBookmarks: false,
  search: "",
  stats: null,
  allItems: [],
  items: [],
  currentModalItem: null,
  user: null,
  bookmarks: new Set(),
};

let auth = null;
let fsDb = null;
let unsubBookmarks = null;

const KIND_LABELS = {
  youtube: "YouTube",
  blog: "Blog",
  news: "Noticia",
};

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatRelativeTime(iso) {
  if (!iso) return "Sin fecha";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const diffMin = Math.round((Date.now() - d.getTime()) / 60000);
  if (diffMin < 2) return "Hace instantes";
  if (diffMin < 60) return `Hace ${diffMin} min`;
  const diffH = Math.round(diffMin / 60);
  if (diffH < 24) return `Hace ${diffH} h`;
  return d.toLocaleDateString("es-PE", { day: "2-digit", month: "short" });
}

function handleFirestoreError(error, operationType, path) {
  const u = auth?.currentUser;
  const errInfo = {
    error: error instanceof Error ? error.message : String(error),
    operationType,
    path,
    authInfo: {
      userId: u?.uid || null,
      email: u?.email || null,
      emailVerified: u?.emailVerified || null,
      isAnonymous: u?.isAnonymous || null,
      tenantId: u?.tenantId || null,
      providerInfo: (u?.providerData || []).map((p) => ({
        providerId: p.providerId,
        email: p.email,
      })),
    },
  };
  console.error("Firestore Error: ", JSON.stringify(errInfo));
  showAuthBanner("No se pudieron sincronizar tus favoritos. Verifica tu sesión e intenta nuevamente.");
}

function showAuthBanner(msg) {
  const banner = document.getElementById("auth-alert");
  const text = document.getElementById("auth-alert-text");
  const openLink = document.getElementById("auth-open-browser");
  const standaloneUrl = new URL(window.location.href);
  if (standaloneUrl.hostname === "127.0.0.1") standaloneUrl.hostname = "localhost";
  text.textContent = msg;
  openLink.href = standaloneUrl.toString();
  banner.classList.remove("hidden");
}

function hideAuthBanner() {
  document.getElementById("auth-alert").classList.add("hidden");
}

async function initFirebase() {
  try {
    const res = await fetch("/api/firebase-config");
    if (!res.ok) return;
    const cfg = await res.json();
    if (!cfg || !cfg.apiKey || !cfg.projectId) return;

    const app = initializeApp(cfg);
    auth = getAuth(app);
    fsDb = getFirestore(app, cfg.firestoreDatabaseId || "radar-ia-db");

    onAuthStateChanged(auth, (user) => {
      state.user = user;
      if (unsubBookmarks) {
        unsubBookmarks();
        unsubBookmarks = null;
      }
      state.bookmarks = new Set();
      updateAuthUI();

      if (!user) {
        applyFilters();
        return;
      }

      const bCol = collection(fsDb, "users", user.uid, "bookmarks");
      unsubBookmarks = onSnapshot(
        bCol,
        (snap) => {
          const next = new Set();
          snap.forEach((d) => next.add(d.id));
          state.bookmarks = next;
          updateAuthUI();
          applyFilters();
          if (state.currentModalItem) updateModalBookmarkButton(state.currentModalItem.uid);
        },
        (err) => handleFirestoreError(err, "list", `users/${user.uid}/bookmarks`)
      );
    });
  } catch (err) {
    console.warn("Firebase no disponible en este entorno:", err);
  }
}

function updateAuthUI() {
  const btn = document.getElementById("btn-auth-text");
  const statCount = document.getElementById("stat-bookmarks");
  const statNote = document.getElementById("stat-bookmarks-note");
  statCount.textContent = state.bookmarks.size;

  if (state.user) {
    const shortName = (state.user.displayName || state.user.email || "Usuario").split(" ")[0];
    btn.textContent = `${shortName} · Salir`;
    statNote.textContent = "Sincronizados en tu cuenta";
  } else {
    btn.textContent = "Iniciar sesión con Google";
    statNote.textContent = "Inicia sesión para guardar";
  }
}

async function ensureSignedIn() {
  if (!auth) {
    showAuthBanner("Firebase Auth no está inicializado en esta vista.");
    return null;
  }
  if (auth.currentUser) return auth.currentUser;

  // Normalizar 127.0.0.1 a localhost para Firebase Auth
  const standaloneUrl = new URL(window.location.href);
  if (standaloneUrl.hostname === "127.0.0.1") {
    standaloneUrl.hostname = "localhost";
    window.location.replace(standaloneUrl.toString());
    return null;
  }

  if (window.self !== window.top) {
    showAuthBanner("El inicio de sesión con Google requiere abrir la app en una pestaña del navegador.");
  }

  try {
    hideAuthBanner();
    const res = await signInWithPopup(auth, new GoogleAuthProvider());
    return res.user;
  } catch (err) {
    const code = err?.code || "";
    if (
      code === "auth/popup-blocked" ||
      code === "auth/popup-closed-by-user" ||
      code === "auth/cancelled-popup-request" ||
      code === "auth/unauthorized-domain"
    ) {
      showAuthBanner("No se pudo abrir la ventana de Google Sign-In aquí. Ábrelo en una pestaña del navegador.");
    } else {
      showAuthBanner(`Error al iniciar sesión: ${err?.message || code}`);
    }
    return null;
  }
}

async function toggleBookmark(item) {
  const user = await ensureSignedIn();
  if (!user || !fsDb) return;

  const refPath = `users/${user.uid}/bookmarks/${item.uid}`;
  const ref = doc(fsDb, "users", user.uid, "bookmarks", item.uid);

  try {
    if (state.bookmarks.has(item.uid)) {
      await deleteDoc(ref);
    } else {
      await setDoc(ref, {
        uid: user.uid,
        itemId: item.uid,
        title: String(item.title || "").slice(0, 300),
        url: String(item.url || "").slice(0, 2048),
        sourceName: String(item.source_name || "").slice(0, 120),
        kind: item.kind || "blog",
        savedAt: new Date().toISOString(),
      });
    }
  } catch (err) {
    handleFirestoreError(err, state.bookmarks.has(item.uid) ? "delete" : "write", refPath);
  }
}

async function fetchStats() {
  const res = await fetch("/api/stats");
  if (!res.ok) throw new Error("Error cargando estadísticas");
  state.stats = await res.json();
  renderStats();
  renderPatternSelect();
  renderIndustryChips();
  renderToolsCloud();
  renderSources();
}

async function fetchItems() {
  const res = await fetch("/api/items?limit=250");
  if (!res.ok) throw new Error("Error cargando casos de uso");
  const data = await res.json();
  state.allItems = data.items || [];
  applyFilters();
}

function applyFilters() {
  const q = state.search.trim().toLowerCase();
  state.items = state.allItems.filter((it) => {
    if (state.kind !== "todos" && it.kind !== state.kind) return false;
    if (state.scope !== "todos" && it.scope !== state.scope) return false;
    if (state.industry !== "todas" && it.industry !== state.industry) return false;
    if (state.pattern !== "todos" && it.pattern !== state.pattern) return false;
    if (state.profile !== "todos" && it.profile !== state.profile) return false;
    if (state.tool !== "todas" && !(it.tools || []).includes(state.tool)) return false;
    if (state.onlyBookmarks && !state.bookmarks.has(it.uid)) return false;
    if (q) {
      const hay = `${it.title} ${it.summary} ${it.excerpt} ${it.source_name} ${it.industry_label} ${it.pattern_label} ${(it.tools || []).join(" ")}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
  renderItems();
}

function renderStats() {
  const s = state.stats;
  if (!s) return;
  document.getElementById("stat-total").textContent = s.total_items;
  document.getElementById("stat-youtube").textContent = s.youtube_count;
  document.getElementById("stat-peru").textContent = s.peru_latam_count;
  document.getElementById("stat-global").textContent = `${s.global_count} globales`;
  document.getElementById("last-sync-time").textContent = s.last_sync?.ran_at
    ? formatRelativeTime(s.last_sync.ran_at)
    : "Sin sincronizar";
}

function renderPatternSelect() {
  const sel = document.getElementById("filter-pattern");
  const counts = Object.fromEntries((state.stats?.by_pattern || []).map((p) => [p.id, p.count]));
  sel.innerHTML = `<option value="todos">Todos los patrones</option>`;
  for (const p of state.stats?.patterns_catalog || []) {
    const opt = document.createElement("option");
    opt.value = p.id;
    opt.textContent = `${p.label} (${counts[p.id] || 0})`;
    sel.appendChild(opt);
  }
  sel.value = state.pattern;
}

function renderIndustryChips() {
  const wrap = document.getElementById("industry-chips");
  const counts = Object.fromEntries((state.stats?.by_industry || []).map((i) => [i.id, i.count]));
  wrap.innerHTML = "";

  const allBtn = document.createElement("button");
  allBtn.type = "button";
  allBtn.className = `chip ${state.industry === "todas" ? "active" : ""}`;
  allBtn.textContent = `Todas (${state.stats?.total_items || 0})`;
  allBtn.addEventListener("click", () => {
    state.industry = "todas";
    renderIndustryChips();
    applyFilters();
  });
  wrap.appendChild(allBtn);

  for (const ind of state.stats?.industries_catalog || []) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `chip ${state.industry === ind.id ? "active" : ""}`;
    btn.textContent = `${ind.label} (${counts[ind.id] || 0})`;
    btn.addEventListener("click", () => {
      state.industry = ind.id;
      renderIndustryChips();
      applyFilters();
    });
    wrap.appendChild(btn);
  }
}

function renderToolsCloud() {
  const wrap = document.getElementById("tools-cloud");
  const clearBtn = document.getElementById("btn-clear-tool");
  clearBtn.classList.toggle("hidden", state.tool === "todas");

  const tools = state.stats?.top_tools || [];
  if (!tools.length) {
    wrap.innerHTML = `<span class="panel-desc">Sin herramientas detectadas aún.</span>`;
    return;
  }

  wrap.innerHTML = tools
    .map(
      (t) =>
        `<button type="button" class="tool-pill ${state.tool === t.name ? "active" : ""}" data-tool="${escapeHtml(t.name)}">${escapeHtml(t.name)} · ${t.count}</button>`
    )
    .join("");

  wrap.querySelectorAll(".tool-pill").forEach((el) => {
    el.addEventListener("click", () => {
      const name = el.getAttribute("data-tool");
      state.tool = state.tool === name ? "todas" : name;
      renderToolsCloud();
      applyFilters();
    });
  });
}

function renderSources() {
  const list = document.getElementById("sources-list");
  const sources = [...(state.stats?.sources || [])].sort((a, b) => b.item_count - a.item_count);
  list.innerHTML = sources
    .map(
      (s) => `
      <li class="source-row">
        <div class="source-meta">
          <span class="source-name">${escapeHtml(s.name)}</span>
          <span class="source-sub">${s.scope === "peru_latam" ? "Perú / Latam" : "Global"} · ${s.item_count} ítems</span>
        </div>
        <span class="kind-tag kind-${escapeHtml(s.kind)}">${KIND_LABELS[s.kind] || s.kind}</span>
      </li>`
    )
    .join("");
}

function renderItems() {
  const grid = document.getElementById("items-grid");
  const titleEl = document.getElementById("feed-title");
  const metaEl = document.getElementById("feed-meta");

  titleEl.textContent = state.onlyBookmarks ? "Mis casos de uso favoritos" : "Casos de uso recientes";
  metaEl.textContent = `Mostrando ${state.items.length} caso(s) de uso de IA.`;

  if (!state.items.length) {
    grid.innerHTML = `
      <div class="empty-state">
        <p><strong>No hay resultados con los filtros actuales.</strong></p>
        <p>${state.onlyBookmarks ? "Guarda casos de uso con el botón ★ Guardar para armar tu biblioteca." : "Prueba quitando algún filtro o cambiando el alcance."}</p>
      </div>`;
    return;
  }

  grid.innerHTML = state.items
    .map((it) => {
      const isSaved = state.bookmarks.has(it.uid);
      const thumbHtml = it.thumbnail_url
        ? `<div class="card-thumb-wrap">
             <img class="card-thumb" src="${escapeHtml(it.thumbnail_url)}" alt="" loading="lazy" />
             <span class="play-pill">▶ Video YouTube</span>
           </div>`
        : "";

      const toolsHtml = (it.tools || []).length
        ? `<div class="tools-row">${it.tools
            .slice(0, 4)
            .map((t) => `<span class="tool-chip">${escapeHtml(t)}</span>`)
            .join("")}</div>`
        : "";

      return `
        <article class="usecase-card" data-uid="${escapeHtml(it.uid)}">
          ${thumbHtml}
          <div class="card-body">
            <div class="card-top">
              <div class="card-badges">
                <span class="kind-tag kind-${escapeHtml(it.kind)}">${KIND_LABELS[it.kind] || it.kind}</span>
                <span class="scope-pill scope-${escapeHtml(it.scope)}">${it.scope === "peru_latam" ? "Perú / Latam" : "Global"}</span>
              </div>
              <time class="card-time">${formatRelativeTime(it.published_at)}</time>
            </div>
            <h3 class="card-title">${escapeHtml(it.title)}</h3>
            <p class="card-summary">${escapeHtml(it.summary)}</p>
            ${toolsHtml}
            <div class="card-footer">
              <span class="card-source">${escapeHtml(it.source_name)} · ${escapeHtml(it.pattern_label)}</span>
              <button type="button" class="btn-save ${isSaved ? "saved" : ""}" data-save="${escapeHtml(it.uid)}">
                ${isSaved ? "★ Guardado" : "☆ Guardar"}
              </button>
            </div>
          </div>
        </article>`;
    })
    .join("");

  grid.querySelectorAll(".usecase-card").forEach((card) => {
    card.addEventListener("click", () => {
      const uid = card.getAttribute("data-uid");
      const item = state.items.find((x) => x.uid === uid);
      if (item) openModal(item);
    });
  });

  grid.querySelectorAll("[data-save]").forEach((btn) => {
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      const uid = btn.getAttribute("data-save");
      const item = state.allItems.find((x) => x.uid === uid);
      if (item) toggleBookmark(item);
    });
  });
}

function updateModalBookmarkButton(uid) {
  const btn = document.getElementById("modal-bookmark-btn");
  const isSaved = state.bookmarks.has(uid);
  btn.classList.toggle("saved", isSaved);
  btn.textContent = isSaved ? "★ Guardado en favoritos" : "☆ Guardar en favoritos";
}

function openModal(item) {
  state.currentModalItem = item;
  const modal = document.getElementById("item-modal");
  document.getElementById("modal-kicker").textContent = `${item.industry_label} — ${item.pattern_label}`;
  document.getElementById("modal-title").textContent = item.title;
  document.getElementById("modal-excerpt").textContent = item.excerpt || item.summary;
  document.getElementById("modal-source-link").href = item.url;

  const videoWrap = document.getElementById("modal-video-wrap");
  if (item.youtube_id) {
    videoWrap.innerHTML = `<iframe src="https://www.youtube.com/embed/${encodeURIComponent(item.youtube_id)}" title="${escapeHtml(item.title)}" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>`;
    videoWrap.classList.remove("hidden");
  } else {
    videoWrap.innerHTML = "";
    videoWrap.classList.add("hidden");
  }

  document.getElementById("modal-badges").innerHTML = `
    <span class="kind-tag kind-${escapeHtml(item.kind)}">${KIND_LABELS[item.kind] || item.kind}</span>
    <span class="scope-pill scope-${escapeHtml(item.scope)}">${item.scope === "peru_latam" ? "Perú / Latam" : "Global"}</span>
    <span class="scope-pill">${escapeHtml(item.profile_label)}</span>
    <span class="scope-pill">${escapeHtml(item.source_name)}</span>
  `;

  const toolsWrap = document.getElementById("modal-tools-wrap");
  const tools = item.tools || [];
  document.getElementById("modal-tools").innerHTML = tools
    .map((t) => `<span class="tool-chip">${escapeHtml(t)}</span>`)
    .join("");
  toolsWrap.classList.toggle("hidden", tools.length === 0);

  updateModalBookmarkButton(item.uid);
  modal.classList.remove("hidden");
}

function closeModal() {
  state.currentModalItem = null;
  document.getElementById("modal-video-wrap").innerHTML = "";
  document.getElementById("item-modal").classList.add("hidden");
}

function bindEvents() {
  let timer = null;
  document.getElementById("filter-search").addEventListener("input", (e) => {
    state.search = e.target.value;
    clearTimeout(timer);
    timer = setTimeout(applyFilters, 150);
  });

  document.getElementById("filter-scope").addEventListener("change", (e) => {
    state.scope = e.target.value;
    applyFilters();
  });

  document.getElementById("filter-profile").addEventListener("change", (e) => {
    state.profile = e.target.value;
    applyFilters();
  });

  document.getElementById("filter-pattern").addEventListener("change", (e) => {
    state.pattern = e.target.value;
    applyFilters();
  });

  document.getElementById("btn-clear-tool").addEventListener("click", () => {
    state.tool = "todas";
    renderToolsCloud();
    applyFilters();
  });

  document.getElementById("btn-only-bookmarks").addEventListener("click", async (e) => {
    if (!state.onlyBookmarks && !state.user) {
      await ensureSignedIn();
      if (!auth?.currentUser) return;
    }
    state.onlyBookmarks = !state.onlyBookmarks;
    e.currentTarget.classList.toggle("active", state.onlyBookmarks);
    applyFilters();
  });

  document.querySelectorAll(".toggle-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".toggle-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.kind = btn.getAttribute("data-kind");
      applyFilters();
    });
  });

  document.getElementById("btn-auth").addEventListener("click", async () => {
    if (state.user && auth) {
      await signOut(auth);
      state.onlyBookmarks = false;
      document.getElementById("btn-only-bookmarks").classList.remove("active");
    } else {
      await ensureSignedIn();
    }
  });

  document.getElementById("btn-refresh").addEventListener("click", async () => {
    const btn = document.getElementById("btn-refresh");
    const txt = document.getElementById("btn-refresh-text");
    btn.disabled = true;
    txt.textContent = "Actualizando...";
    try {
      await fetch("/api/refresh", { method: "POST" });
      await fetchStats();
      await fetchItems();
    } finally {
      btn.disabled = false;
      txt.textContent = "Actualizar";
    }
  });

  document.getElementById("modal-bookmark-btn").addEventListener("click", () => {
    if (state.currentModalItem) toggleBookmark(state.currentModalItem);
  });

  document.getElementById("modal-close").addEventListener("click", closeModal);
  document.getElementById("item-modal").addEventListener("click", (e) => {
    if (e.target.id === "item-modal") closeModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeModal();
  });
}

async function init() {
  bindEvents();
  initFirebase();
  try {
    await fetchStats();
    await fetchItems();
  } catch (err) {
    document.getElementById("items-grid").innerHTML = `
      <div class="empty-state">
        <p><strong>No se pudo conectar con la API del radar.</strong></p>
        <p>${escapeHtml(err.message)}</p>
      </div>`;
  }
}

init();
