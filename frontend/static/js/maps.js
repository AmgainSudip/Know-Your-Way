"use strict";

(() => {
  function popupContent(lines) {
    const wrapper = document.createElement("div");
    for (const [label, value] of lines) {
      const line = document.createElement("div");
      const strong = document.createElement("strong");
      strong.textContent = `${label}: `;
      line.append(strong, document.createTextNode(String(value ?? "")));
      wrapper.append(line);
    }
    return wrapper;
  }

  function getMap(target) {
    if (target._kywMap) return target._kywMap;
    const map = L.map(target, { scrollWheelZoom: false });
    target._kywMap = map;
    const baseLayer = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(map);
    map._kywBaseLayer = baseLayer;
    map._kywTileFallbackLoaded = false;
    map._kywOverlay = L.layerGroup().addTo(map);
    baseLayer.on("tileerror", () => {
      if (map._kywTileFallbackLoaded) return;
      map._kywTileFallbackLoaded = true;
      map.removeLayer(map._kywBaseLayer);
      map._kywBaseLayer = L.tileLayer(
        "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
        {
          maxZoom: 19,
          subdomains: "abcd",
          attribution: '&copy; OpenStreetMap contributors &copy; CARTO',
        },
      ).addTo(map);
    });
    return map;
  }

  function renderRouteMap(
    target,
    trip,
    route,
    alternatives = [],
    alerts = [],
    nearbyStops = [],
    routeWeather = null,
  ) {
    if (!target || !window.L || !route?.points?.length) return null;
    const map = getMap(target);
    const overlay = map._kywOverlay;
    overlay.clearLayers();

    const bounds = [];
    const origin = trip.origin;
    const destination = trip.destination;
    const startPoint = [origin.lat, origin.lon];
    const endPoint = destination ? [destination.lat, destination.lon] : null;
    bounds.push(startPoint);
    L.marker(startPoint).addTo(overlay).bindPopup(
      popupContent([["Start", origin.name]]),
    );
    if (endPoint) {
      bounds.push(endPoint);
      L.marker(endPoint).addTo(overlay).bindPopup(
        popupContent([["Destination", destination.name]]),
      );
    }
    for (const [index, stop] of (trip.stops || []).entries()) {
      const point = [stop.lat, stop.lon];
      bounds.push(point);
      L.circleMarker(point, {
        radius: 7,
        color: "#bd8950",
        fillColor: "#e4c28e",
        fillOpacity: 0.95,
      }).addTo(overlay).bindPopup(popupContent([[`Stop ${index + 1}`, stop.name]]));
    }

    for (const [index, alternative] of alternatives.entries()) {
      if (alternative.points?.length < 2) continue;
      const alternativePoints = alternative.points.map(([lat, lon]) => [lat, lon]);
      bounds.push(...alternativePoints);
      L.polyline(alternativePoints, {
        color: index % 2 ? "#8796a7" : "#b2a078",
        weight: 4,
        opacity: 0.55,
        dashArray: "7 8",
      }).addTo(overlay).bindPopup(`Alternative route ${index + 1}`);
    }
    const mainPoints = route.points.map(([lat, lon]) => [lat, lon]);
    bounds.push(...mainPoints);
    L.polyline(mainPoints, {
      color: "#315f82",
      weight: 5,
      opacity: 0.92,
    }).addTo(overlay).bindPopup("Planned route");

    for (const point of routeWeather?.points || []) {
      if (!point.forecast?.available) continue;
      const location = [point.lat, point.lon];
      bounds.push(location);
      L.circleMarker(location, {
        radius: 6,
        color: point.concerns?.length ? "#bd8950" : "#43839a",
        fillOpacity: 0.88,
        fillColor: point.concerns?.length ? "#e5b36c" : "#82b6c8",
      }).addTo(overlay).bindPopup(
        popupContent([
          ["Weather", point.forecast.condition],
          ["Route point", point.label],
          ["Attention flags", point.concerns?.join("; ") || "None"],
        ]),
      );
    }

    for (const alert of alerts) {
      if (!alert.polygon) continue;
      L.geoJSON(alert.polygon, {
        style: { color: "#a7473d", weight: 2, fillOpacity: 0.12 },
      }).addTo(overlay);
    }
    for (const stop of nearbyStops) {
      const point = [stop.lat, stop.lon];
      bounds.push(point);
      L.circleMarker(point, {
        radius: 5,
        color: "#437f98",
        fillColor: "#82b6c8",
        fillOpacity: 0.9,
      }).addTo(overlay).bindPopup(
        popupContent([[stop.category, stop.name], ["Distance", `${stop.distance_km.toFixed(1)} km`]]),
      );
    }
    map._kywBounds = bounds;
    if (target.clientWidth && target.clientHeight) {
      if (bounds.length === 1) map.setView(bounds[0], 11);
      else map.fitBounds(bounds, { padding: [24, 24], maxZoom: 12 });
      window.requestAnimationFrame(() => map.invalidateSize());
    }
    return map;
  }

  window.KYWMaps = { renderRouteMap };
})();
