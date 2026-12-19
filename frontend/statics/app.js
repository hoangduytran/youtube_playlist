"use strict";

const DEFAULT_CHANNEL = "@willhdq";
const STORAGE = {
  apiKey: "playlistReview.apiKey",
  pageSize: "playlistReview.pageSize",
  source: "playlistReview.source",
  titleLanguage: "playlistReview.titleLanguage",
  translateActive: "playlistReview.translateActive",
  workspaceCache: "playlistReview.workspaceCache"
};
const WORKSPACE_CACHE_VERSION = 1;
const PLAYLIST_WATCH_INTERVAL_MS = 30000;
const TITLE_LANGUAGES = ["original", "en", "vi"];

const state = {
  source: localStorage.getItem(STORAGE.source) || "public",
  apiKey: localStorage.getItem(STORAGE.apiKey) || "",
  serverHasApiKey: false,
  serverHasClientSecret: false,
  serverHasSessionSecret: false,
  serverAuthorized: false,
  oauthRedirectUri: "",
  currentChannel: null,
  playlists: [],
  playlistFilter: "",
  playlistSortField: "title",
  playlistSortDir: "asc",
  currentPlaylist: null,
  items: [],
  filteredItems: [],
  nextItemPageToken: "",
  itemTotal: 0,
  pageIndex: 0,
  pageSize: Number(localStorage.getItem(STORAGE.pageSize) || "50"),
  query: "",
  reviewFilter: "all",
  sortBy: "title",
  sortDir: "asc",
  loadSequence: 0,
  abortController: null,
  isAutoLoading: false,
  isLoadingItems: false,
  watchTimer: null,
  videoCacheByPlaylist: {},
  cacheAvailable: true,
  titleLanguage: TITLE_LANGUAGES.includes(localStorage.getItem(STORAGE.titleLanguage))
    ? localStorage.getItem(STORAGE.titleLanguage)
    : "original",
  // Set by the Translate button; while on, newly shown pages translate automatically.
  translateActive: localStorage.getItem(STORAGE.translateActive) === "true",
  titleTranslations: { en: {}, vi: {} },
  pendingTitleTranslations: new Set(),
  fullTranslationRunning: false,
  visibleTranslationPending: 0,
  titleTranslationResumeTimer: null,
  titleTranslationPausedUntil: 0,
  toastTimer: null
};

const els = {};

document.addEventListener("DOMContentLoaded", init);
window.addEventListener("load", refreshIcons);

async function init() {
  cacheElements();
  hydrateControls();
  bindEvents();
  setSource(state.source);
  if (!restoreWorkspaceCache()) {
    renderPlaylists();
    applyVideoFilters();
  }
  refreshIcons();
  await loadServerSettings();
  startPlaylistWatcher();
}

function cacheElements() {
  Object.assign(els, {
    authState: document.getElementById("auth-state"),
    settingsForm: document.getElementById("settings-form"),
    apiKey: document.getElementById("api-key"),
    connectGoogle: document.getElementById("connect-google"),
    disconnectGoogle: document.getElementById("disconnect-google"),
    sourceForm: document.getElementById("source-form"),
    sourceHeading: document.getElementById("source-form-heading"),
    sourceButtons: Array.from(document.querySelectorAll("[data-source]")),
    channelField: document.getElementById("channel-field"),
    channelInput: document.getElementById("channel-input"),
    playlistField: document.getElementById("playlist-field"),
    playlistInput: document.getElementById("playlist-input"),
    loadSource: document.getElementById("load-source"),
    playlistSearch: document.getElementById("playlist-search"),
    playlistSortField: document.getElementById("playlist-sort-field"),
    playlistSortDir: document.getElementById("playlist-sort-dir"),
    workspaceTitle: document.getElementById("workspace-title"),
    sourceStatus: document.getElementById("source-status"),
    channelLink: document.getElementById("channel-link"),
    refreshSource: document.getElementById("refresh-source"),
    playlistsHeading: document.getElementById("playlists-heading"),
    playlistCount: document.getElementById("playlist-count"),
    playlistList: document.getElementById("playlist-list"),
    playlistMeta: document.getElementById("playlist-meta"),
    videosHeading: document.getElementById("videos-heading"),
    loadProgress: document.getElementById("load-progress"),
    progressBar: document.getElementById("progress-bar"),
    openPlaylist: document.getElementById("open-playlist"),
    refreshList: document.getElementById("refresh-list"),
    loadAll: document.getElementById("load-all"),
    stopLoad: document.getElementById("stop-load"),
    exportCsv: document.getElementById("export-csv"),
    videoSearch: document.getElementById("video-search"),
    videoSortField: document.getElementById("video-sort-field"),
    videoSortDir: document.getElementById("video-sort-dir"),
    reviewFilter: document.getElementById("review-filter"),
    titleLanguage: document.getElementById("title-language"),
    translateTitles: document.getElementById("translate-titles"),
    pageSize: document.getElementById("page-size"),
    firstPage: document.getElementById("first-page"),
    prevPage: document.getElementById("prev-page"),
    pageNumber: document.getElementById("page-number"),
    nextPage: document.getElementById("next-page"),
    lastPage: document.getElementById("last-page"),
    pageState: document.getElementById("page-state"),
    tableBody: document.getElementById("video-table-body"),
    sortButtons: Array.from(document.querySelectorAll("[data-sort]")),
    toast: document.getElementById("toast")
  });
}

function hydrateControls() {
  els.apiKey.value = state.apiKey;
  els.channelInput.value = DEFAULT_CHANNEL;
  els.pageSize.value = String(state.pageSize);
  els.titleLanguage.value = state.titleLanguage;
  syncTranslateButton();
  updateAuthState();
}

