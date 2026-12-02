"use strict";

(() => {
  const { api, element, severityRank, showMessage } = window.KYW;
  const list = document.getElementById("alerts-list");
  if (!list) return;
  const status = document.getElementById("alerts-status");
  const tripFilter = document.getElementById("alert-trip-filter");
  const severityFilter = document.getElementById("alert-severity-filter");
  let tripGroups = [];

  function safeOfficialLink(value) {
    if (!value) return null;
    try {
      const url = new URL(value);
      if (url.protocol !== "https:" || !(url.hostname === "weather.gov" || url.hostname.endsWith(".weather.gov"))) {
        return null;
      }
      const link = element("a", "text-link", "Open official NWS alert ↗");
      link.href = url.href;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      return link;
    } catch {
      return null;
    }
  }

  function render() {
    list.replaceChildren();
    const selectedTrip = tripFilter.value;
    const minimumSeverity = severityRank(severityFilter.value);
    const visibleGroups = tripGroups.filter(
      (group) => selectedTrip === "all" || String(group.trip.id) === selectedTrip,
    );
    const visibleAlerts = visibleGroups.flatMap((group) =>
      group.alerts
        .filter((alert) => severityRank(alert.severity) >= minimumSeverity)
        .map((alert) => ({ trip: group.trip, alert })),
    );
    if (!visibleAlerts.length) {
      showMessage(
        status,
        tripGroups.length
          ? "No active alerts match these filters."
          : "No active NWS alerts were returned for upcoming trips.",
      );
      return;
    }
    showMessage(status, `${visibleAlerts.length} alert listing(s) found.`);
    for (const { trip, alert } of visibleAlerts) {
      const card = element("article", `alert-card ${String(alert.severity).toLowerCase()}`);
      card.append(
        element("p", "eyebrow", trip.name),
        element("h2", "", `${alert.title} · ${alert.severity}`),
        element("p", "alert-meta", `Affects ${alert.locations.join(", ")}`),
        element(
          "p",
          "alert-meta",
          `Area: ${alert.area} · Effective: ${alert.effective} · Expires: ${alert.expires}`,
        ),
        element("p", "", alert.description),
      );
      if (alert.instruction) {
        const details = document.createElement("details");
        details.append(
          element("summary", "", "Official instructions"),
          element("p", "", alert.instruction),
        );
        card.append(details);
      }
      const link = safeOfficialLink(alert.url);
      if (link) card.append(link);
      list.append(card);
    }
  }

  async function loadAlerts() {
    showMessage(status, "Checking official alerts…");
    try {
      const result = await api("/api/alerts");
      tripGroups = result.trips || [];
      tripFilter.replaceChildren(new Option("All upcoming trips", "all"));
      for (const group of tripGroups) {
        tripFilter.append(new Option(group.trip.name, String(group.trip.id)));
      }
      render();
    } catch (error) {
      showMessage(status, error.message, "error");
      list.replaceChildren();
    }
  }

  tripFilter.addEventListener("change", render);
  severityFilter.addEventListener("change", render);
  loadAlerts();
})();
