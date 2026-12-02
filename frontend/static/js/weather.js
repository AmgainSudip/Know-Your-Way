"use strict";

(() => {
  const byId = (id) => document.getElementById(id);

  function formatValue(value, suffix = "") {
    return value === null || value === undefined ? "Unavailable" : `${value}${suffix}`;
  }

  function renderTable(target, points) {
    target.replaceChildren();
    const available = points.filter((point) => point.forecast?.available);
    if (!available.length) return;
    const table = document.createElement("table");
    const head = document.createElement("thead");
    const headingRow = document.createElement("tr");
    for (const label of [
      "Route location", "Distance", "Conditions", "High / low",
      "Rain chance", "Rainfall", "Wind", "Attention flags",
    ]) {
      const th = document.createElement("th");
      th.scope = "col";
      th.textContent = label;
      headingRow.append(th);
    }
    head.append(headingRow);
    const body = document.createElement("tbody");
    for (const point of available) {
      const forecast = point.forecast;
      const values = [
        point.label,
        `${Math.round(point.distance_km)} km`,
        forecast.condition,
        `${forecast.temperature_max}° / ${forecast.temperature_min}°F`,
        formatValue(forecast.precipitation_probability, "%"),
        formatValue(forecast.rain, " in"),
        `${forecast.wind} mph`,
        point.concerns?.join("; ") || "None",
      ];
      const row = document.createElement("tr");
      for (const value of values) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
      }
      body.append(row);
    }
    table.append(head, body);
    target.append(table);
  }

  function renderRouteWeather(data, tableId, messageId) {
    const message = byId(messageId);
    const table = byId(tableId);
    if (!data.available) {
      window.KYW.showMessage(message, data.reason || "Forecast data is not available.");
      table?.replaceChildren();
      return;
    }
    window.KYW.showMessage(
      message,
      data.partial
        ? "Forecasts are incomplete at some route locations; missing readings are not estimated."
        : "Daily forecast data is available at the sampled route locations.",
    );
    renderTable(table, data.points);
  }

  async function loadTripWeather(tripId, travelDate, targets = {}) {
    const query = travelDate ? `?travel_date=${encodeURIComponent(travelDate)}` : "";
    const data = await window.KYW.api(`/api/trips/${tripId}/weather${query}`);
    renderRouteWeather(
      data,
      targets.tableId || "route-weather-table",
      targets.messageId || "route-weather-summary",
    );
    return data;
  }

  function renderCurrentWeather(container, trip, data) {
    if (!container) return;
    container.replaceChildren();
    const locations = [
      ["Starting location", trip.origin, data.origin],
      ["Destination", trip.destination, data.destination],
    ];
    for (const [label, location, weather] of locations) {
      const card = window.KYW.element("article", "overview-card");
      card.append(
        window.KYW.element("p", "muted", `${label} · ${location.name}`),
        window.KYW.element(
          "strong",
          "",
          weather
            ? `${weather.condition} · ${weather.temperature.toFixed(0)}°F`
            : "Current conditions unavailable",
        ),
      );
      if (weather) {
        card.append(
          window.KYW.element(
            "span",
            "muted",
            `${weather.precipitation.toFixed(2)} in precipitation · ${weather.wind.toFixed(0)} mph wind`,
          ),
        );
      }
      container.append(card);
    }
  }

  async function renderDepartureComparison(trip) {
    const target = byId("departure-comparison");
    if (!target) return;
    const query = new URLSearchParams({
      lat: trip.origin.lat,
      lon: trip.origin.lon,
      travel_date: trip.departure_date,
    });
    const data = await window.KYW.api(`/api/weather?${query}`);
    const hourly = data.hourly;
    if (!hourly?.available) {
      target.textContent = hourly?.reason || "Hourly forecasts are unavailable.";
      return;
    }
    const requestedHours = [8, 12, 16];
    target.replaceChildren();
    const cards = document.createElement("div");
    cards.className = "metric-grid";
    for (const hour of requestedHours) {
      const forecast = hourly.hours.find((item) => Number(item.time.slice(11, 13)) === hour);
      if (!forecast) continue;
      const card = window.KYW.element("article", "metric-card");
      card.append(
        window.KYW.element("span", "", `${hour.toString().padStart(2, "0")}:00 · ${forecast.condition || "Condition unavailable"}`),
        window.KYW.element("strong", "", formatValue(forecast.temperature, "°F")),
        window.KYW.element(
          "span",
          "",
          `Rain chance: ${formatValue(forecast.precipitation_probability, "%")} · Wind: ${formatValue(forecast.wind, " mph")}`,
        ),
      );
      cards.append(card);
    }
    target.append(cards);
  }

  async function initWeatherPage() {
    const select = byId("weather-trip-select");
    if (!select) return;
    try {
      const trips = await window.KYW.api("/api/trips");
      const upcoming = trips.filter((trip) => trip.status === "upcoming" && trip.destination);
      select.replaceChildren();
      if (!upcoming.length) {
        select.append(new Option("No upcoming saved trips", ""));
        window.KYW.showMessage(byId("weather-summary"), "Save a trip to explore route weather.");
        return;
      }
      for (const trip of upcoming) select.append(new Option(trip.name, trip.id));
      const dateInput = byId("weather-date");
      dateInput.value = upcoming[0].departure_date;
      const load = async () => {
        const trip = upcoming.find((item) => String(item.id) === select.value);
        if (!trip) return;
        if (dateInput.value) {
          try {
            const weather = await loadTripWeather(
              trip.id,
              dateInput.value,
              { tableId: "weather-table", messageId: "weather-summary" },
            );
            const [origin, destination] = await Promise.all([
              window.KYW.api(`/api/weather?lat=${trip.origin.lat}&lon=${trip.origin.lon}`),
              window.KYW.api(`/api/weather?lat=${trip.destination.lat}&lon=${trip.destination.lon}`),
            ]);
            renderCurrentWeather(byId("weather-current"), trip, {
              origin: origin.current,
              destination: destination.current,
            });
            if (window.KYWMaps && weather.route) {
              window.KYWMaps.renderRouteMap(
                byId("weather-map"),
                trip,
                weather.route,
                [],
                [],
                [],
                weather,
              );
            }
          } catch (error) {
            window.KYW.showMessage(byId("weather-summary"), error.message, "error");
          }
        }
      };
      select.addEventListener("change", load);
      dateInput.addEventListener("change", load);
      await load();
    } catch (error) {
      window.KYW.showMessage(byId("weather-summary"), error.message, "error");
    }
  }

  window.KYWWeather = {
    loadTripWeather,
    renderDepartureComparison,
    renderRouteWeather,
    initWeatherPage,
  };
  document.addEventListener("DOMContentLoaded", () => {
    if (document.body.dataset.page === "weather") initWeatherPage();
  });
})();