function bindEvents() {
  els.settingsForm.addEventListener("submit", (event) => {
    event.preventDefault();
    saveSettings();
    toast("Settings saved.");
  });

  els.connectGoogle.addEventListener("click", async () => {
    saveSettings();
    window.location.href = "/login";
  });

  els.disconnectGoogle.addEventListener("click", () => {
    window.location.href = "/logout";
  });

  els.sourceButtons.forEach((button) => {
    button.addEventListener("click", () => setSource(button.dataset.source));
  });

  els.sourceForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    await loadCurrentSource();
  });

  els.refreshSource.addEventListener("click", loadCurrentSource);

  els.playlistSearch.addEventListener("input", () => {
    state.playlistFilter = els.playlistSearch.value.trim().toLowerCase();
    renderPlaylists();
  });

  els.playlistSortField.addEventListener("change", () => {
    state.playlistSortField = els.playlistSortField.value;
    renderPlaylists();
  });

  els.playlistSortDir.addEventListener("change", () => {
    state.playlistSortDir = els.playlistSortDir.value;
    renderPlaylists();
  });

  els.playlistList.addEventListener("click", async (event) => {
    const openButton = event.target.closest("[data-open-playlist]");
    if (!openButton) return;
    const playlist = state.playlists.find((item) => item.id === openButton.dataset.openPlaylist);
    if (playlist) await openPlaylist(playlist);
  });

  els.loadAll.addEventListener("click", async () => {
    await autoLoadItems(state.loadSequence);
  });

  els.refreshList.addEventListener("click", async () => {
    logRefreshStatus("manual", "Refresh list button pressed", {
      playlist: state.currentPlaylist?.title || "",
      playlistId: state.currentPlaylist?.id || "",
      loadedItems: state.items.length,
      knownTotal: knownPlaylistTotal(state.items.length) || "unknown",
      isBusy: state.isAutoLoading || state.isLoadingItems,
    });
    if (!state.currentPlaylist) {
      toast("Open a playlist first.");
      return;
    }

    try {
      await refreshCurrentPlaylistItems({
        allowInitialFullLoad: false,
        forceScanWhenIncomplete: true,
        forceServerScan: true,
        trigger: "manual",
      });
    } catch (error) {
      showError(error);
    }
  });

  els.stopLoad.addEventListener("click", () => {
    stopCurrentLoad();
    toast("Loading stopped.");
  });

  els.exportCsv.addEventListener("click", exportCsv);

  els.videoSearch.addEventListener("input", () => {
    state.query = searchText(els.videoSearch.value.trim());
    state.pageIndex = 0;
    applyVideoFilters();
  });

  els.videoSortField.addEventListener("change", () => {
    state.sortBy = els.videoSortField.value;
    state.pageIndex = 0;
    applyVideoFilters();
  });

  els.videoSortDir.addEventListener("change", () => {
    state.sortDir = els.videoSortDir.value;
    state.pageIndex = 0;
    applyVideoFilters();
  });

  els.reviewFilter.addEventListener("change", () => {
    state.reviewFilter = els.reviewFilter.value;
    state.pageIndex = 0;
    applyVideoFilters();
  });

  els.titleLanguage.addEventListener("change", () => {
    state.titleLanguage = els.titleLanguage.value;
    localStorage.setItem(STORAGE.titleLanguage, state.titleLanguage);
    if (state.titleLanguage === "original") setTranslateActive(false);
    syncTranslateButton();
    applyVideoFilters();
  });

  els.translateTitles.addEventListener("click", () => {
    if (state.titleLanguage === "original") {
      state.titleLanguage = "en";
      els.titleLanguage.value = "en";
      localStorage.setItem(STORAGE.titleLanguage, "en");
    }
    state.titleTranslationPausedUntil = 0;
    setTranslateActive(true);
    syncTranslateButton();
    applyVideoFilters();
  });

  els.pageSize.addEventListener("change", () => {
    state.pageSize = Number(els.pageSize.value);
    localStorage.setItem(STORAGE.pageSize, String(state.pageSize));
    state.pageIndex = 0;
    renderVideoTable();
  });

  els.firstPage.addEventListener("click", () => {
    goToVideoPage(0);
  });

  els.prevPage.addEventListener("click", () => {
    goToVideoPage(state.pageIndex - 1);
  });

  els.pageNumber.addEventListener("change", goToEnteredVideoPage);

  els.pageNumber.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    goToEnteredVideoPage();
    els.pageNumber.select();
  });

  els.nextPage.addEventListener("click", () => {
    goToVideoPage(state.pageIndex + 1);
  });

  els.lastPage.addEventListener("click", () => {
    goToVideoPage(getTotalPages() - 1);
  });

  els.sortButtons.forEach((button) => {
    button.addEventListener("click", () => {
      const nextSort = button.dataset.sort;
      if (state.sortBy === nextSort) {
        state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
      } else {
        state.sortBy = nextSort;
        state.sortDir = nextSort === "publishedAt" ? "desc" : "asc";
      }
      syncVideoSortControls();
      applyVideoFilters();
    });
  });

  els.tableBody.addEventListener("change", (event) => {
    const checkbox = event.target.closest("[data-review-video]");
    if (!checkbox || !state.currentPlaylist) return;
    setReviewed(state.currentPlaylist.id, checkbox.dataset.reviewVideo, checkbox.checked);
    if (state.reviewFilter !== "all") applyVideoFilters();
    updateProgress();
  });
}

async function loadServerSettings() {
  try {
    const settings = await apiGet("/api/settings");
    const auth = await apiGet("/api/auth/status");
    state.serverHasApiKey = Boolean(settings.has_api_key);
    state.serverHasClientSecret = Boolean(settings.has_client_secret);
    state.serverHasSessionSecret = Boolean(settings.has_session_secret);
    state.oauthRedirectUri = settings.oauth_redirect_uri || "";
    state.serverAuthorized = Boolean(auth.authorized);
    updateAuthState();
    if (state.serverAuthorized) {
      els.sourceStatus.textContent = "Local OAuth connected";
    } else if (state.serverHasApiKey) {
      els.sourceStatus.textContent = "Server API key ready";
    }
  } catch (error) {
    els.sourceStatus.textContent = "Server offline";
  }
}

function startPlaylistWatcher() {
  if (state.watchTimer) window.clearInterval(state.watchTimer);
  state.watchTimer = window.setInterval(checkCurrentPlaylistForUpdates, PLAYLIST_WATCH_INTERVAL_MS);
  logRefreshStatus("watcher", "started 30-second YouTube check timer", {
    intervalSeconds: PLAYLIST_WATCH_INTERVAL_MS / 1000,
  });
}

async function checkCurrentPlaylistForUpdates() {
  const skipReason = playlistWatcherSkipReason();
  logRefreshStatus("watcher", "30-second check tick", {
    playlist: state.currentPlaylist?.title || "",
    playlistId: state.currentPlaylist?.id || "",
    loadedItems: state.items.length,
    knownTotal: knownPlaylistTotal(state.items.length) || "unknown",
    latestAdded: formatLogDate(latestAddedTime(state.items)),
    skipReason,
  });
  if (skipReason) return;

  try {
    await refreshCurrentPlaylistItems({
      allowInitialFullLoad: false,
      trigger: "watcher",
    });
  } catch (error) {
    els.sourceStatus.textContent = error.message || "Playlist watcher check failed";
  }
}

function playlistWatcherSkipReason() {
  if (!state.currentPlaylist) return "no playlist open";
  if (!state.items.length) return "no local playlist items loaded";
  if (state.isAutoLoading || state.isLoadingItems) return "playlist load already running";
  return "";
}

function saveSettings() {
  state.apiKey = els.apiKey.value.trim();
  localStorage.setItem(STORAGE.apiKey, state.apiKey);
  updateAuthState();
}

function restoreWorkspaceCache() {
  const cache = readWorkspaceCache();
  if (!cache) return false;

  state.source = cache.source || state.source;
  els.channelInput.value = cache.channelInput || DEFAULT_CHANNEL;
  els.playlistInput.value = cache.playlistInput || "";
  setSource(state.source);

  state.currentChannel = cache.currentChannel || null;
  state.playlists = Array.isArray(cache.playlists) ? cache.playlists : [];
  state.videoCacheByPlaylist = normalizeVideoCache(cache.videoCacheByPlaylist);
  state.currentPlaylist = state.playlists.find((playlist) => playlist.id === cache.currentPlaylistId) || null;

  const cachedVideos = state.currentPlaylist ? state.videoCacheByPlaylist[state.currentPlaylist.id] : null;
  state.items = cachedVideos?.items || [];
  state.nextItemPageToken = cachedVideos?.nextItemPageToken || "";
  state.itemTotal = cachedVideos?.itemTotal || state.currentPlaylist?.itemCount || state.items.length;
  state.pageIndex = Number.isFinite(Number(cache.pageIndex)) ? Number(cache.pageIndex) : 0;

  updateChannelUi(state.currentChannel);
  updatePlaylistHeader();
  renderPlaylists();
  applyVideoFilters();
  setItemButtons();
  updateProgress();
  els.sourceStatus.textContent = state.playlists.length ? `${state.playlists.length} playlists cached` : "Ready";
  return true;
}

