"use strict";

(() => {
  const { api, element, formatDate, showMessage, showToast } = window.KYW;
  const byId = (id) => document.getElementById(id);

  function makeButton(label, className, action) {
    const button = element("button", `button ${className}`, label);
    button.type = "button";
    button.addEventListener("click", action);
    return button;
  }

  function tripRouteText(trip) {
    return `${trip.origin.name} → ${trip.destination?.name || "Destination not set"}`;
  }

  function tripCard(trip, options = {}) {
    const card = element("article", "trip-card");
    const top = element("div", "trip-card-top");
    top.append(
      element("span", `status-chip ${trip.status === "completed" ? "completed" : ""}`, trip.status),
      element("h3", "", trip.name),
      element("p", "trip-card-route", tripRouteText(trip)),
    );
    const meta = element("div", "trip-card-meta");
    const dates = element(
      "span",
      "",
      `${formatDate(trip.departure_date)}${trip.return_date ? ` – ${formatDate(trip.return_date)}` : ""}`,
    );
    meta.append(dates, element("span", "muted", `${trip.stops.length} stop${trip.stops.length === 1 ? "" : "s"}`));
    const actions = element("div", "trip-card-actions");
    actions.append(
      makeButton("View details", "button-primary", () => {
        window.location.assign(`/trips/${trip.id}`);
      }),
    );
    if (options.manage) {
      actions.append(
        makeButton("Duplicate", "button-outline", async () => {
          try {
            await api(`/api/trips/${trip.id}/duplicate`, { method: "POST" });
            showToast("Trip duplicated.");
            await loadMyTrips();
          } catch (error) {
            showToast(error.message, "error");
          }
        }),
        makeButton("Delete", "button-outline", async () => {
          if (!window.confirm(`Delete "${trip.name}" and its saved stops?`)) return;
          try {
            await api(`/api/trips/${trip.id}`, { method: "DELETE" });
            showToast("Trip deleted.");
            await loadMyTrips();
          } catch (error) {
            showToast(error.message, "error");
          }
        }),
      );
    }
    card.append(top, meta, actions);
    if (options.manage) card.append(editTripDetails(trip));
    return card;
  }

  function editTripDetails(trip) {
    const details = element("details", "trip-edit");
    const summary = element("summary", "", "Edit trip");
    const form = element("form", "trip-edit-grid");
    const name = input("text", "Trip name", trip.name);
    const note = document.createElement("textarea");
    note.value = trip.note || "";
    note.maxLength = 4000;
    note.rows = 3;
    note.setAttribute("aria-label", "Trip note");
    const origin = input("text", "Starting location", trip.origin.name);
    const destination = input("text", "Destination", trip.destination?.name || "");
    const departure = input("date", "Departure date", trip.departure_date);
    departure.min = trip.departure_date;
    const includeReturn = document.createElement("input");
    includeReturn.type = "checkbox";
    includeReturn.checked = Boolean(trip.return_date);
    const returnToggle = element("label", "checkbox-label");
    returnToggle.append(includeReturn, document.createTextNode("Add a return date"));
    const returnDate = input("date", "Return date", trip.return_date || trip.departure_date);
    returnDate.min = departure.value;
    returnDate.disabled = !includeReturn.checked;
    includeReturn.addEventListener("change", () => {
      returnDate.disabled = !includeReturn.checked;
      if (includeReturn.checked && returnDate.value < departure.value) {
        returnDate.value = departure.value;
      }
    });
    departure.addEventListener("change", () => {
      returnDate.min = departure.value;
      if (includeReturn.checked && returnDate.value < departure.value) {
        returnDate.value = departure.value;
      }
    });
    const save = element("button", "button button-primary", "Save changes");
    save.type = "submit";
    form.append(
      labeledControl("Trip name", name),
      labeledControl("Trip note (optional)", note),
      labeledControl("Starting location", origin),
      labeledControl("Destination", destination),
      labeledControl("Departure date", departure),
      returnToggle,
      labeledControl("Return date", returnDate),
      save,
    );
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!name.value.trim() || !origin.value.trim() || !destination.value.trim()) {
        showToast("Trip name, start, and destination are required.", "error");
        return;
      }
      if (includeReturn.checked && returnDate.value < departure.value) {
        showToast("Return date cannot be before departure.", "error");
        return;
      }
      save.disabled = true;
      const payload = {
        name: name.value.trim(),
        note: note.value.trim(),
        origin: { name: origin.value.trim() },
        destination: { name: destination.value.trim() },
        departure_date: departure.value,
        return_date: includeReturn.checked ? returnDate.value : null,
        stops: trip.stops.map((stop) => ({
          name: stop.name,
          lat: stop.lat,
          lon: stop.lon,
        })),
      };
      try {
        await api(`/api/trips/${trip.id}`, {
          method: "PUT",
          body: JSON.stringify(payload),
        });
        showToast("Trip updated.");
        await loadMyTrips();
      } catch (error) {
        showToast(error.message, "error");
        save.disabled = false;
      }
    });
    details.append(summary, form);
    return details;
  }

  function input(type, label, value = "") {
    const control = document.createElement("input");
    control.type = type;
    control.value = value || "";
    control.setAttribute("aria-label", label);
    return control;
  }

  function labeledControl(label, control) {
    const wrapper = element("label", "");
    wrapper.append(document.createTextNode(label), control);
    return wrapper;
  }

  async function loadHome() {
    const container = byId("home-upcoming-trips");
    if (!container) return;
    try {
      const trips = await api("/api/trips");
      const upcoming = trips
        .filter((trip) => trip.status === "upcoming")
        .sort((a, b) => a.departure_date.localeCompare(b.departure_date));
      byId("home-trip-count").textContent = String(upcoming.length);
      byId("home-next-date").textContent = upcoming.length
        ? formatDate(upcoming[0].departure_date)
        : "Not planned yet";
      container.replaceChildren();
      if (!upcoming.length) {
        container.append(emptyState("Your trip list is ready when you are.", "Plan your first trip", "/plan"));
        byId("home-forecast").textContent = "Save a trip to see a forecast";
        byId("home-forecast-detail").textContent = "";
      } else {
        for (const trip of upcoming.slice(0, 3)) {
          container.append(tripCard(trip));
        }
        try {
          const weather = await api(
            `/api/trips/${upcoming[0].id}/weather?travel_date=${encodeURIComponent(upcoming[0].departure_date)}`,
          );
          const point = weather.points?.find((item) => item.forecast?.available);
          if (point) {
            const forecast = point.forecast;
            byId("home-forecast").textContent =
              `${forecast.condition} · ${forecast.temperature_max.toFixed(0)}° / ${forecast.temperature_min.toFixed(0)}°F`;
            byId("home-forecast-detail").textContent =
              `${upcoming[0].origin.name} · Rain chance: ${
                forecast.precipitation_probability === null
                  ? "Unavailable"
                  : `${forecast.precipitation_probability.toFixed(0)}%`
              }`;
          } else {
            byId("home-forecast").textContent = weather.reason || "Forecast not yet available";
            byId("home-forecast-detail").textContent = "";
          }
        } catch {
          byId("home-forecast").textContent = "Forecast unavailable";
          byId("home-forecast-detail").textContent = "Try again closer to departure.";
        }
      }
      try {
        const alertData = await api("/api/alerts");
        const count = alertData.trips.reduce(
          (total, item) => total + item.alerts.length,
          0,
        );
        byId("home-alert-summary").textContent = count
          ? `Weather alerts found for saved trips: ${count}`
          : "No significant active alerts found at checked trip locations.";
      } catch {
        byId("home-alert-summary").textContent =
          "Weather alerts could not be checked right now.";
      }
    } catch (error) {
      container.replaceChildren(emptyState(error.message, "Try again", "/"));
      window.KYW.showMessage(byId("home-alert-summary"), "Trip overview is unavailable.", "error");
    }
  }

  function emptyState(message, actionLabel, href) {
    const state = element("div", "empty-state");
    state.append(
      element("p", "", message),
      Object.assign(element("a", "button button-outline", actionLabel), { href }),
    );
    return state;
  }

  async function loadMyTrips() {
    const container = byId("trips-list");
    if (!container) return;
    const message = byId("trips-message");
    try {
      const trips = await api("/api/trips");
      const search = (byId("trip-search")?.value || "").trim().toLowerCase();
      const status = byId("trip-status-filter")?.value || "all";
      const visible = trips.filter((trip) => {
        const text = `${trip.name} ${trip.origin.name} ${trip.destination?.name || ""}`.toLowerCase();
        return (!search || text.includes(search)) && (status === "all" || trip.status === status);
      });
      container.replaceChildren();
      showMessage(message, `${visible.length} trip${visible.length === 1 ? "" : "s"}`);
      if (!visible.length) {
        container.append(emptyState("No trips match this view.", "Plan a trip", "/plan"));
        return;
      }
      for (const trip of visible) container.append(tripCard(trip, { manage: true }));
    } catch (error) {
      container.replaceChildren();
      showMessage(message, error.message, "error");
    }
  }

  function setupLocationSuggestions(inputNode, suggestionsNode) {
    let timer;
    let requestId = 0;
    inputNode.addEventListener("input", () => {
      inputNode._selectedLocation = null;
      window.clearTimeout(timer);
      const query = inputNode.value.trim();
      suggestionsNode.replaceChildren();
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
            });
            list.append(option);
          }
          if (locations.length) {
            suggestionsNode.append(list);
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

  function locationValue(inputNode) {
    return inputNode._selectedLocation || { name: inputNode.value.trim() };
  }

  function addStopRow(container) {
    const row = element("div", "stop-input-row");
    const inputNode = document.createElement("input");
    inputNode.type = "text";
    inputNode.placeholder = "City or address";
    inputNode.autocomplete = "off";
    inputNode.required = true;
    const suggestionBox = element("div", "suggestions");
    const inputWrap = element("label", "");
    inputWrap.append(document.createTextNode("Stop location"), inputNode, suggestionBox);
    setupLocationSuggestions(inputNode, suggestionBox);
    const remove = makeButton("Remove", "button-outline button-small", () => row.remove());
    row.append(inputWrap, remove);
    container.append(row);
    return inputNode;
  }

  function initPlanPage() {
    const form = byId("plan-trip-form");
    if (!form) return;
    const params = new URLSearchParams(window.location.search);
    const origin = byId("trip-origin");
    const destination = byId("trip-destination");
    const departure = byId("departure-date");
    origin.value = params.get("origin") || "";
    destination.value = params.get("destination") || "";
    departure.value = params.get("departure_date") || window.KYW.localToday;
    departure.min = window.KYW.localToday;
    const originSuggestions = byId("origin-suggestions");
    const destinationSuggestions = byId("destination-suggestions");
    setupLocationSuggestions(origin, originSuggestions);
    setupLocationSuggestions(destination, destinationSuggestions);
    const stops = byId("stop-list");
    byId("add-stop").addEventListener("click", () => addStopRow(stops));
    const hasReturn = byId("has-return-date");
    const returnField = byId("return-date-field");
    const returnDate = byId("return-date");
    returnDate.min = departure.value;
    departure.addEventListener("change", () => {
      returnDate.min = departure.value;
      if (returnDate.value && returnDate.value < departure.value) {
        returnDate.value = departure.value;
      }
    });
    hasReturn.addEventListener("change", () => {
      returnField.classList.toggle("is-hidden", !hasReturn.checked);
      returnDate.required = hasReturn.checked;
      if (hasReturn.checked && !returnDate.value) {
        returnDate.value = departure.value;
      }
    });
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      const message = byId("plan-form-message");
      const submit = form.querySelector('button[type="submit"]');
      submit.disabled = true;
      submit.textContent = "Saving your trip…";
      showMessage(message, "Looking up locations and saving your trip.");
      const stopLocations = [...stops.querySelectorAll("input")].map(locationValue);
      const payload = {
        name: byId("trip-name").value.trim(),
        note: byId("trip-note").value.trim(),
        origin: locationValue(origin),
        destination: locationValue(destination),
        departure_date: departure.value,
        return_date: hasReturn.checked ? returnDate.value : null,
        stops: stopLocations,
      };
      try {
        const trip = await api("/api/trips", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        showToast("Trip saved.");
        window.location.assign(`/trips/${trip.id}`);
      } catch (error) {
        showMessage(message, error.message, "error");
        submit.disabled = false;
        submit.textContent = "Save trip and view details";
      }
    });
  }

  function renderRouteOptions(target, alternatives, trip) {
    target.replaceChildren();
    if (!alternatives?.length) {
      target.append(element("p", "muted", "The routing service did not return alternate routes for these locations."));
      return;
    }
    alternatives.forEach(async (route, index) => {
      const card = element("article", "route-option");
      card.append(
        element("span", "category-chip", `Option ${index + 1}`),
        element("h3", "", `${route.distance_km.toFixed(1)} km`),
        element(
          "p",
          "muted",
          route.duration_minutes === null
            ? "Estimated duration unavailable"
            : `${(route.duration_minutes / 60).toFixed(1)} hours estimated`,
        ),
      );
      const weatherSummary = element("p", "muted", "Checking forecast concerns…");
      card.append(weatherSummary);
      target.append(card);
      try {
        const data = await api("/api/routes/weather", {
          method: "POST",
          body: JSON.stringify({
            points: route.points.map(([lat, lon], pointIndex) => ({
              label: `Point ${pointIndex + 1}`,
              lat,
              lon,
            })),
            travel_date: trip.departure_date,
          }),
        });
        const concerns = data.points.flatMap((point) => point.concerns || []);
        weatherSummary.textContent = data.available
          ? `Weather flags: ${[...new Set(concerns)].join(", ") || "none identified"}`
          : data.reason;
      } catch {
        weatherSummary.textContent = "Alternative-route forecast unavailable.";
      }
    });
  }

  function renderAlerts(target, alerts) {
    target.replaceChildren();
    if (!alerts.length) {
      target.append(element("p", "muted", "No active NWS alerts were returned at the checked route locations."));
      return;
    }
    for (const alert of alerts) {
      const card = element("article", `alert-card ${String(alert.severity).toLowerCase()}`);
      card.append(
        element("h3", "", `${alert.title} · ${alert.severity}`),
        element("p", "alert-meta", `Affects ${alert.locations.join(", ")}`),
        element("p", "alert-meta", `Area: ${alert.area} · Effective: ${alert.effective} · Expires: ${alert.expires}`),
        element("p", "", alert.description),
      );
      if (alert.instruction) {
        const details = document.createElement("details");
        const summary = element("summary", "", "Official instructions");
        details.append(summary, element("p", "", alert.instruction));
        card.append(details);
      }
      const link = safeOfficialLink(alert.url);
      if (link) card.append(link);
      target.append(card);
    }
  }

  function safeOfficialLink(value) {
    if (!value) return null;
    let url;
    try {
      url = new URL(value);
    } catch {
      return null;
    }
    if (
      url.protocol !== "https:"
      || !(url.hostname === "weather.gov" || url.hostname.endsWith(".weather.gov"))
    ) return null;
    const link = element("a", "text-link", "Open official NWS alert ↗");
    link.href = url.href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  }

  function renderMetric(container, label, value) {
    const card = element("article", "metric-card");
    card.append(element("span", "", label), element("strong", "", value));
    container.append(card);
  }

  function setupTripCostCalculator(tripId, distanceKm) {
    const form = byId("trip-cost-form");
    if (!form) return;
    const mpg = byId("cost-mpg");
    const price = byId("cost-fuel-price");
    const tolls = byId("cost-toll-budget");
    const roundTrip = byId("cost-roundtrip");
    const estimate = byId("cost-estimate");
    const message = byId("cost-message");
    const currency = new Intl.NumberFormat(undefined, {
      style: "currency",
      currency: "USD",
    });

    function updateEstimate() {
      const efficiency = Number(mpg.value);
      const fuelPrice = Number(price.value);
      if (!mpg.value || !price.value || efficiency <= 0 || fuelPrice < 0) {
        estimate.textContent =
          "Enter fuel economy and a fuel price assumption to estimate fuel costs.";
        return;
      }
      const multiplier = roundTrip.checked ? 2 : 1;
      const distanceMiles = (distanceKm / 1.609344) * multiplier;
      const gallons = distanceMiles / efficiency;
      const fuelCost = gallons * fuelPrice;
      const tollCost = tolls.value ? Number(tolls.value) * multiplier : null;
      const total = fuelCost + (tollCost || 0);
      const tollSummary = tollCost === null
        ? "Tolls excluded"
        : `entered toll budget ${currency.format(tollCost)}`;
      estimate.textContent =
        `${distanceMiles.toFixed(0)} mi · ${gallons.toFixed(1)} gal · ` +
        `Fuel ${currency.format(fuelCost)} · ${tollSummary} · ` +
        `Estimated total ${currency.format(total)}`;
    }

    for (const control of [mpg, price, tolls, roundTrip]) {
      control.addEventListener("input", updateEstimate);
      control.addEventListener("change", updateEstimate);
    }
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      const button = form.querySelector('button[type="submit"]');
      button.disabled = true;
      try {
        await api(`/api/trips/${tripId}/costs`, {
          method: "PUT",
          body: JSON.stringify({
            fuel_efficiency_mpg: mpg.value ? Number(mpg.value) : null,
            fuel_price_per_gallon: price.value ? Number(price.value) : null,
            toll_budget: tolls.value ? Number(tolls.value) : null,
            round_trip: roundTrip.checked,
          }),
        });
        showMessage(message, "Your cost assumptions were saved.", "success");
      } catch (error) {
        showMessage(message, error.message, "error");
      } finally {
        button.disabled = false;
      }
    });

    api(`/api/trips/${tripId}/costs`).then((preferences) => {
      mpg.value = preferences.fuel_efficiency_mpg ?? "";
      price.value = preferences.fuel_price_per_gallon ?? "";
      tolls.value = preferences.toll_budget ?? "";
      roundTrip.checked = preferences.round_trip;
      updateEstimate();
    }).catch((error) => {
      showMessage(message, `Saved cost assumptions could not be loaded: ${error.message}`, "error");
    });
  }

  function renderOverviewWeather(weather) {
    const target = byId("overview-weather-summary");
    if (!target) return;
    const available = (weather.points || []).filter(
      (point) => point.forecast?.available,
    );
    if (!available.length) {
      target.textContent = weather.reason || "Forecast data is not available for this trip date.";
      return;
    }
    const start = available[0];
    const forecast = start.forecast;
    const coverage = `${available.length} of ${weather.points.length} sampled locations`;
    target.textContent =
      `${coverage} have forecast data. At ${start.label}: ${forecast.condition}, ` +
      `${forecast.temperature_max}° / ${forecast.temperature_min}°F. ` +
      "Forecast availability depends on the travel date.";
  }

  function setupTabs() {
    const buttons = [...document.querySelectorAll(".tab-button")];
    if (!buttons.length) return;
    for (const button of buttons) {
      button.addEventListener("click", () => {
        for (const item of buttons) {
          const selected = item === button;
          item.classList.toggle("is-active", selected);
          item.setAttribute("aria-selected", String(selected));
        }
        for (const panel of document.querySelectorAll(".tab-panel")) {
          const visible = panel.dataset.panel === button.dataset.tab;
          panel.hidden = !visible;
          panel.classList.toggle("is-visible", visible);
        }
        const activePanel = document.querySelector(`[data-panel="${button.dataset.tab}"]`);
        window.requestAnimationFrame(() => {
          for (const target of activePanel?.querySelectorAll(".map-frame") || []) {
            const map = target._kywMap;
            if (!map) continue;
            map.invalidateSize();
            if (map._kywBounds?.length) {
              map.fitBounds(map._kywBounds, { padding: [24, 24], maxZoom: 12 });
            }
          }
        });
      });
    }
  }

  async function loadTripDetails() {
    const root = byId("trip-details");
    if (!root) return;
    const tripId = root.dataset.tripId;
    const message = byId("trip-details-message");
    let trip;
    try {
      trip = await api(`/api/trips/${tripId}`);
    } catch (error) {
      showMessage(message, error.message, "error");
      return;
    }

    byId("trip-title").textContent = trip.name;
    const tripNote = byId("trip-note-panel");
    if (tripNote && trip.note) {
      byId("trip-note-text").textContent = trip.note;
      tripNote.hidden = false;
    }
    byId("trip-subtitle").textContent =
      `${trip.origin.name} → ${trip.destination?.name || "Destination not set"} · ${formatDate(trip.departure_date)}${trip.return_date ? ` – ${formatDate(trip.return_date)}` : ""}`;
    const directions = new URL("https://www.google.com/maps/dir/");
    directions.searchParams.set("api", "1");
    directions.searchParams.set("origin", `${trip.origin.lat},${trip.origin.lon}`);
    if (trip.destination) {
      directions.searchParams.set(
        "destination",
        `${trip.destination.lat},${trip.destination.lon}`,
      );
    }
    directions.searchParams.set("travelmode", "driving");
    byId("open-directions").href = directions.href;

    const metrics = byId("trip-metrics");
    metrics.replaceChildren();
    renderMetric(metrics, "Road distance", "Loading route…");
    renderMetric(metrics, "Estimated duration", "Loading route…");
    renderMetric(metrics, "Intermediate stops", trip.stops.length);

    const stopList = byId("trip-stops-list");
    stopList.replaceChildren();
    for (const stop of trip.stops) {
      const chip = element("span", "category-chip", stop.name);
      const remove = makeButton("Remove", "button-outline button-small", async () => {
        if (!window.confirm(`Remove ${stop.name} from this trip?`)) return;
        try {
          await api(`/api/trips/${tripId}/stops/${stop.id}`, { method: "DELETE" });
          window.location.reload();
        } catch (error) {
          showToast(error.message, "error");
        }
      });
      const wrapper = element("span", "stop-chip");
      wrapper.append(chip, remove);
      stopList.append(wrapper);
    }
    addStopEditor(tripId, stopList);

    let route = null;
    const mapState = { weather: null, alternatives: [], alerts: [] };
    const updateRouteMap = () => {
      if (!route) return;
      window.KYWMaps.renderRouteMap(
        byId("route-map"),
        trip,
        route,
        mapState.alternatives,
        mapState.alerts,
        [],
        mapState.weather,
      );
    };

    setupTabs();

    api(`/api/trips/${tripId}/route`).then((routeData) => {
      route = routeData;
      const routeMetrics = byId("trip-metrics");
      routeMetrics.replaceChildren();
      renderMetric(routeMetrics, "Road distance", `${route.distance_km.toFixed(1)} km`);
      renderMetric(
        routeMetrics,
        "Estimated duration",
        route.duration_minutes === null
          ? "Unavailable"
          : `${(route.duration_minutes / 60).toFixed(1)} hours`,
      );
      renderMetric(routeMetrics, "Intermediate stops", trip.stops.length);
      byId("trip-route-summary").textContent = `${route.method}. ${route.note}`;
      const directionsList = byId("route-directions");
      directionsList.replaceChildren();
      for (const line of route.directions || []) {
        directionsList.append(element("li", "", line));
      }

      updateRouteMap();
      setupTripCostCalculator(tripId, route.distance_km);

      void window.KYWWeather.renderDepartureComparison(trip).catch((error) => {
        const comparison = byId("departure-comparison");
        if (comparison) comparison.textContent = `Hourly forecast unavailable: ${error.message}`;
      });
      api(`/api/trips/${tripId}/weather`).then((weather) => {
        mapState.weather = weather;
        renderOverviewWeather(weather);
        window.KYWWeather.renderRouteWeather(
          weather,
          "route-weather-table",
          "route-weather-summary",
        );
        updateRouteMap();
      }).catch((error) => {
        byId("overview-weather-summary").textContent =
          `Forecast information is unavailable: ${error.message}`;
        showMessage(byId("route-weather-summary"), error.message, "error");
      });
      api(`/api/trips/${tripId}/impact`).then((impact) => {
        mapState.alerts = impact.alerts || [];
        renderImpact(impact);
        updateRouteMap();
      }).catch((error) => {
        byId("impact-summary").replaceChildren(
          element("p", "muted", `Travel impact is unavailable: ${error.message}`),
        );
      });

      const alternativesRequest = trip.stops.length
        ? Promise.resolve({ alternatives: [] })
        : api(`/api/trips/${tripId}/route/alternatives`);
      alternativesRequest.then((result) => {
        mapState.alternatives = result.alternatives || [];
        renderRouteOptions(byId("route-alternatives"), mapState.alternatives, trip);
        updateRouteMap();
      }).catch((error) => {
        byId("route-alternatives").replaceChildren(
          element("p", "muted", `Route options are unavailable: ${error.message}`),
        );
      });
    }).catch((error) => {
      showMessage(byId("trip-route-summary"), error.message, "error");
      const routeMetrics = byId("trip-metrics");
      routeMetrics.replaceChildren();
      renderMetric(routeMetrics, "Road distance", "Unavailable");
      renderMetric(routeMetrics, "Estimated duration", "Unavailable");
      renderMetric(routeMetrics, "Intermediate stops", trip.stops.length);
    });
  }

  function addStopEditor(tripId, target) {
    const form = element("form", "stop-input-row");
    const inputNode = document.createElement("input");
    inputNode.type = "text";
    inputNode.placeholder = "Add a city or address";
    inputNode.setAttribute("aria-label", "Add an intermediate stop");
    const button = element("button", "button button-outline", "Add stop");
    button.type = "submit";
    const message = element("span", "form-message");
    message.setAttribute("role", "status");
    form.append(inputNode, button, message);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!inputNode.value.trim()) {
        showMessage(message, "Enter a stop location.", "error");
        return;
      }
      button.disabled = true;
      button.textContent = "Adding stop…";
      showMessage(message, "Looking up and saving the stop.");
      try {
        await api(`/api/trips/${tripId}/stops`, {
          method: "POST",
          body: JSON.stringify({ name: inputNode.value.trim() }),
        });
        showMessage(message, "Stop saved. Updating the route.", "success");
        window.location.reload();
      } catch (error) {
        showMessage(message, error.message, "error");
        button.disabled = false;
        button.textContent = "Add stop";
      }
    });
    target.append(form);
  }

  function renderImpact(data) {
    const summary = byId("impact-summary");
    summary.replaceChildren(
      element("h3", "", data.summary.status),
      element("p", "", data.summary.explanation),
    );
    if (data.summary.weather_concerns?.length) {
      const list = document.createElement("ul");
      for (const item of data.summary.weather_concerns) {
        list.append(element("li", "", `${item.location}: ${item.concerns.join("; ")}`));
      }
      summary.append(list);
    }
    if (data.summary.unavailable_alert_locations?.length) {
      summary.append(
        element(
          "p",
          "muted",
          `NWS checks unavailable at ${data.summary.unavailable_alert_locations.join(", ")}`,
        ),
      );
    }
    renderAlerts(byId("trip-alerts"), data.alerts || []);
    renderRoadEvents(data);
  }

  function renderRoadEvents(data) {
    const status = byId("road-events-status");
    const target = byId("road-events");
    const events = data.route_events;
    showMessage(
      status,
      data.summary.road_status || "Live road-event information is unavailable.",
    );
    target.replaceChildren();
    if (events === null || events === undefined) return;
    if (!events.length) {
      target.append(
        element(
          "p",
          "muted",
          "No current DriveNC road events were found near the route. This feed covers North Carolina only; conditions can change.",
        ),
      );
      return;
    }
    for (const event of events) {
      const card = element("article", "alert-card road-event-card");
      card.append(
        element("h3", "", event.title || "Road event"),
        element(
          "p",
          "alert-meta",
          [event.road, event.county].filter(Boolean).join(" · ") || "Location details not provided",
        ),
      );
      if (event.description) card.append(element("p", "", event.description));
      if (event.start || event.planned_end) {
        card.append(
          element(
            "p",
            "alert-meta",
            `Start: ${event.start || "Not provided"} · Planned end: ${event.planned_end || "Not provided"}`,
          ),
        );
      }
      target.append(card);
    }
  }

  function setupNearbyServices() {
    const list = byId("nearby-stops");
    const form = byId("nearby-search-form");
    const inputNode = byId("nearby-location");
    if (!list || !form || !inputNode) return () => {};
    const categories = byId("nearby-categories");
    const status = byId("nearby-service-status");
    const suggestions = byId("nearby-location-suggestions");
    setupLocationSuggestions(inputNode, suggestions);
    let selectedCategory = null;
    let availableStops = [];
    let resolvedOrigin = null;
    function renderCategoryFilters() {
      categories.replaceChildren();
      const types = [...new Set(availableStops.map((item) => item.category))];
      const allButton = makeButton("All services", "button-outline button-small filter-chip", () => {
        selectedCategory = null;
        renderCategoryFilters();
        renderStopCards();
      });
      allButton.setAttribute("aria-pressed", String(selectedCategory === null));
      categories.append(allButton);
      for (const type of types) {
        const button = makeButton(type, "button-outline button-small filter-chip", () => {
          selectedCategory = selectedCategory === type ? null : type;
          renderCategoryFilters();
          renderStopCards();
        });
        button.setAttribute("aria-pressed", String(selectedCategory === type));
        categories.append(button);
      }
    }
    function renderStopCards() {
      const filtered = selectedCategory
        ? availableStops.filter((stop) => stop.category === selectedCategory)
        : availableStops;
      list.replaceChildren();
      if (!filtered.length) {
        list.append(
          element(
            "p",
            "muted",
            availableStops.length
              ? "No mapped services match these filters."
              : "No nearby services were found. Try another location.",
          ),
        );
        return;
      }
      for (const stop of filtered) {
        const card = element("article", "stop-card");
        card.append(
          element("span", "category-chip", stop.category),
          element("h3", "", stop.name),
          element("p", "muted", `${stop.distance_km.toFixed(1)} km from your location`),
        );
        if (stop.address) card.append(element("p", "muted", stop.address));
        if (stop.opening_hours) card.append(element("p", "muted", `Hours: ${stop.opening_hours}`));
        const link = document.createElement("a");
        link.className = "text-link";
        const coordinatesAvailable =
          stop.lat !== null && stop.lat !== undefined &&
          stop.lon !== null && stop.lon !== undefined &&
          Number.isFinite(Number(stop.lat)) && Number.isFinite(Number(stop.lon));
        const mapsQuery = coordinatesAvailable
          ? `${stop.lat},${stop.lon}`
          : [stop.name, stop.address].filter(Boolean).join(", ");
        const mapsUrl = new URL("https://www.google.com/maps/dir/");
        mapsUrl.searchParams.set("api", "1");
        if (resolvedOrigin) {
          mapsUrl.searchParams.set(
            "origin",
            `${resolvedOrigin.lat},${resolvedOrigin.lon}`,
          );
        }
        mapsUrl.searchParams.set("destination", mapsQuery);
        link.href = mapsUrl.href;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "Directions on Google Maps ↗";
        card.append(link);
        list.append(card);
      }
    }
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      const button = form.querySelector('button[type="submit"]');
      button.disabled = true;
      button.textContent = "Searching nearby…";
      showMessage(status, "Looking up your location and nearby map listings.");
      list.replaceChildren();
      try {
        const result = await api("/api/locations/nearby", {
          method: "POST",
          body: JSON.stringify(
            inputNode._selectedLocation || { name: inputNode.value.trim() },
          ),
        });
        resolvedOrigin = result.location;
        availableStops = result.services;
        selectedCategory = null;
        showMessage(
          status,
          `${availableStops.length} nearby service${availableStops.length === 1 ? "" : "s"} found within 5 km of ${result.location.name}. Listings may be incomplete.`,
        );
        renderCategoryFilters();
        renderStopCards();
      } catch (error) {
        const retry = makeButton("Try again", "button-outline button-small", () => {
          form.requestSubmit();
        });
        showMessage(status, error.message, "error");
        list.replaceChildren(element("p", "muted", error.message), retry);
      } finally {
        button.disabled = false;
        button.textContent = "Find nearby stops";
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    loadHome();
    loadMyTrips();
    initPlanPage();
    setupNearbyServices();
    loadTripDetails();
  });
})();
