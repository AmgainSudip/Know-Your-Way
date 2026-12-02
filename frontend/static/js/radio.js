"use strict";

(() => {
  const { api, element, showMessage } = window.KYW;
  const form = document.getElementById("radio-search-form");
  if (!form) return;

  const queryInput = document.getElementById("radio-query");
  const tagInput = document.getElementById("radio-tag");
  const results = document.getElementById("radio-results");
  const status = document.getElementById("radio-status");
  const playerTitle = document.getElementById("radio-player-title");
  const playerStatus = document.getElementById("radio-player-status");
  let searchNumber = 0;
  let activeStation = null;

  const savedStation = sessionStorage.getItem("kyw-radio-station");
  if (savedStation) {
    try {
      const station = JSON.parse(savedStation);
      if (station.name) {
        activeStation = station;
        playerTitle.textContent = station.name;
        playerStatus.textContent = "Station is available in the background player.";
      }
    } catch {
      sessionStorage.removeItem("kyw-radio-station");
    }
  }

  async function searchStations(event) {
    event?.preventDefault();
    const requestNumber = ++searchNumber;
    const query = queryInput.value.trim();
    const tag = tagInput.value.trim();
    const params = new URLSearchParams();
    if (query) params.set("q", query);
    if (tag) params.set("tag", tag);
    const queryString = params.toString();
    showMessage(status, "Searching the Radio Browser directory…");
    results.replaceChildren();
    try {
      const data = await api(`/api/radio/stations${queryString ? `?${queryString}` : ""}`);
      if (requestNumber !== searchNumber) return;
      if (!data.stations.length) {
        showMessage(status, "No stations matched. Try a broader name or genre.");
        return;
      }
      showMessage(status, `${data.stations.length} station${data.stations.length === 1 ? "" : "s"} found.`);
      for (const station of data.stations) {
        results.append(stationCard(station));
      }
    } catch (error) {
      if (requestNumber !== searchNumber) return;
      showMessage(status, error.message, "error");
    }
  }

  function stationCard(station) {
    const card = element("article", "station-card");
    const copy = element("div", "station-copy");
    copy.append(
      element("span", "category-chip", station.country || "Internet radio"),
      element("h2", "", station.name),
    );
    const metadata = [
      station.tags ? station.tags.split(",").slice(0, 4).join(", ") : "",
      [station.codec, station.bitrate ? `${station.bitrate} kbps` : ""]
        .filter(Boolean)
        .join(" · "),
      station.lastcheckoktime
        ? `Directory last checked ${new Date(station.lastcheckoktime).toLocaleString()}`
        : "Stream status not confirmed by the directory",
    ].filter(Boolean);
    for (const line of metadata) {
      copy.append(element("p", "station-metadata", line));
    }
    if (station.homepage) {
      const homepage = element("a", "text-link", "Station website ↗");
      homepage.href = station.homepage;
      homepage.target = "_blank";
      homepage.rel = "noopener noreferrer";
      copy.append(homepage);
    }
    const playButton = element("button", "button button-primary", "Play");
    playButton.type = "button";
    playButton.addEventListener("click", () => playStation(station, playButton));
    card.append(copy, playButton);
    return card;
  }

  async function playStation(station, button) {
    activeStation = station;
    playerTitle.textContent = station.name;
    playerStatus.textContent = "Connecting to the station stream…";
    for (const control of results.querySelectorAll(".station-card button")) {
      control.textContent = "Play";
    }
    button.textContent = "Selected";

    void api(`/api/radio/stations/${encodeURIComponent(station.stationuuid)}/click`, {
      method: "POST",
    }).catch(() => {
      if (activeStation === station) {
        playerStatus.textContent = "Station selected; directory popularity tracking is unavailable.";
      }
    });

    try {
      await window.KYW.playRadioStation(station);
      playerStatus.textContent = station.lastcheckok
        ? "Playing · the directory reported this stream online at its last check; availability can change."
        : "Playing · this stream has not been recently confirmed by the directory.";
    } catch {
      playerStatus.textContent =
        "Playback did not start. This stream may be offline or unsupported by your browser.";
    }
  }

  window.addEventListener("kyw-radio-status", (event) => {
    if (!activeStation || !event.detail) return;
    playerStatus.textContent = event.detail;
  });
  form.addEventListener("submit", searchStations);
  void searchStations();
})();