function readWorkspaceCache() {
  try {
    const cache = JSON.parse(localStorage.getItem(STORAGE.workspaceCache) || "null");
    if (!cache || cache.version !== WORKSPACE_CACHE_VERSION) return null;
    return cache;
  } catch (error) {
    localStorage.removeItem(STORAGE.workspaceCache);
    return null;
  }
}

function saveWorkspaceCache() {
  if (!state.cacheAvailable) return;
  cacheCurrentVideoItems();

  const cache = {
    version: WORKSPACE_CACHE_VERSION,
    source: state.source,
    channelInput: els.channelInput.value.trim() || DEFAULT_CHANNEL,
    playlistInput: els.playlistInput.value.trim(),
    currentChannel: state.currentChannel,
    playlists: state.playlists,
    currentPlaylistId: state.currentPlaylist?.id || "",
    videoCacheByPlaylist: state.videoCacheByPlaylist,
    pageIndex: state.pageIndex,
    savedAt: new Date().toISOString()
  };

  try {
    localStorage.setItem(STORAGE.workspaceCache, JSON.stringify(cache));
  } catch (error) {
    state.cacheAvailable = false;
    localStorage.removeItem(STORAGE.workspaceCache);
    els.sourceStatus.textContent = "Cache full; loaded data will not persist";
  }
}

function cacheCurrentVideoItems() {
  if (!state.currentPlaylist) return;
  state.videoCacheByPlaylist[state.currentPlaylist.id] = {
    items: state.items.map(cacheableVideoItem),
    nextItemPageToken: state.nextItemPageToken,
    itemTotal: state.itemTotal,
    savedAt: new Date().toISOString()
  };
}

function cacheableVideoItem(item) {
  return {
    playlistItemId: item.playlistItemId,
    playlistId: item.playlistId,
    videoId: item.videoId,
    position: item.position,
    title: item.title,
    channelTitle: item.channelTitle,
    publishedAt: item.publishedAt,
    thumb: item.thumb,
    status: item.status,
    url: item.url
  };
}

function normalizeVideoCache(videoCacheByPlaylist) {
  if (!videoCacheByPlaylist || typeof videoCacheByPlaylist !== "object") return {};
  return Object.fromEntries(
    Object.entries(videoCacheByPlaylist).map(([playlistId, videoCache]) => [
      playlistId,
      {
        items: Array.isArray(videoCache?.items) ? videoCache.items : [],
        nextItemPageToken: videoCache?.nextItemPageToken || "",
        itemTotal: Number(videoCache?.itemTotal || 0),
        savedAt: videoCache?.savedAt || ""
      }
    ])
  );
}

function setSource(source) {
  state.source = source;
  localStorage.setItem(STORAGE.source, source);
  els.sourceButtons.forEach((button) => {
    const active = button.dataset.source === source;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-selected", String(active));
  });

  const isPublic = source === "public";
  const isDirect = source === "direct";
  els.channelField.hidden = !isPublic;
  els.playlistField.hidden = !isDirect;
  els.sourceHeading.textContent = isPublic ? "Channel" : isDirect ? "Playlist" : "Mine";
  els.loadSource.querySelector("span").textContent = isPublic ? "Load channel" : isDirect ? "Open playlist" : "Load mine";
  els.workspaceTitle.textContent = isPublic ? `${els.channelInput.value || DEFAULT_CHANNEL} playlists` : isDirect ? "Direct playlist" : "My playlists";
  refreshIcons();
}

async function loadCurrentSource() {
  saveSettings();
  try {
    if (state.source === "public") {
      await loadPublicChannel();
    } else if (state.source === "mine") {
      await loadMine();
    } else {
      await loadDirectPlaylist();
    }
  } catch (error) {
    showError(error);
  }
}

async function loadPublicChannel() {
  const channelInput = els.channelInput.value.trim() || DEFAULT_CHANNEL;
  const selectedPlaylistId = state.currentPlaylist?.id || "";
  cacheCurrentVideoItems();
  setBusy(true, "Loading playlists...");
  const data = await apiPost("/api/playlists", {
    source: "channel",
    channel: channelInput
  });
  state.currentChannel = normalizeChannel(data.channel);
  state.playlists = normalizePlaylists(data.playlists);
  retainVideoCacheForPlaylists(state.playlists);
  const selectedPlaylist = restoreSelectedPlaylistAfterSourceLoad(selectedPlaylistId);
  updateChannelUi(state.currentChannel);
  setBusy(false, `${state.playlists.length} playlists loaded`);
  renderPlaylists();
  saveWorkspaceCache();
  if (selectedPlaylist) await refreshCurrentPlaylistItems({ trigger: "source refresh" });
}

async function loadMine() {
  const selectedPlaylistId = state.currentPlaylist?.id || "";
  cacheCurrentVideoItems();
  setBusy(true, "Loading my playlists...");
  const data = await apiPost("/api/playlists", {
    source: "mine"
  });
  state.currentChannel = null;
  state.playlists = normalizePlaylists(data.playlists);
  retainVideoCacheForPlaylists(state.playlists);
  const selectedPlaylist = restoreSelectedPlaylistAfterSourceLoad(selectedPlaylistId);
  updateChannelUi(null);
  els.workspaceTitle.textContent = "My playlists";
  setBusy(false, `${state.playlists.length} playlists loaded`);
  renderPlaylists();
  saveWorkspaceCache();
  if (selectedPlaylist) await refreshCurrentPlaylistItems({ trigger: "source refresh" });
}

async function loadDirectPlaylist() {
  const playlistInput = els.playlistInput.value.trim();
  if (!playlistInput) throw new Error("Enter a playlist URL or ID.");
  cacheCurrentVideoItems();
  setBusy(true, "Loading playlist...");
  const data = await apiPost("/api/playlists", {
    source: "direct",
    playlist: playlistInput
  });
  state.currentChannel = null;
  state.playlists = normalizePlaylists(data.playlists);
  retainVideoCacheForPlaylists(state.playlists);
  const selectedPlaylist = restoreSelectedPlaylistAfterSourceLoad(state.playlists[0]?.id || "");
  updateChannelUi(null);
  setBusy(false, "Playlist ready");
  renderPlaylists();
  saveWorkspaceCache();
  if (selectedPlaylist) await refreshCurrentPlaylistItems({ trigger: "source refresh" });
}

function retainVideoCacheForPlaylists(playlists) {
  const playlistIds = new Set(playlists.map((playlist) => playlist.id));
  state.videoCacheByPlaylist = Object.fromEntries(
    Object.entries(state.videoCacheByPlaylist)
      .filter(([playlistId]) => playlistIds.has(playlistId))
  );
}

function restoreSelectedPlaylistAfterSourceLoad(playlistId) {
  const selectedPlaylist = playlistId
    ? state.playlists.find((playlist) => playlist.id === playlistId)
    : null;

  if (!selectedPlaylist) {
    resetVideoState();
    return null;
  }

  restorePlaylistVideoState(selectedPlaylist);
  return selectedPlaylist;
}

function restorePlaylistVideoState(playlist) {
  const cachedVideos = state.videoCacheByPlaylist[playlist.id];
  state.currentPlaylist = playlist;
  state.items = cachedVideos?.items || [];
  state.filteredItems = [];
  state.nextItemPageToken = cachedVideos?.nextItemPageToken || "";
  state.itemTotal = cachedVideos?.itemTotal || playlist.itemCount || state.items.length;
  state.pageIndex = 0;
  updatePlaylistHeader();
  applyVideoFilters();
  setItemButtons();
  updateProgress();
}

