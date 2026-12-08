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
    const map = L.map(target, { scrollWheelZoom: true });
    target._kywMap = map;
    const baseLayer = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(map);
    map._kywBaseLayer = baseLayer;
    map._kywTileFallbackLoaded = false;
    map._kywOverlay = L.layerGroup().addTo(map);
    map._kywLocationLayer = L.layerGroup().addTo(map);
    map._kywFollowingLocation = false;
    map._kywCurrentLocation = null;
    addLocationControl(map);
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

  function addLocationControl(map) {
    const control = L.control({ position: "topright" });
    control.onAdd = () => {
      const container = L.DomUtil.create("div", "kyw-location-control");
      const button = L.DomUtil.create("button", "kyw-location-button", container);
      const status = L.DomUtil.create("span", "kyw-location-status", container);
      let watchId = null;
      let locationMarker = null;
      let accuracyCircle = null;
      let hasLocation = false;

      button.type = "button";
      button.textContent = "Use my location";
      button.setAttribute("aria-pressed", "false");
      status.setAttribute("role", "status");
      status.setAttribute("aria-live", "polite");
      status.textContent = "Your browser will ask permission. Location stays on this device.";

      const stopFollowing = (message) => {
        if (watchId !== null) {
          navigator.geolocation.clearWatch(watchId);
          watchId = null;
        }
        map._kywFollowingLocation = false;
        button.textContent = "Use my location";
        button.setAttribute("aria-pressed", "false");
        if (message) status.textContent = message;
      };

      const startFollowing = () => {
        if (!navigator.geolocation) {
          status.textContent = "Location services are not available in this browser.";
          return;
        }
        map._kywFollowingLocation = true;
        button.textContent = "Stop following";
        button.setAttribute("aria-pressed", "true");
        status.textContent = "Waiting for your location…";
        try {
          watchId = navigator.geolocation.watchPosition(
            (position) => {
              const { latitude, longitude, accuracy } = position.coords;
              const point = [latitude, longitude];
              if (!locationMarker) {
                locationMarker = L.circleMarker(point, {
                  radius: 8,
                  color: "#fff",
                  weight: 3,
                  fillColor: "#2675d8",
                  fillOpacity: 1,
                }).addTo(map._kywLocationLayer);
                accuracyCircle = L.circle(point, {
                  radius: Math.max(accuracy, 20),
                  color: "#2675d8",
                  weight: 1,
                  fillColor: "#2675d8",
                  fillOpacity: 0.12,
                }).addTo(map._kywLocationLayer);
              } else {
                locationMarker.setLatLng(point);
                accuracyCircle.setLatLng(point);
                accuracyCircle.setRadius(Math.max(accuracy, 20));
              }
              hasLocation = true;
              map._kywCurrentLocation = point;
              status.textContent = `Following your location · accuracy ±${Math.round(accuracy)} m.`;
              map.setView(point, Math.max(map.getZoom(), 15), { animate: true });
            },
            (error) => {
              if (error.code === error.PERMISSION_DENIED) {
                stopFollowing("Location permission was denied. Allow it in your browser settings to follow your position.");
              } else {
                status.textContent = hasLocation
                  ? "Unable to update your location. Checking again…"
                  : "Unable to get your location. Check your device settings and try again.";
              }
            },
            { enableHighAccuracy: true, maximumAge: 5000, timeout: 15000 },
          );
        } catch (error) {
          stopFollowing("Unable to start location tracking. Check your browser settings and try again.");
          throw error;
        }
      };

      L.DomEvent.disableClickPropagation(container);
      L.DomEvent.disableScrollPropagation(container);
      L.DomEvent.on(button, "click", () => {
        if (watchId !== null) {
          stopFollowing("Following stopped. Your last location remains on the map.");
        } else {
          startFollowing();
        }
      });

      return container;
    };
    control.addTo(map);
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
      if (map._kywFollowingLocation && map._kywCurrentLocation) {
        map.setView(map._kywCurrentLocation, Math.max(map.getZoom(), 15), { animate: true });
      } else if (bounds.length === 1) map.setView(bounds[0], 11);
      else map.fitBounds(bounds, { padding: [24, 24], maxZoom: 12 });
      window.requestAnimationFrame(() => map.invalidateSize());
    }
    return map;
  }

  window.KYWMaps = { renderRouteMap };
})();
