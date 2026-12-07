"use strict";

(() => {
  const { api, element, formatDate, showMessage, showToast, setupLocationSuggestions } = window.KYW;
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

  function setupItineraryAndExpenses(trip) {
    const id = trip.id;
    const dayMin = trip.departure_date;
    const dayMax = trip.return_date || trip.departure_date;
    const itineraryForm = byId("itinerary-form");
    const expenseForm = byId("trip-expense-form");
    const budgetForm = byId("trip-budget-form");
    const costForm = byId("trip-cost-form");
    let routeDistanceKm = null;
    const itineraryPayload = (stop, changes = {}) => ({
      title: stop.title,
      category: stop.category,
      stop_date: stop.stop_date,
      arrival_time: stop.arrival_time,
      duration_minutes: stop.duration_minutes,
      actual_arrival: stop.actual_arrival || null,
      completed_at: stop.completed_at || null,
      note: stop.note || "",
      lat: stop.lat ?? null,
      lon: stop.lon ?? null,
      ...changes,
    });
    for (const control of [itineraryForm?.elements.stop_date, expenseForm?.elements.expense_date]) {
      if (control) { control.min = dayMin; control.max = dayMax; control.value = dayMin; }
    }
    const money = (amount, currency) => {
      try { return new Intl.NumberFormat(undefined, { style: "currency", currency }).format(amount); }
      catch { return `${currency} ${Number(amount).toFixed(2)}`; }
    };
    async function loadItinerary() {
      const { stops } = await api(`/api/trips/${id}/itinerary`);
      const list = byId("itinerary-list");
      list.replaceChildren();
      if (!stops.length) list.append(element("p", "muted", "No timed stops yet. Add meals, breaks, fuel, lodging, or activities to build a day-by-day plan."));
      const groups = new Map();
      for (const [index, stop] of stops.entries()) {
        if (!groups.has(stop.stop_date)) groups.set(stop.stop_date, []);
        groups.get(stop.stop_date).push({ index, stop });
      }
      for (const [date, dayStops] of groups) {
        const day = element("section", "itinerary-day");
        day.append(element("h3", "itinerary-day-heading", formatDate(date)));
        for (const { index, stop } of dayStops) {
          const card = element("article", `itinerary-card${stop.completed_at ? " is-complete" : ""}`);
          const title = element("div", "itinerary-card-title");
          title.append(element("span", `status-chip${stop.completed_at ? " completed" : ""}`, stop.category), element("h4", "", stop.title));
          const eta = stop.adjusted_eta !== stop.arrival_time ? ` · adjusted ${stop.adjusted_eta}` : "";
          card.append(title, element("p", "itinerary-time", `Planned ${stop.arrival_time}${eta} · ${stop.duration_minutes} min`));
          if (stop.actual_arrival) card.append(element("p", "muted", `Actual arrival: ${new Date(stop.actual_arrival).toLocaleString()}`));
          if (stop.completed_at) card.append(element("p", "muted", `Completed: ${new Date(stop.completed_at).toLocaleString()}`));
          if (stop.note) card.append(element("p", "muted", stop.note));
          const actualDetails = element("details", "actual-time-details");
          actualDetails.append(element("summary", "", "Record actual times"));
          const actualForm = element("form", "actual-arrival-form");
          const actual = document.createElement("input");
          actual.type = "datetime-local";
          actual.setAttribute("aria-label", `Actual arrival at ${stop.title}`);
          const completed = document.createElement("input");
          completed.type = "datetime-local";
          completed.setAttribute("aria-label", `Actual completion at ${stop.title}`);
          if (stop.actual_arrival) actual.value = stop.actual_arrival.slice(0, 16);
          if (stop.completed_at) completed.value = stop.completed_at.slice(0, 16);
          const markTimes = element("button", "button button-outline button-small", "Save actual times");
          markTimes.type = "submit";
          actualForm.append(
            labeledControl("Actual arrival", actual),
            labeledControl("Actual completion", completed),
            markTimes,
          );
          actualForm.addEventListener("submit", async (event) => {
            event.preventDefault();
            const payload = itineraryPayload(stop, {
              actual_arrival: actual.value ? new Date(actual.value).toISOString() : null,
              completed_at: completed.value ? new Date(completed.value).toISOString() : null,
            });
            try {
              await api(`/api/trips/${id}/itinerary/${stop.id}`, { method: "PUT", body: JSON.stringify(payload) });
              await loadItinerary();
            } catch (error) { showToast(error.message, "error"); }
          });
          actualDetails.append(actualForm);
          const up = makeButton("Move up", "button-outline button-small", () => move(index, -1));
          const down = makeButton("Move down", "button-outline button-small", () => move(index, 1));
          up.disabled = index === 0 || stops[index - 1]?.stop_date !== stop.stop_date;
          down.disabled = index === stops.length - 1 || stops[index + 1]?.stop_date !== stop.stop_date;
          const edit = makeButton("Edit", "button-outline button-small", async () => {
            const title = window.prompt("Stop name", stop.title);
            if (title === null) return;
            const arrival = window.prompt("Planned arrival (HH:MM)", stop.arrival_time);
            if (arrival === null) return;
            const duration = window.prompt("Planned duration in minutes", String(stop.duration_minutes));
            if (duration === null) return;
            try {
              await api(`/api/trips/${id}/itinerary/${stop.id}`, { method: "PUT", body: JSON.stringify({
                ...itineraryPayload(stop), title, arrival_time: arrival, duration_minutes: Number(duration),
              }) });
              await loadItinerary();
            } catch (error) { showToast(error.message, "error"); }
          });
          const complete = makeButton(
            stop.completed_at ? "Reopen" : "Mark complete",
            "button-outline button-small",
            async () => {
              try {
                await api(`/api/trips/${id}/itinerary/${stop.id}`, {
                  method: "PUT",
                  body: JSON.stringify({
                    ...itineraryPayload(stop),
                    completed_at: stop.completed_at ? null : new Date().toISOString(),
                  }),
                });
                await loadItinerary();
              } catch (error) { showToast(error.message, "error"); }
            },
          );
          const remove = makeButton("Remove", "button-outline button-small", async () => {
            if (!window.confirm(`Remove ${stop.title} from this itinerary?`)) return;
            try { await api(`/api/trips/${id}/itinerary/${stop.id}`, { method: "DELETE" }); await loadItinerary(); }
            catch (error) { showToast(error.message, "error"); }
          });
          const actions = element("div", "button-row itinerary-actions");
          actions.append(complete, up, down, edit, remove);
          card.append(actualDetails, actions);
          day.append(card);
        }
        list.append(day);
      }
    }
    async function move(index, offset) {
      try {
        const { stops } = await api(`/api/trips/${id}/itinerary`);
        const destination = index + offset; [stops[index], stops[destination]] = [stops[destination], stops[index]];
        await api(`/api/trips/${id}/itinerary/order`, { method: "PUT", body: JSON.stringify({ stop_ids: stops.map((stop) => stop.id) }) });
        await loadItinerary();
      } catch (error) { showToast(error.message, "error"); }
    }
    itineraryForm?.addEventListener("submit", async (event) => {
      event.preventDefault(); if (!itineraryForm.reportValidity()) return;
      const data = new FormData(itineraryForm);
      try {
        await api(`/api/trips/${id}/itinerary`, { method: "POST", body: JSON.stringify({
          title: data.get("title"), category: data.get("category"), stop_date: data.get("stop_date"),
          arrival_time: data.get("arrival_time"), duration_minutes: Number(data.get("duration_minutes")), note: data.get("note") || "",
        }) }); itineraryForm.reset(); itineraryForm.elements.stop_date.value = dayMin; itineraryForm.elements.duration_minutes.value = 30; await loadItinerary();
      } catch (error) { showToast(error.message, "error"); }
    });
    async function loadExpenses() {
      const data = await api(`/api/trips/${id}/expenses`);
      const summary = byId("expense-summary"); summary.replaceChildren();
      const currencies = Object.entries(data.totals);
      const actual = data.totals[data.currency]?.actual || 0;
      if (data.budget === null) {
        summary.append(element("p", "", `Spent ${money(actual, data.currency)}`));
        summary.append(element("p", "muted", currencies.length ? `${data.expenses.length} expense${data.expenses.length === 1 ? "" : "s"} recorded · Set a budget to track what remains.` : "No expenses recorded yet."));
      } else {
        summary.append(element("p", "", `${money(actual, data.currency)} spent of ${money(data.budget, data.currency)}`));
        summary.append(element("p", "muted", `${money(data.remaining, data.currency)} remaining`));
      }
      if (budgetForm && document.activeElement !== budgetForm.elements.trip_budget) {
        budgetForm.elements.trip_budget.value = data.budget ?? "";
      }
      for (const [code, total] of currencies) {
        if (code !== data.currency) summary.append(element("p", "muted", `${code}: ${money(total.actual, code)} recorded`));
      }
      const list = byId("expense-list"); list.replaceChildren();
      for (const expense of data.expenses) {
        const row = element("article", "expense-row");
        row.append(
          element("div", "", `${expense.title} · ${expense.category} · ${formatDate(expense.expense_date)}`),
          element("strong", "", money(expense.amount, expense.currency)),
        );
        const edit = makeButton("Edit", "button-outline button-small", () => editExpense(expense));
        const remove = makeButton("Delete", "button-outline button-small", async () => {
          try { await api(`/api/trips/${id}/expenses/${expense.id}`, { method: "DELETE" }); await loadExpenses(); }
          catch (error) { showToast(error.message, "error"); }
        }); row.append(edit, remove); list.append(row);
      }
      byId("trip-summary-panel").hidden = !(await api(`/api/trips/${id}/progress`)).completed_at;
      if (!byId("trip-summary-panel").hidden) {
        const content = byId("trip-summary-content"); content.replaceChildren(element("p", "", `${trip.name} · ${data.expenses.length} expenses`));
        for (const [code, total] of currencies) {
          content.append(element("p", "", `${code}: ${money(total.actual, code)} recorded`));
        }
      }
    }
    budgetForm?.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!budgetForm.reportValidity()) return;
      const submit = budgetForm.querySelector('button[type="submit"]');
      submit.disabled = true;
      try {
        const preferences = await api(`/api/trips/${id}/costs`);
        const value = budgetForm.elements.trip_budget.value;
        await api(`/api/trips/${id}/costs`, {
          method: "PUT",
          body: JSON.stringify({
            ...preferences,
            trip_budget: value === "" ? null : Number(value),
          }),
        });
        await loadExpenses();
        showToast("Trip budget saved.");
      } catch (error) {
        showMessage(byId("trip-details-message"), error.message, "error");
      } finally {
        submit.disabled = false;
      }
    });
    function updateCostEstimate() {
      const target = byId("trip-cost-estimate");
      if (!target || !costForm) return;
      const mpg = Number(costForm.elements.fuel_efficiency_mpg.value);
      const price = Number(costForm.elements.fuel_price_per_gallon.value);
      const tolls = Number(costForm.elements.toll_budget.value) || 0;
      if (!Number.isFinite(routeDistanceKm) || !mpg || !costForm.elements.fuel_price_per_gallon.value) {
        target.textContent = "Enter fuel economy and fuel price to estimate trip fuel cost.";
        return;
      }
      const miles = routeDistanceKm * 0.621371 * (costForm.elements.round_trip.checked ? 2 : 1);
      const fuel = (miles / mpg) * price;
      target.textContent = `Estimated fuel and tolls: ${money(fuel + tolls, "USD")} (${money(fuel, "USD")} fuel · ${money(tolls, "USD")} tolls). Based on the planned route distance; actual costs may differ.`;
    }
    async function loadCostPreferences() {
      if (!costForm) return;
      try {
        const preferences = await api(`/api/trips/${id}/costs`);
        for (const field of ["fuel_efficiency_mpg", "fuel_price_per_gallon", "toll_budget"]) {
          costForm.elements[field].value = preferences[field] ?? "";
        }
        costForm.elements.round_trip.checked = Boolean(preferences.round_trip);
        updateCostEstimate();
      } catch (error) {
        showMessage(byId("trip-cost-message"), error.message, "error");
      }
    }
    costForm?.addEventListener("input", updateCostEstimate);
    costForm?.addEventListener("change", updateCostEstimate);
    costForm?.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!costForm.reportValidity()) return;
      const submit = costForm.querySelector('button[type="submit"]');
      submit.disabled = true;
      const numberOrNull = (field) => field.value === "" ? null : Number(field.value);
      try {
        const preferences = await api(`/api/trips/${id}/costs`);
        await api(`/api/trips/${id}/costs`, {
          method: "PUT",
          body: JSON.stringify({
            ...preferences,
            fuel_efficiency_mpg: numberOrNull(costForm.elements.fuel_efficiency_mpg),
            fuel_price_per_gallon: numberOrNull(costForm.elements.fuel_price_per_gallon),
            toll_budget: numberOrNull(costForm.elements.toll_budget),
            round_trip: costForm.elements.round_trip.checked,
          }),
        });
        showMessage(byId("trip-cost-message"), "Cost assumptions saved.", "success");
      } catch (error) {
        showMessage(byId("trip-cost-message"), error.message, "error");
      } finally {
        submit.disabled = false;
      }
    });
    async function editExpense(expense) {
      const title = window.prompt("Expense description", expense.title); if (title === null) return;
      const amount = window.prompt(`Amount (${expense.currency})`, String(expense.amount)); if (amount === null) return;
      try {
        await api(`/api/trips/${id}/expenses/${expense.id}`, { method: "PUT", body: JSON.stringify({ ...expense, title, amount: Number(amount) }) }); await loadExpenses();
      } catch (error) { showToast(error.message, "error"); }
    }
    expenseForm?.addEventListener("submit", async (event) => {
      event.preventDefault(); if (!expenseForm.reportValidity()) return;
      const data = new FormData(expenseForm);
      try {
        await api(`/api/trips/${id}/expenses`, {
          method: "POST",
          body: JSON.stringify({
            title: data.get("title"),
            category: data.get("category"),
            amount: Number(data.get("amount")),
            currency: "USD",
            expense_date: data.get("expense_date"),
            split_count: 1,
            note: "",
          }),
        });
        expenseForm.reset();
        expenseForm.elements.expense_date.value = dayMin;
        await loadExpenses();
      } catch (error) {
        showToast(error.message, "error");
      }
    });
    async function refreshProgress() {
      const progress = await api(`/api/trips/${id}/progress`);
      byId("trip-progress-summary").textContent = progress.status === "completed" ? `Completed ${new Date(progress.completed_at).toLocaleString()}` : progress.status === "in_progress" ? `Started ${new Date(progress.started_at).toLocaleString()}` : "Trip has not started yet.";
      byId("trip-start-button").hidden = progress.status !== "planned";
      byId("trip-complete-button").hidden = progress.status === "completed";
      byId("trip-reopen-button").hidden = progress.status !== "completed";
      byId("trip-summary-panel").hidden = progress.status !== "completed";
    }
    for (const [buttonId, action] of [["trip-start-button", "start"], ["trip-complete-button", "complete"]]) {
      byId(buttonId)?.addEventListener("click", async () => {
        try { await api(`/api/trips/${id}/progress`, { method: "PUT", body: JSON.stringify({ action }) }); await refreshProgress(); await loadExpenses(); }
        catch (error) { showMessage(byId("trip-progress-message"), error.message, "error"); }
      });
    }
    byId("trip-reopen-button")?.addEventListener("click", async () => {
      try { await api(`/api/trips/${id}/progress`, { method: "PUT", body: JSON.stringify({ action: "reopen" }) }); await refreshProgress(); }
      catch (error) { showMessage(byId("trip-progress-message"), error.message, "error"); }
    });
    Promise.all([loadItinerary(), loadExpenses(), refreshProgress(), loadCostPreferences()])
      .catch((error) => showMessage(byId("trip-details-message"), error.message, "error"));
    return {
      setRouteDistance(distanceKm) {
        routeDistanceKm = distanceKm;
        updateCostEstimate();
      },
    };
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
        if (button.dataset.tab === "explore") {
          window.requestAnimationFrame(() => {
            const map = byId("route-map")?._kywMap;
            if (!map) return;
            map.invalidateSize();
            if (map._kywBounds?.length > 1) {
              map.fitBounds(map._kywBounds, { padding: [24, 24], maxZoom: 12 });
            }
          });
        }
      });
    }
  }

  function setupLunchStopFinder(trip) {
    const panel = byId("lunch-stop-panel");
    if (!panel || !trip.destination || trip.stops.length) return;
    const form = byId("lunch-stop-form");
    const submit = form.querySelector('button[type="submit"]');
    const status = byId("lunch-stop-status");
    const results = byId("lunch-stop-results");
    const endpoint = `/api/trips/${trip.id}`;
    const showClock = (clock) => {
      const [hour, minute] = clock.split(":").map(Number);
      return new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" })
        .format(new Date(2000, 0, 1, hour, minute));
    };
    let busy = false;
    const invalidate = () => {
      if (busy) return;
      results.replaceChildren();
      showMessage(status, "");
    };
    form.addEventListener("input", invalidate);
    panel.hidden = false;
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (busy) return;
      const data = new FormData(form);
      const leave = data.get("leave_at");
      const lunch = data.get("lunch_at");
      const arriveBy = data.get("arrive_by") || null;
      results.replaceChildren();
      if (lunch <= leave || (arriveBy && arriveBy <= leave)) {
        showMessage(status, "Set lunch and the arrival deadline after your departure time.", "error");
        return;
      }
      busy = true;
      for (const field of form.elements) field.disabled = true;
      panel.setAttribute("aria-busy", "true");
      showMessage(status, "Looking for restaurants and comparing driving times…");
      try {
        const response = await api(`${endpoint}/stop-suggestions`, {
          method: "POST",
          body: JSON.stringify({
            leave_at: leave,
            lunch_at: lunch,
            stop_minutes: Number(data.get("stop_minutes")),
            arrive_by: arriveBy,
          }),
        });
        const emptyStates = {
          no_route: "The routing service could not find a direct route for this trip.",
          no_match: "No checked stops fit your times. Try a different lunch time or a later arrival deadline.",
        };
        showMessage(status, response.partial
          ? "Some routes could not be checked. Results may be incomplete."
          : (emptyStates[response.reason] || `${response.suggestions.length} suggested lunch stop(s).`));
        for (const stop of response.suggestions) {
          const card = element("article", "trip-card");
          const extra = stop.extra_driving_minutes < 0
            ? `${Math.abs(stop.extra_driving_minutes)} min less driving`
            : `+${stop.extra_driving_minutes} min driving`;
          card.append(
            element("h4", "", stop.location.name),
            element("p", "muted", stop.address),
            element("p", "", `Lunch ETA: ${showClock(stop.stop_eta)} · Destination ETA: ${showClock(stop.destination_eta)}`),
            element("p", "muted", `${extra} + ${stop.stop_minutes} min lunch` +
              (stop.deadline_buffer_minutes === null ? "" : ` · ${stop.deadline_buffer_minutes} min before deadline`)),
            element("p", "muted", "Hours unverified. Only the location is saved when you add this stop."),
          );
          const add = makeButton("Add to trip", "button-primary button-small", async () => {
            if (panel.dataset.saving === "true") return;
            panel.dataset.saving = "true";
            const buttons = [...results.querySelectorAll("button"), submit];
            buttons.forEach((button) => { button.disabled = true; });
            try {
              await api(`${endpoint}/stops`, {
                method: "POST",
                body: JSON.stringify(stop.location),
              });
              window.location.reload();
            } catch (error) {
              showMessage(status, error.message, "error");
              buttons.forEach((button) => { button.disabled = false; });
              delete panel.dataset.saving;
            }
          });
          const actions = element("div", "button-row");
          actions.append(add);
          card.append(actions);
          results.append(card);
        }
      } catch (error) {
        showMessage(status, error.message, "error");
      } finally {
        busy = false;
        for (const field of form.elements) field.disabled = false;
        panel.removeAttribute("aria-busy");
      }
    });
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
    setupLunchStopFinder(trip);
    const costControls = setupItineraryAndExpenses(trip);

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

    setupTabs();

    let routeDataForMap = null;
    let alternativesForMap = [];
    let alertsForMap = [];
    let weatherForMap = null;
    const updateRouteMap = () => {
      const target = byId("route-map");
      if (!target) return;
      if (!window.L || !window.KYWMaps) {
        target.textContent = "The route map could not be loaded. Route details are still available below.";
        return;
      }
      if (!routeDataForMap?.points?.length) {
        target.textContent = "Route geometry is unavailable for this trip.";
        return;
      }
      window.KYWMaps.renderRouteMap(
        target,
        trip,
        routeDataForMap,
        alternativesForMap,
        alertsForMap,
        [],
        weatherForMap,
      );
    };
    api(`/api/trips/${tripId}/route`).then((routeData) => {
      routeDataForMap = routeData;
      costControls.setRouteDistance(routeData.distance_km);
      const routeMetrics = byId("trip-metrics");
      routeMetrics.replaceChildren();
      renderMetric(routeMetrics, "Road distance", `${routeData.distance_km.toFixed(1)} km`);
      renderMetric(
        routeMetrics,
        "Estimated duration",
        routeData.duration_minutes === null
          ? "Unavailable"
          : `${(routeData.duration_minutes / 60).toFixed(1)} hours`,
      );
      renderMetric(routeMetrics, "Intermediate stops", trip.stops.length);
      byId("trip-route-summary").textContent = `${routeData.method}. ${routeData.note}`;
      const directions = byId("route-directions");
      directions.replaceChildren();
      if (routeData.directions?.length) {
        for (const instruction of routeData.directions) {
          directions.append(element("li", "", instruction));
        }
      } else {
        directions.append(element("li", "muted", "Turn-by-turn directions are unavailable for this route."));
      }
      updateRouteMap();

      void window.KYWWeather.renderDepartureComparison(trip).catch((error) => {
        const comparison = byId("departure-comparison");
        if (comparison) comparison.textContent = `Hourly forecast unavailable: ${error.message}`;
      });
      api(`/api/trips/${tripId}/weather`).then((weather) => {
        weatherForMap = weather;
        updateRouteMap();
        renderOverviewWeather(weather);
        window.KYWWeather.renderRouteWeather(
          weather,
          "route-weather-table",
          "route-weather-summary",
        );
      }).catch((error) => {
        byId("overview-weather-summary").textContent =
          `Forecast information is unavailable: ${error.message}`;
        showMessage(byId("route-weather-summary"), error.message, "error");
      });
      api(`/api/trips/${tripId}/impact`).then((impact) => {
        alertsForMap = impact.alerts || [];
        updateRouteMap();
        renderImpact(impact);
      }).catch((error) => {
        byId("impact-summary").replaceChildren(
          element("p", "muted", `Travel impact is unavailable: ${error.message}`),
        );
      });

      const alternativesRequest = trip.stops.length
        ? Promise.resolve({ alternatives: [] })
        : api(`/api/trips/${tripId}/route/alternatives`);
      alternativesRequest.then((result) => {
        alternativesForMap = result.alternatives || [];
        renderRouteOptions(byId("route-alternatives"), alternativesForMap, trip);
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
              ? "No nearby services match these filters."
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
        list.append(card);
      }
    }
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      const button = form.querySelector('button[type="submit"]');
      button.disabled = true;
      button.textContent = "Searching nearby…";
      showMessage(status, "Looking up your location and nearby service listings.");
      list.replaceChildren();
      try {
        const result = await api("/api/locations/nearby", {
          method: "POST",
          body: JSON.stringify(
            inputNode._selectedLocation || { name: inputNode.value.trim() },
          ),
        });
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