async function openPlaylist(playlist, { forceReload = false } = {}) {
  cacheCurrentVideoItems();
  stopCurrentLoad({ clearToken: false });
  state.loadSequence += 1;
  const loadId = state.loadSequence;
  state.currentPlaylist = playlist;
  const storedVideos = forceReload ? null : state.videoCacheByPlaylist[playlist.id];
  // An empty cache entry (e.g. from an interrupted load) is no cache at all.
  const cachedVideos = storedVideos?.items?.length ? storedVideos : null;
  state.items = cachedVideos?.items || [];
  state.filteredItems = [];
  state.nextItemPageToken = cachedVideos?.nextItemPageToken || "";
  state.itemTotal = cachedVideos?.itemTotal || playlist.itemCount || state.items.length;
  state.pageIndex = 0;
  state.query = "";
  els.videoSearch.value = "";
  els.videoSearch.focus({ preventScroll: true });
  updatePlaylistHeader();
  renderPlaylists();
  applyVideoFilters();
  setItemButtons();

  const cacheIsComplete = cachedVideos && !state.nextItemPageToken;
  if (cacheIsComplete) {
    updateProgress();
    saveWorkspaceCache();
    return;
  }

  state.abortController = new AbortController();
  try {
    // Partial cache: resume from the saved page token instead of starting over.
    if (!cachedVideos) await fetchNextItemPage(loadId);
    await autoLoadItems(loadId);
  } catch (error) {
    if (error.name !== "AbortError") showError(error);
  } finally {
    if (loadId === state.loadSequence) {
      state.isAutoLoading = false;
      state.isLoadingItems = false;
      setItemButtons();
      updateProgress();
      saveWorkspaceCache();
    }
  }
}

async function autoLoadItems(loadId) {
  if (!state.currentPlaylist || state.isAutoLoading || !state.nextItemPageToken) {
    setItemButtons();
    return;
  }
  state.isAutoLoading = true;
  setItemButtons();

  try {
    while (loadId === state.loadSequence && state.nextItemPageToken) {
      await wait(80);
      await fetchNextItemPage(loadId);
    }
  } finally {
    if (loadId === state.loadSequence) {
      state.isAutoLoading = false;
      setItemButtons();
      updateProgress();
    }
  }
}

async function fetchNextItemPage(loadId) {
  if (!state.currentPlaylist || state.isLoadingItems) return;
  state.isLoadingItems = true;
  setItemButtons();

  try {
    const data = await loadPlaylistItemPage(
      state.nextItemPageToken,
      state.abortController?.signal
    );

    if (loadId !== state.loadSequence) return;
    mergeIncomingVideoItems(normalizeVideos(data.items));
    state.nextItemPageToken = data.next_page_token || "";
    state.itemTotal = data.total_results || state.currentPlaylist.itemCount || state.items.length;
    applyVideoFilters();
    saveWorkspaceCache();
  } finally {
    if (loadId === state.loadSequence) {
      state.isLoadingItems = false;
      setItemButtons();
      updateProgress();
    }
  }
}

async function refreshCurrentPlaylistItems({
  allowInitialFullLoad = true,
  forceServerScan = false,
  trigger = "manual",
} = {}) {
  if (!state.currentPlaylist) return;
  if (!state.items.length && !forceServerScan) {
    if (allowInitialFullLoad) {
      logRefreshStatus(trigger, "no local items; running full playlist load", {
        playlist: state.currentPlaylist.title,
        playlistId: state.currentPlaylist.id,
      });
      await openPlaylist(state.currentPlaylist, { forceReload: true });
    } else {
      logRefreshStatus(trigger, "skipped; no local items are loaded yet", {
        playlist: state.currentPlaylist.title,
        playlistId: state.currentPlaylist.id,
      });
      toast("Open or load the playlist first.");
    }
    return;
  }

  stopCurrentLoad({ clearToken: false });
  state.loadSequence += 1;
  const loadId = state.loadSequence;
  const originalCount = state.items.length;
  const knownTotal = knownPlaylistTotal(originalCount);
  const comparisonTotal = forceServerScan ? originalCount : knownTotal;
  const newestFirst = isNewestFirstPlaylist(state.currentPlaylist.id);
  const checkpointTime = latestAddedTime(state.items);
  let expectedNewCount = 0;
  let pageToken = "";
  let addedTotal = 0;
  let pageCount = 0;
  let scanForAppendedNewItems = false;
  let wasAborted = false;

  state.abortController = new AbortController();
  state.isAutoLoading = true;
  setItemButtons();
  setBusy(true, forceServerScan ? "Checking YouTube for new videos..." : "Checking for new videos...");
  logRefreshStatus(trigger, "checking YouTube for new playlist items", {
    playlist: state.currentPlaylist.title,
    playlistId: state.currentPlaylist.id,
    localItems: originalCount,
    knownTotal,
    comparisonTotal,
    forceServerScan,
    localLatestAdded: formatLogDate(checkpointTime),
  });

  try {
    while (loadId === state.loadSequence) {
      const data = await loadPlaylistItemPage(pageToken, state.abortController.signal);
      if (loadId !== state.loadSequence) return;

      const pageItems = normalizeVideos(data.items);
      const nextPageToken = data.next_page_token || "";
      pageCount += 1;

      if (pageCount === 1) {
        const snapshot = playlistServerSnapshot(data, pageItems);
        const consistency = comparePlaylistSnapshot(
          snapshot,
          comparisonTotal,
          checkpointTime,
        );
        updateCurrentPlaylistTotal(snapshot.total);
        logRefreshStatus(trigger, "server snapshot received", {
          playlist: state.currentPlaylist.title,
          localItems: originalCount,
          knownTotal,
          comparisonTotal,
          serverTotal: snapshot.total || "unknown",
          localLatestAdded: formatLogDate(checkpointTime),
          serverLatestAdded: formatLogDate(snapshot.latestTime),
          countChanged: consistency.countChanged,
          latestChanged: consistency.latestChanged,
          forceServerScan,
          newestFirst,
        });
        // Count-first guard: the live page-1 snapshot already carries the
        // server's totalResults and newest added-time. When neither moved,
        // nothing was added and we stop here — one request, even for a manual
        // refresh, instead of walking every page.
        if (consistency.isConsistent) {
          logRefreshStatus(trigger, "no playlist changes found", {
            playlist: state.currentPlaylist.title,
            pagesChecked: pageCount,
            newItems: 0,
          });
          saveWorkspaceCache();
          break;
        }
        expectedNewCount = Math.max(0, snapshot.total - comparisonTotal);
        // Newest-first (uploads) playlists surface new items on page 1, so we
        // checkpoint-stop as soon as we reach known items. Only append-ordered
        // playlists need to keep walking toward the tail to collect new items.
        scanForAppendedNewItems = !newestFirst && !consistency.latestChanged;
      }

      const mergeStats = mergeIncomingVideoItems(pageItems, checkpointTime);
      addedTotal += mergeStats.added;
      pageToken = nextPageToken;
      logRefreshStatus(trigger, "checked playlist page", {
        playlist: state.currentPlaylist.title,
        page: pageCount,
        received: pageItems.length,
        newOnPage: mergeStats.added,
        newTotal: addedTotal,
        hasNextPage: Boolean(pageToken),
      });

      applyVideoFilters();
      saveWorkspaceCache();

      if (!pageToken) {
        state.nextItemPageToken = "";
        break;
      }
      if (shouldStopIncrementalRefresh({
        addedTotal,
        expectedNewCount,
        mergeStats,
        pageCount,
        scanForAppendedNewItems,
      })) {
        break;
      }

      setBusy(true, `Checking YouTube page ${pageCount + 1}${addedTotal ? ` - ${addedTotal} new so far` : ""}...`);
      await wait(80);
    }
  } catch (error) {
    if (error.name !== "AbortError") throw error;
    wasAborted = true;
    logRefreshStatus(trigger, "refresh aborted", {
      playlist: state.currentPlaylist.title,
      pagesChecked: pageCount,
      newItems: addedTotal,
    });
  } finally {
    if (loadId === state.loadSequence) {
      state.isAutoLoading = false;
      state.isLoadingItems = false;
      state.abortController = null;
      setItemButtons();
      updateProgress();
      setBusy(false, wasAborted ? "Ready" : addedTotal ? `${addedTotal} new videos added` : "No new videos");
      if (!wasAborted && addedTotal) toast(`${addedTotal} new videos added.`);
      if (!wasAborted) {
        logRefreshStatus(trigger, "refresh complete", {
          playlist: state.currentPlaylist.title,
          pagesChecked: pageCount,
          newItems: addedTotal,
          loadedItems: state.items.length,
          serverTotal: state.itemTotal || "unknown",
        });
      }
      saveWorkspaceCache();
    }
  }
}

