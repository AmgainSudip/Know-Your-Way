"use strict";

(() => {
  const toast = document.getElementById("toast");
  let toastTimer;

  function showToast(message, type = "success") {
    if (!toast) return;
    toast.textContent = message;
    toast.classList.toggle("is-error", type === "error");
    toast.classList.add("is-visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => toast.classList.remove("is-visible"), 4200);
  }

  async function api(url, options = {}) {
    const response = await fetch(url, {
      ...options,
      headers: {
        Accept: "application/json",
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...options.headers,
      },
    });
    if (response.status === 204) return null;
    const contentType = response.headers.get("content-type") || "";
    const result = contentType.includes("application/json")
      ? await response.json()
      : await response.text();
    if (!response.ok) {
      const message = typeof result === "object"
        ? result.detail || "The request could not be completed."
        : result || "The request could not be completed.";
      throw new Error(message);
    }
    return result;
  }

  function element(tag, className = "", text = "") {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function formatDate(value, options = { month: "short", day: "numeric", year: "numeric" }) {
    if (!value) return "Not set";
    const date = new Date(`${value}T00:00:00`);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString(undefined, options);
  }

  function showMessage(node, message, type = "") {
    if (!node) return;
    node.textContent = message || "";
    node.classList.toggle("is-error", type === "error");
    node.classList.toggle("is-success", type === "success");
  }

  function setupLocationSuggestions(inputNode, suggestionsNode) {
    let timer;
    let requestId = 0;
    inputNode.setAttribute("aria-expanded", "false");
    inputNode.addEventListener("input", () => {
      inputNode._selectedLocation = null;
      window.clearTimeout(timer);
      const query = inputNode.value.trim();
      suggestionsNode.replaceChildren();
      inputNode.setAttribute("aria-expanded", "false");
      if (query.length < 3) return;
      const currentRequest = ++requestId;
      timer = window.setTimeout(async () => {
        try {
          const locations = await api(`/api/locations/search?q=${encodeURIComponent(query)}&limit=5`);
          if (currentRequest !== requestId || inputNode.value.trim() !== query) return;
          const list = element("div", "suggestion-list");
          for (const location of locations) {
            const option = element("button", "suggestion-option", location.name);
            option.type = "button";
            option.setAttribute("role", "option");
            option.addEventListener("click", () => {
              inputNode.value = location.name;
              inputNode._selectedLocation = location;
              suggestionsNode.replaceChildren();
              inputNode.setAttribute("aria-expanded", "false");
            });
            list.append(option);
          }
          if (locations.length) {
            suggestionsNode.append(list);
            inputNode.setAttribute("aria-expanded", "true");
          } else {
            suggestionsNode.append(
              element("p", "helper-text", "No matching locations found."),
            );
          }
        } catch {
          if (currentRequest !== requestId || inputNode.value.trim() !== query) return;
          suggestionsNode.append(
            element("p", "helper-text", "Location search is temporarily unavailable."),
          );
        }
      }, 350);
    });
  }

  function severityRank(value) {
    return ({ unknown: 0, minor: 1, moderate: 2, severe: 3, extreme: 4 })[
      String(value || "unknown").toLowerCase()
    ] || 0;
  }

  const navToggle = document.querySelector(".nav-toggle");
  const navigation = document.getElementById("primary-navigation");
  navToggle?.addEventListener("click", () => {
    const isOpen = navToggle.getAttribute("aria-expanded") === "true";
    navToggle.setAttribute("aria-expanded", String(!isOpen));
    navToggle.setAttribute("aria-label", isOpen ? "Open navigation" : "Close navigation");
    navigation?.classList.toggle("is-open", !isOpen);
  });

  document.querySelector(".quick-trip-form")?.addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.reportValidity()) return;
    const query = new URLSearchParams(new FormData(form));
    window.location.assign(`/plan?${query.toString()}`);
  });

  document.querySelectorAll(".quick-trip-form [name='origin'], .quick-trip-form [name='destination']")
    .forEach((inputNode) => {
      const suggestionsNode = document.getElementById(
        inputNode.name === "origin" ? "quick-origin-suggestions" : "quick-destination-suggestions",
      );
      if (suggestionsNode) setupLocationSuggestions(inputNode, suggestionsNode);
    });

  const today = new Date();
  const localToday = new Date(today.getTime() - today.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10);
  document.querySelectorAll('input[type="date"]').forEach((input) => {
    if (!input.min) input.min = localToday;
  });

  const globalRadioPlayer = document.getElementById("global-radio-player");
  const globalRadioAudio = document.getElementById("global-radio-audio");
  const globalRadioTitle = document.getElementById("global-radio-title");
  const globalRadioStatus = document.getElementById("global-radio-status");
  const globalRadioClose = document.getElementById("global-radio-close");

  function publishRadioStatus(message) {
    if (globalRadioStatus) globalRadioStatus.textContent = message;
    window.dispatchEvent(new CustomEvent("kyw-radio-status", { detail: message }));
  }

  async function playRadioStation(station) {
    if (!globalRadioAudio || !station?.stream_url) {
      throw new Error("Radio playback is unavailable.");
    }
    globalRadioPlayer?.classList.remove("is-hidden");
    globalRadioTitle.textContent = station.name || "Internet radio";
    publishRadioStatus("Connecting to the station stream…");
    globalRadioAudio.pause();
    globalRadioAudio.src = station.stream_url;
    globalRadioAudio.load();
    sessionStorage.setItem("kyw-radio-station", JSON.stringify({
      name: station.name,
      stream_url: station.stream_url,
      lastcheckok: station.lastcheckok,
      playing: true,
    }));
    await globalRadioAudio.play();
  }

  if (globalRadioAudio) {
    globalRadioClose?.addEventListener("click", () => {
      globalRadioAudio.pause();
      globalRadioAudio.removeAttribute("src");
      globalRadioAudio.load();
      sessionStorage.removeItem("kyw-radio-station");
      globalRadioPlayer?.classList.add("is-hidden");
      globalRadioTitle.textContent = "No station selected";
      publishRadioStatus("Playback stopped");
    });

    globalRadioAudio.addEventListener("error", () => {
      publishRadioStatus("This station stream is unavailable or unsupported by your browser.");
    });
    globalRadioAudio.addEventListener("waiting", () => {
      publishRadioStatus("Buffering station stream…");
    });
    globalRadioAudio.addEventListener("playing", () => {
      publishRadioStatus("Playing station stream.");
      const saved = sessionStorage.getItem("kyw-radio-station");
      if (saved) {
        try {
          const station = JSON.parse(saved);
          station.playing = true;
          sessionStorage.setItem("kyw-radio-station", JSON.stringify(station));
        } catch {
          sessionStorage.removeItem("kyw-radio-station");
        }
      }
    });
    globalRadioAudio.addEventListener("pause", () => {
      if (!globalRadioAudio.ended) {
        publishRadioStatus("Playback paused.");
        const saved = sessionStorage.getItem("kyw-radio-station");
        if (saved) {
          try {
            const station = JSON.parse(saved);
            station.playing = false;
            sessionStorage.setItem("kyw-radio-station", JSON.stringify(station));
          } catch {
            sessionStorage.removeItem("kyw-radio-station");
          }
        }
      }
    });

    const savedStation = sessionStorage.getItem("kyw-radio-station");
    if (savedStation) {
      try {
        const station = JSON.parse(savedStation);
        if (station.name && station.stream_url) {
          globalRadioPlayer?.classList.remove("is-hidden");
          globalRadioTitle.textContent = station.name;
          globalRadioAudio.src = station.stream_url;
          if (station.playing) {
            publishRadioStatus("Resuming station stream…");
            globalRadioAudio.play().catch(() => {
              publishRadioStatus("Press play to continue this station.");
            });
          } else {
            publishRadioStatus("Station saved. Press play to continue.");
          }
        }
      } catch {
        sessionStorage.removeItem("kyw-radio-station");
      }
    }
  }

  window.KYW = {
    api,
    element,
    formatDate,
    showMessage,
    showToast,
    setupLocationSuggestions,
    severityRank,
    localToday,
    playRadioStation,
  };
})();