function logRefreshStatus(trigger, message, details = {}) {
  console.info(`[Playlist Review] ${trigger}: ${message}`, details);
}

function formatLogDate(time) {
  return time ? new Date(time).toISOString() : "";
}

async function loadPlaylistItemPage(pageToken, signal) {
  return apiPost("/api/playlist-items", {
    playlist_id: state.currentPlaylist.id,
    page_token: pageToken,
    max_results: 50
  }, { signal });
}

function playlistServerSnapshot(data, pageItems) {
  return {
    total: Number(data.total_results || 0),
    latestTime: latestAddedTime(pageItems),
  };
}

function comparePlaylistSnapshot(snapshot, knownTotal, localLatestTime) {
  const countChanged = Boolean(snapshot.total && snapshot.total !== knownTotal);
  const latestChanged = Boolean(snapshot.latestTime && localLatestTime && snapshot.latestTime > localLatestTime);
  return {
    countChanged,
    latestChanged,
    isConsistent: !countChanged && !latestChanged,
  };
}

function knownPlaylistTotal(fallbackTotal) {
  return Number(state.itemTotal || state.currentPlaylist?.itemCount || fallbackTotal || 0);
}

function isNewestFirstPlaylist(playlistId) {
  // Channel "uploads" playlists (UU, UULF, UULP, UUSH, ...) return items
  // newest-first, so freshly uploaded videos land on page 1. Regular
  // playlists append new items at the end, where only a full walk reaches them.
  return typeof playlistId === "string" && playlistId.startsWith("UU");
}

function updateCurrentPlaylistTotal(total) {
  if (!total || !state.currentPlaylist) return;
  state.itemTotal = total;
  state.currentPlaylist.itemCount = total;
  const playlist = state.playlists.find((item) => item.id === state.currentPlaylist.id);
  if (playlist) playlist.itemCount = total;
  updatePlaylistHeader();
  renderPlaylists();
}

function mergeIncomingVideoItems(incomingItems, checkpointTime = 0) {
  const existing = new Map(
    state.items.map((item, index) => [videoItemKey(item), index])
      .filter(([key]) => key)
  );
  let added = 0;
  let known = 0;
  let reachedCheckpoint = false;

  incomingItems.forEach((item) => {
    const key = videoItemKey(item);
    const existingIndex = key ? existing.get(key) : undefined;
    const itemTime = dateValue(item.publishedAt);
    if (checkpointTime && (!itemTime || itemTime <= checkpointTime)) {
      reachedCheckpoint = true;
    }

    if (existingIndex !== undefined) {
      state.items[existingIndex] = { ...state.items[existingIndex], ...item };
      known += 1;
      return;
    }

    state.items.push(item);
    if (key) existing.set(key, state.items.length - 1);
    added += 1;
  });

  return { added, known, reachedCheckpoint };
}

function shouldStopIncrementalRefresh({ addedTotal, expectedNewCount, mergeStats, pageCount, scanForAppendedNewItems }) {
  if (scanForAppendedNewItems) {
    return Boolean(expectedNewCount && addedTotal >= expectedNewCount);
  }
  if (mergeStats.reachedCheckpoint || mergeStats.known > 0) return true;
  return pageCount >= 1 && mergeStats.added === 0;
}

function videoItemKey(item) {
  return item.playlistItemId || item.videoId || "";
}

function latestAddedTime(items) {
  return items.reduce((latest, item) => Math.max(latest, dateValue(item.publishedAt)), 0);
}

async function apiGet(path) {
  return apiFetch(path, { method: "GET" });
}

async function apiPost(path, body, options = {}) {
  return apiFetch(path, {
    method: "POST",
    body,
    signal: options.signal
  });
}

async function apiFetch(path, options = {}) {
  const headers = { Accept: "application/json" };
  if (options.body) headers["Content-Type"] = "application/json";
  if (state.apiKey) headers["X-YouTube-API-Key"] = state.apiKey;

  const response = await fetch(path, {
    method: options.method || "GET",
    headers,
    body: options.body ? JSON.stringify(options.body) : undefined,
    signal: options.signal
  });
  const data = await readJson(response);
  if (!response.ok) throw new Error(readApiError(data, response));
  return data;
}

async function readJson(response) {
  const text = await response.text();
  if (!text) return {};
  return JSON.parse(text);
}

function readApiError(data, response) {
  if (data?.detail?.message) return data.detail.message;
  if (typeof data?.detail === "string") return data.detail;
  return `${response.status} ${response.statusText}`;
}

function normalizeChannel(channel) {
  if (!channel) return null;
  return {
    id: channel.id,
    title: channel.title,
    description: channel.description || "",
    thumbnail: channel.thumbnail || "",
    subscriberCount: channel.subscriber_count || "",
    url: channel.url
  };
}

function normalizePlaylists(playlists) {
  return (playlists || []).map((playlist) => ({
    id: playlist.id,
    title: playlist.title,
    description: playlist.description || "",
    channelTitle: playlist.channel_title || "",
    publishedAt: playlist.published_at || "",
    thumb: playlist.thumb || "",
    itemCount: playlist.item_count || 0,
    privacyStatus: playlist.privacy_status || "",
    url: playlist.url
  }));
}

function normalizeVideos(items) {
  return (items || []).map((item) => ({
    playlistItemId: item.playlist_item_id,
    playlistId: item.playlist_id,
    videoId: item.video_id || "",
    position: item.position,
    title: item.title,
    description: item.description || "",
    channelTitle: item.channel_title || "",
    publishedAt: item.published_at || "",
    thumb: item.thumb || "",
    status: item.status || "",
    url: item.url
  }));
}

function renderPlaylists() {
  const playlists = getVisiblePlaylists();
  els.playlistList.replaceChildren();
  els.playlistCount.textContent = String(playlists.length);
  els.playlistsHeading.textContent = state.playlists.length ? `${state.playlists.length} playlists` : "No playlists loaded";

  if (!playlists.length) {
    const emptyText = state.playlists.length ? "No matches." : "No playlists loaded.";
    els.playlistList.append(createEl("div", "empty-state", emptyText));
    return;
  }

  const fragment = document.createDocumentFragment();
  playlists.forEach((playlist) => {
    const card = createEl("article", "playlist-card");
    if (state.currentPlaylist?.id === playlist.id) card.classList.add("is-active");
    card.append(createPlaylistMedia(playlist));
    card.append(createPlaylistBody(playlist));
    fragment.append(card);
  });
  els.playlistList.append(fragment);
  refreshIcons();
}

function createPlaylistMedia(playlist) {
  if (!playlist.thumb) return createEl("div", "thumb-placeholder", "PLAY");
  const img = createEl("img", "playlist-thumb");
  img.src = playlist.thumb;
  img.alt = "";
  img.loading = "lazy";
  return img;
}

function createPlaylistBody(playlist) {
  const body = createEl("div", "playlist-card-body");
  body.append(createEl("h3", "playlist-title", playlist.title));
  body.append(createEl("div", "playlist-meta", `${formatNumber(playlist.itemCount)} videos${playlist.privacyStatus ? ` - ${playlist.privacyStatus}` : ""}`));
  body.append(createPlaylistActions(playlist));
  return body;
}

function createPlaylistActions(playlist) {
  const actions = createEl("div", "playlist-actions");
  const openButton = createEl("button", "button button-primary");
  openButton.type = "button";
  openButton.dataset.openPlaylist = playlist.id;
  appendIcon(openButton, "play");
  openButton.append(createEl("span", "", "Open"));

  const link = createEl("a", "button button-link");
  link.href = playlist.url;
  link.target = "_blank";
  link.rel = "noreferrer";
  appendIcon(link, "external-link");
  link.append(createEl("span", "", "YouTube"));
  actions.append(openButton, link);
  return actions;
}

function getVisiblePlaylists() {
  const filtered = state.playlists.filter((playlist) => {
    if (!state.playlistFilter) return true;
    return playlist.title.toLowerCase().includes(state.playlistFilter);
  });

  return sortPlaylists(filtered);
}

function sortPlaylists(playlists) {
  const direction = state.playlistSortDir === "asc" ? 1 : -1;
  return [...playlists].sort((a, b) => comparePlaylists(a, b) * direction);
}

function comparePlaylists(a, b) {
  if (state.playlistSortField === "itemCount") return a.itemCount - b.itemCount;
  if (state.playlistSortField === "publishedAt") return dateValue(a.publishedAt) - dateValue(b.publishedAt);
  return a.title.localeCompare(b.title);
}

function updatePlaylistHeader() {
  const playlist = state.currentPlaylist;
  if (!playlist) {
    els.playlistMeta.textContent = "Playlist";
    els.videosHeading.textContent = "No playlist selected";
    els.openPlaylist.classList.add("is-disabled");
    els.openPlaylist.href = "#";
    return;
  }

  els.playlistMeta.textContent = `${formatNumber(playlist.itemCount)} videos${playlist.privacyStatus ? ` - ${playlist.privacyStatus}` : ""}`;
  els.videosHeading.textContent = playlist.title;
  els.openPlaylist.href = playlist.url;
  els.openPlaylist.classList.remove("is-disabled");
}

function applyVideoFilters() {
  const reviewedMap = state.currentPlaylist ? getReviewMap(state.currentPlaylist.id) : {};
  const matches = state.items.filter((item) => videoMatchesFilter(item, reviewedMap));
  state.filteredItems = sortVideoItems(matches, reviewedMap);
  const totalPages = getTotalPages();
  state.pageIndex = Math.min(state.pageIndex, totalPages - 1);
  renderVideoTable();
  updateProgress();
}

function videoMatchesFilter(item, reviewedMap) {
  const reviewed = Boolean(reviewedMap[item.videoId || item.playlistItemId]);
  if (state.reviewFilter === "reviewed" && !reviewed) return false;
  if (state.reviewFilter === "open" && reviewed) return false;
  if (!state.query) return true;
  return videoSearchTexts(item).some((text) => searchText(text).includes(state.query));
}

// The original title plus every translation fetched so far (English and
// Vietnamese), so a search matches whichever language the user types in.
function videoSearchTexts(item) {
  const texts = [item.title];
  Object.values(state.titleTranslations).forEach((translations) => {
    if (translations[item.title]) texts.push(translations[item.title]);
  });
  return texts;
}

// Lowercase and drop accents so "pho bo" matches "phở bò".
function searchText(value) {
  return String(value || "")
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .replace(/[đĐ]/g, "d")
    .toLowerCase();
}

function sortVideoItems(items, reviewedMap) {
  const dir = state.sortDir === "asc" ? 1 : -1;
  return [...items].sort((a, b) => compareVideoItems(a, b, reviewedMap) * dir);
}

function compareVideoItems(a, b, reviewedMap) {
  if (state.sortBy === "position") return a.position - b.position;
  if (state.sortBy === "publishedAt") return dateValue(a.publishedAt) - dateValue(b.publishedAt);
  if (state.sortBy === "reviewed") {
    const aReviewed = reviewedMap[a.videoId || a.playlistItemId] ? 1 : 0;
    const bReviewed = reviewedMap[b.videoId || b.playlistItemId] ? 1 : 0;
    return aReviewed - bReviewed;
  }
  return String(a[state.sortBy] || "").localeCompare(String(b[state.sortBy] || ""));
}

function syncVideoSortControls() {
  const optionValues = Array.from(els.videoSortField.options).map((option) => option.value);
  if (optionValues.includes(state.sortBy)) {
    els.videoSortField.value = state.sortBy;
  }
  els.videoSortDir.value = state.sortDir;
}

function renderVideoTable() {
  els.tableBody.replaceChildren();
  const totalPages = getTotalPages();
  state.pageIndex = clampVideoPageIndex(state.pageIndex);
  const start = state.pageIndex * state.pageSize;
  const visible = state.filteredItems.slice(start, start + state.pageSize);
  const reviewedMap = state.currentPlaylist ? getReviewMap(state.currentPlaylist.id) : {};

  els.sortButtons.forEach((button) => {
    button.classList.toggle("is-sorted", button.dataset.sort === state.sortBy);
  });
  syncVideoSortControls();

  if (!visible.length) {
    els.tableBody.append(createEmptyTableRow());
  } else {
    const fragment = document.createDocumentFragment();
    visible.forEach((item) => fragment.append(createVideoRow(item, reviewedMap)));
    els.tableBody.append(fragment);
  }

  syncVideoPager(totalPages);
  translateVisibleTitles(visible);
}

// Mirrors backend needs_translation(): English targets only titles with
// non-ASCII letters; Vietnamese targets any title with letters.
const NON_ASCII_LETTER_PATTERN = /(?![\u0000-\u007F])\p{L}/u;
const ANY_LETTER_PATTERN = /\p{L}/u;

function needsTranslation(title, language) {
  const pattern = language === "en" ? NON_ASCII_LETTER_PATTERN : ANY_LETTER_PATTERN;
  return pattern.test(title || "");
}

function translatedTitle(item) {
  const language = state.titleLanguage;
  if (language === "original") return "";
  const translated = state.titleTranslations[language]?.[item.title] || "";
  if (!translated || translated.trim().toLowerCase() === item.title.trim().toLowerCase()) return "";
  return translated;
}

function setTranslateActive(active) {
  state.translateActive = active;
  localStorage.setItem(STORAGE.translateActive, String(active));
}

function syncTranslateButton() {
  const language = state.titleLanguage;
  const active = state.translateActive && language !== "original";
  els.translateTitles.classList.toggle("is-active", active);
  const label = els.translateTitles.querySelector("span");
  if (!label) return;
  if (active && state.visibleTranslationPending > 0) {
    label.textContent = "Translating page…";
    return;
  }
  if (!active || !state.fullTranslationRunning) {
    label.textContent = "Translate";
    return;
  }
  const titles = [...new Set(state.items.map((item) => item.title))]
    .filter((title) => needsTranslation(title, language));
  const known = state.titleTranslations[language] || {};
  const done = titles.filter((title) => title in known).length;
  label.textContent = `Translating ${done}/${titles.length}`;
}

// Background chunk size; the server batches these into a few Google requests.
const TITLE_TRANSLATION_BATCH = 200;

async function translateVisibleTitles(visibleItems) {
  const titles = visibleItems.map((item) => item.title);
  const hasWork = state.translateActive
    && state.titleLanguage !== "original"
    && untranslatedTitles(titles, state.titleLanguage).length > 0;
  if (hasWork) {
    state.visibleTranslationPending += 1;
    syncTranslateButton();
  }
  let result;
  try {
    result = await requestTitleTranslations(titles, state.titleLanguage);
  } finally {
    if (hasWork) {
      state.visibleTranslationPending -= 1;
      syncTranslateButton();
    }
  }
  if (result === "translated" && state.titleLanguage !== "original") refreshAfterTranslation();
  translateRemainingTitles();
}

// Translate every loaded title (not just the visible page) so search can match
// translated text across the whole playlist. Runs one batch at a time.
async function translateRemainingTitles() {
  if (state.fullTranslationRunning) return;
  state.fullTranslationRunning = true;
  try {
    while (state.translateActive && state.titleLanguage !== "original") {
      const language = state.titleLanguage;
      const remaining = untranslatedTitles(state.items.map((item) => item.title), language);
      if (!remaining.length) break;
      syncTranslateButton();
      const result = await requestTitleTranslations(remaining.slice(0, TITLE_TRANSLATION_BATCH), language);
      if (result === "error") break;
      // Safety net: stop if a round settled nothing (never spin on the same titles).
      if (untranslatedTitles(state.items.map((item) => item.title), language).length >= remaining.length) break;
      if (result === "translated" && state.query && language === state.titleLanguage) {
        applyVideoFilters();
      }
    }
  } finally {
    state.fullTranslationRunning = false;
    syncTranslateButton();
  }
}

function untranslatedTitles(titles, language) {
  const known = state.titleTranslations[language] || {};
  return [...new Set(titles)].filter((title) => (
    needsTranslation(title, language)
    && !(title in known)
    && !state.pendingTitleTranslations.has(`${language}\t${title}`)
  ));
}

// Returns "none" (nothing to do), "translated", or "error".
async function requestTitleTranslations(candidateTitles, language) {
  if (language === "original" || !state.translateActive) return "none";
  if (Date.now() < state.titleTranslationPausedUntil) return "error";
  const titles = untranslatedTitles(candidateTitles, language);
  if (!titles.length) return "none";
  const known = state.titleTranslations[language];
  const pendingKeys = titles.map((title) => `${language}\t${title}`);
  pendingKeys.forEach((key) => state.pendingTitleTranslations.add(key));
  try {
    const data = await apiPost("/api/translate-titles", { titles, target: language });
    const translations = data.translations || {};
    const pending = new Set(data.pending || []);
    // Titles still pending (rate limit) stay unknown so they are retried later;
    // anything else the server returned nothing for is recorded as "" (no translation).
    titles.forEach((title) => {
      if (translations[title]) {
        known[title] = translations[title];
      } else if (!pending.has(title)) {
        known[title] = "";
      }
    });
    const retryAfter = Number(data.retry_after_seconds) || 0;
    if (retryAfter > 0) {
      pauseTitleTranslation(retryAfter * 1000, "Google is rate-limiting translation");
      return Object.keys(translations).length ? "translated" : "error";
    }
    return "translated";
  } catch (error) {
    pauseTitleTranslation(60000, `Title translation unavailable: ${error.message}`);
    return "error";
  } finally {
    pendingKeys.forEach((key) => state.pendingTitleTranslations.delete(key));
  }
}

// Stop asking for translations for a while, tell the user once, then resume.
function pauseTitleTranslation(delayMs, reason) {
  const alreadyPaused = Date.now() < state.titleTranslationPausedUntil;
  state.titleTranslationPausedUntil = Date.now() + delayMs;
  if (!alreadyPaused) {
    toast(`${reason}; retrying in ${Math.ceil(delayMs / 1000)} s.`);
  }
  clearTimeout(state.titleTranslationResumeTimer);
  state.titleTranslationResumeTimer = setTimeout(() => {
    state.titleTranslationPausedUntil = 0;
    if (state.translateActive && state.titleLanguage !== "original") renderVideoTable();
  }, delayMs + 500);
}

function refreshAfterTranslation() {
  if (state.query) {
    applyVideoFilters();
  } else {
    renderVideoTable();
  }
}

function syncVideoPager(totalPages) {
  const currentPage = state.pageIndex + 1;
  els.firstPage.disabled = state.pageIndex <= 0;
  els.prevPage.disabled = state.pageIndex <= 0;
  els.nextPage.disabled = state.pageIndex >= totalPages - 1;
  els.lastPage.disabled = state.pageIndex >= totalPages - 1;
  els.pageNumber.disabled = totalPages <= 1;
  els.pageNumber.max = String(totalPages);
  els.pageNumber.value = String(currentPage);
  els.pageState.textContent = `of ${totalPages}`;
}

function goToEnteredVideoPage() {
  const rawPage = els.pageNumber.value.trim();
  if (!rawPage) {
    renderVideoTable();
    return;
  }
  goToVideoPage(Number(rawPage) - 1);
}

function goToVideoPage(pageIndex) {
  state.pageIndex = clampVideoPageIndex(pageIndex);
  renderVideoTable();
  saveWorkspaceCache();
}

function clampVideoPageIndex(pageIndex) {
  const parsedPageIndex = Number(pageIndex);
  const totalPages = getTotalPages();
  if (!Number.isFinite(parsedPageIndex)) {
    return state.pageIndex;
  }
  return Math.min(Math.max(Math.trunc(parsedPageIndex), 0), totalPages - 1);
}

function createEmptyTableRow() {
  const row = createEl("tr");
  const text = state.items.length ? "No matching videos." : "No videos loaded.";
  const cell = createEl("td", "empty-table", text);
  cell.colSpan = 7;
  row.append(cell);
  return row;
}

function createVideoRow(item, reviewedMap) {
  const row = createEl("tr");
  row.append(
    createReviewCell(item, reviewedMap),
    createEl("td", "", String(item.position)),
    createVideoThumbCell(item),
    createVideoTitleCell(item),
    createEl("td", "", item.channelTitle || "-"),
    createEl("td", "", formatDate(item.publishedAt)),
    createVideoLinkCell(item)
  );
  return row;
}

function createReviewCell(item, reviewedMap) {
  const reviewCell = createEl("td");
  const checkbox = createEl("input", "review-check");
  checkbox.type = "checkbox";
  checkbox.checked = Boolean(reviewedMap[item.videoId || item.playlistItemId]);
  checkbox.dataset.reviewVideo = item.videoId || item.playlistItemId;
  checkbox.setAttribute("aria-label", `Reviewed ${item.title}`);
  reviewCell.append(checkbox);
  return reviewCell;
}

function createVideoThumbCell(item) {
  const thumbCell = createEl("td");
  if (!item.thumb) {
    thumbCell.append(createEl("div", "video-thumb thumb-placeholder", "VID"));
    return thumbCell;
  }
  const thumbLink = createEl("a");
  thumbLink.href = item.url;
  thumbLink.target = "_blank";
  thumbLink.rel = "noreferrer";
  const img = createEl("img", "video-thumb");
  img.src = item.thumb;
  img.alt = "";
  img.loading = "lazy";
  thumbLink.append(img);
  thumbCell.append(thumbLink);
  return thumbCell;
}

function createVideoTitleCell(item) {
  const titleCell = createEl("td");
  const titleWrap = createEl("div", "video-title");
  const titleLink = createEl("a", "", item.title);
  titleLink.href = item.url;
  titleLink.target = "_blank";
  titleLink.rel = "noreferrer";
  titleWrap.append(titleLink);
  const translated = translatedTitle(item);
  if (translated) {
    const translatedEl = createEl("span", "video-title-translated", translated);
    translatedEl.lang = state.titleLanguage;
    translatedEl.title = state.titleLanguage === "vi" ? "Vietnamese translation" : "English translation";
    titleWrap.append(translatedEl);
  }
  if (item.videoId) titleWrap.append(createEl("span", "", item.videoId));
  titleCell.append(titleWrap);
  return titleCell;
}

function createVideoLinkCell(item) {
  const linkCell = createEl("td");
  const link = createEl("a", "small-link", "Open");
  link.href = item.url;
  link.target = "_blank";
  link.rel = "noreferrer";
  linkCell.append(link);
  return linkCell;
}

function updateProgress() {
  const loaded = state.items.length;
  const total = state.itemTotal || loaded;
  const reviewed = state.currentPlaylist ? Object.keys(getReviewMap(state.currentPlaylist.id)).length : 0;
  const cappedReviewed = Math.min(reviewed, loaded);
  const loadPart = total ? `${formatNumber(loaded)} of ${formatNumber(total)} loaded` : `${formatNumber(loaded)} loaded`;
  const nextPart = state.nextItemPageToken ? "loading more" : "complete";
  els.loadProgress.textContent = state.currentPlaylist
    ? `${loadPart} - ${formatNumber(cappedReviewed)} reviewed - ${nextPart}`
    : "0 loaded";
  const percent = total ? Math.min(100, Math.round((loaded / total) * 100)) : 0;
  els.progressBar.style.width = `${percent}%`;
  els.exportCsv.disabled = !state.items.length;
}

function setItemButtons() {
  const isBusy = state.isAutoLoading || state.isLoadingItems;
  const canLoadMore = Boolean(state.currentPlaylist && state.nextItemPageToken && !isBusy);
  els.refreshList.disabled = false;
  els.refreshList.title = "Check the YouTube playlist and add newly added videos";
  els.loadAll.disabled = !canLoadMore;
  els.stopLoad.disabled = !state.currentPlaylist || !isBusy;
}

function resetVideoState() {
  stopCurrentLoad({ clearToken: true });
  state.items = [];
  state.filteredItems = [];
  state.nextItemPageToken = "";
  state.itemTotal = 0;
  state.pageIndex = 0;
  state.currentPlaylist = null;
  updatePlaylistHeader();
  applyVideoFilters();
}

function stopCurrentLoad({ clearToken = false } = {}) {
  state.abortController?.abort();
  state.abortController = null;
  state.isAutoLoading = false;
  state.isLoadingItems = false;
  if (clearToken) state.nextItemPageToken = "";
  setItemButtons();
}

function getReviewMap(playlistId) {
  try {
    return JSON.parse(localStorage.getItem(reviewKey(playlistId)) || "{}");
  } catch (error) {
    return {};
  }
}

function setReviewed(playlistId, videoKey, reviewed) {
  const map = getReviewMap(playlistId);
  if (reviewed) {
    map[videoKey] = new Date().toISOString();
  } else {
    delete map[videoKey];
  }
  localStorage.setItem(reviewKey(playlistId), JSON.stringify(map));
}

function reviewKey(playlistId) {
  return `playlistReview.review.${playlistId}`;
}

function exportCsv() {
  if (!state.currentPlaylist || !state.filteredItems.length) return;
  const reviewedMap = getReviewMap(state.currentPlaylist.id);
  const rows = [
    ["position", "reviewed", "title", `title_${state.titleLanguage === "original" ? "translated" : state.titleLanguage}`, "channel", "added", "video_id", "url"],
    ...state.filteredItems.map((item) => [
      item.position,
      reviewedMap[item.videoId || item.playlistItemId] ? "yes" : "no",
      item.title,
      translatedTitle(item),
      item.channelTitle,
      item.publishedAt,
      item.videoId,
      item.url
    ])
  ];
  downloadCsv(rows);
}

function downloadCsv(rows) {
  const csv = rows.map((row) => row.map(csvCell).join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${slugify(state.currentPlaylist.title)}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function updateChannelUi(channel) {
  if (!channel) {
    els.channelLink.classList.add("is-disabled");
    els.channelLink.href = "#";
    return;
  }
  els.workspaceTitle.textContent = `${channel.title} playlists`;
  els.channelLink.href = channel.url;
  els.channelLink.classList.remove("is-disabled");
}

function updateAuthState() {
  if (state.serverAuthorized) {
    els.authState.textContent = "Local OAuth connected";
  } else if (!state.serverHasSessionSecret) {
    els.authState.textContent = "Missing SESSION_SECRET";
  } else if (!state.serverHasClientSecret) {
    els.authState.textContent = "Missing client secret";
  } else if (state.serverHasApiKey) {
    els.authState.textContent = "Server API key ready";
  } else if (state.apiKey) {
    els.authState.textContent = "API key override ready";
  } else {
    els.authState.textContent = "Not connected";
  }
  els.connectGoogle.disabled = !state.serverHasClientSecret || !state.serverHasSessionSecret;
  els.disconnectGoogle.disabled = !state.serverAuthorized;
}

function setBusy(isBusy, status) {
  els.sourceStatus.textContent = status || (isBusy ? "Working..." : "Ready");
  els.loadSource.disabled = isBusy;
  els.refreshSource.disabled = isBusy;
}

function showError(error) {
  setBusy(false, "Ready");
  setItemButtons();
  toast(error.message || "Something went wrong.");
}

function toast(message) {
  window.clearTimeout(state.toastTimer);
  els.toast.textContent = message;
  els.toast.classList.add("is-visible");
  state.toastTimer = window.setTimeout(() => {
    els.toast.classList.remove("is-visible");
  }, 4200);
}

function refreshIcons() {
  if (window.lucide) window.lucide.createIcons();
}

function appendIcon(parent, iconName) {
  const icon = createEl("i");
  icon.setAttribute("data-lucide", iconName);
  parent.append(icon);
}

function createEl(tag, className = "", text = null) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== null) el.textContent = text;
  return el;
}

function getTotalPages() {
  return Math.max(1, Math.ceil(state.filteredItems.length / state.pageSize));
}

function dateValue(value) {
  const time = Date.parse(value || "");
  return Number.isNaN(time) ? 0 : time;
}

function formatDate(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit"
  }).format(date);
}

function formatNumber(value) {
  return new Intl.NumberFormat().format(Number(value || 0));
}

function csvCell(value) {
  const text = String(value ?? "");
  return `"${text.replaceAll("\"", "\"\"")}"`;
}

function slugify(value) {
  return String(value || "playlist")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 80) || "playlist";
}

function wait(ms) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}
