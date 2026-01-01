(function (window, document) {
  'use strict';

  const DEFAULT_CENTER = [-12.285, 33.178];
  const DEFAULT_ZOOM = 13;
  const REVERSE_GEOCODE_URL = 'https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=18&addressdetails=1';

  const toNumber = (value) => {
    const parsed = parseFloat(value);
    return Number.isFinite(parsed) ? parsed : null;
  };

  const debounce = (fn, delay = 300) => {
    let timerId;
    return (...args) => {
      window.clearTimeout(timerId);
      timerId = window.setTimeout(() => fn(...args), delay);
    };
  };

  const getInstance = (form) => (form ? form._wasteRequestMapInstance || null : null);

  const setStatusMessage = (element, message, tone) => {
    if (!element) {
      return;
    }
    const defaultText = element.dataset.defaultText || '';
    const finalMessage = message || defaultText;
    element.textContent = finalMessage;
    element.classList.remove('text-danger', 'text-success');
    if (tone === 'error') {
      element.classList.add('text-danger');
    } else if (tone === 'success') {
      element.classList.add('text-success');
    }
  };

  const init = (form, options = {}) => {
    if (!form || typeof window.L === 'undefined') {
      return null;
    }
    const existing = getInstance(form);
    if (existing) {
      return existing;
    }

    const settings = {
      defaultCenter: options.defaultCenter || DEFAULT_CENTER,
      defaultZoom: options.defaultZoom || DEFAULT_ZOOM,
    };

    const mapElement = form.querySelector('[data-map-element]');
    const latitudeInput = form.querySelector('input[name="latitude"]');
    const longitudeInput = form.querySelector('input[name="longitude"]');

    if (!mapElement || !latitudeInput || !longitudeInput) {
      return null;
    }

    const coordinatesLabel = form.querySelector('[data-map-coordinates]');
    const statusLabel = form.querySelector('[data-map-status]');
    const locateButton = form.querySelector('[data-map-action="locate"]');
    const clearButton = form.querySelector('[data-map-action="clear"]');
    const locationInput = form.querySelector('[name="location"]');

    if (locationInput && !locationInput.dataset.autofill) {
      locationInput.dataset.autofill = locationInput.value ? '0' : '1';
    }

    const updateCoordinateLabel = (lat, lng) => {
      if (!coordinatesLabel) {
        return;
      }
      if (lat == null || lng == null) {
        coordinatesLabel.textContent = 'Lat: ---, Lng: ---';
        return;
      }
      coordinatesLabel.textContent = `Lat: ${lat.toFixed(5)}, Lng: ${lng.toFixed(5)}`;
    };

    const setLatLngInputs = (lat, lng) => {
      latitudeInput.value = lat == null ? '' : lat.toFixed(6);
      longitudeInput.value = lng == null ? '' : lng.toFixed(6);
    };

    const updateLocationField = (text) => {
      if (!locationInput || !text) {
        return;
      }
      if (!locationInput.value || locationInput.dataset.autofill !== '0') {
        locationInput.value = text;
        locationInput.dataset.autofill = '1';
      }
    };

    const reverseGeocode = (latLng) => {
      if (!latLng) {
        return;
      }
      setStatusMessage(statusLabel, 'Looking up address...', 'info');
      const url = `${REVERSE_GEOCODE_URL}&lat=${encodeURIComponent(latLng.lat)}&lon=${encodeURIComponent(latLng.lng)}`;
      fetch(url, {
        headers: {
          'Accept': 'application/json',
        },
      })
        .then((response) => {
          if (!response.ok) {
            throw new Error('Reverse geocoding failed');
          }
          return response.json();
        })
        .then((data) => {
          const label = data && (data.display_name || data.name);
          if (label) {
            updateLocationField(label);
            setStatusMessage(statusLabel, 'Location updated from map pin.', 'success');
          } else {
            setStatusMessage(statusLabel, 'Pin placed. Provide additional address details if needed.', 'info');
          }
        })
        .catch(() => {
          setStatusMessage(statusLabel, 'Pin placed. Manual address entry may be required.', 'error');
        });
    };

    const debouncedReverseGeocode = debounce(reverseGeocode, 600);

    const map = window.L.map(mapElement).setView(settings.defaultCenter, settings.defaultZoom);
    window.L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);

    let marker = null;

    const setMarker = (latLng, options = {}) => {
      if (!latLng) {
        return;
      }
      const zoomLevel = options.zoom || map.getZoom();
      if (marker) {
        marker.setLatLng(latLng);
      } else {
        marker = window.L.marker(latLng, { draggable: true }).addTo(map);
        marker.on('dragend', () => {
          const current = marker.getLatLng();
          setLatLngInputs(current.lat, current.lng);
          updateCoordinateLabel(current.lat, current.lng);
          debouncedReverseGeocode(current);
        });
      }
      setLatLngInputs(latLng.lat, latLng.lng);
      updateCoordinateLabel(latLng.lat, latLng.lng);
      if (options.panTo !== false) {
        map.setView(latLng, zoomLevel);
      }
      if (options.label) {
        updateLocationField(options.label);
      } else if (!options.skipReverse) {
        debouncedReverseGeocode(latLng);
      }
      setStatusMessage(statusLabel, 'Pin ready. Drag to fine-tune the pickup point.', 'success');
    };

    const clearMarker = () => {
      if (marker) {
        map.removeLayer(marker);
        marker = null;
      }
      setLatLngInputs(null, null);
      updateCoordinateLabel();
      setStatusMessage(statusLabel, 'Map cleared. Click to drop a new pin.', 'info');
      if (locationInput && locationInput.dataset.autofill === '1') {
        locationInput.value = '';
      }
    };

    map.on('click', (event) => {
      setMarker(event.latlng);
    });

    if (window.L.Control && window.L.Control.Geocoder) {
      const collapsed = window.matchMedia('(max-width: 768px)').matches;
      window.L.Control.geocoder({
        collapsed,
        placeholder: 'Search pickup address',
        defaultMarkGeocode: false,
      })
        .on('markgeocode', (event) => {
          const center = event.geocode.center;
          const label = event.geocode && (event.geocode.name || event.geocode.html || '');
          setMarker(center, { zoom: 17, label: label ? label.replace(/<[^>]+>/g, '') : null, skipReverse: !label });
        })
        .addTo(map);
    } else {
      setStatusMessage(statusLabel, 'Map search unavailable. Enter the address manually.', 'error');
    }

    if (locateButton) {
      if (!('geolocation' in navigator)) {
        locateButton.disabled = true;
        locateButton.title = 'Geolocation not supported on this device';
      } else {
        locateButton.addEventListener('click', () => {
          setStatusMessage(statusLabel, 'Locating your current position...', 'info');
          navigator.geolocation.getCurrentPosition(
            (position) => {
              const latLng = window.L.latLng(position.coords.latitude, position.coords.longitude);
              setMarker(latLng, { zoom: 16 });
            },
            () => {
              setStatusMessage(statusLabel, 'Unable to determine your location. Check browser permissions.', 'error');
            },
            {
              enableHighAccuracy: true,
              timeout: 10000,
              maximumAge: 0,
            }
          );
        });
      }
    }

    if (clearButton) {
      clearButton.addEventListener('click', () => {
        clearMarker();
        map.setView(settings.defaultCenter, settings.defaultZoom);
      });
    }

    if (locationInput) {
      locationInput.addEventListener('input', () => {
        locationInput.dataset.autofill = locationInput.value ? '0' : '1';
      });
    }

    const syncFromInputs = () => {
      const lat = toNumber(latitudeInput.value);
      const lng = toNumber(longitudeInput.value);
      if (lat == null || lng == null) {
        return;
      }
      const latLng = window.L.latLng(lat, lng);
      setMarker(latLng, { panTo: false, skipReverse: true });
    };

    latitudeInput.addEventListener('change', syncFromInputs);
    longitudeInput.addEventListener('change', syncFromInputs);

    const initialLat = toNumber(latitudeInput.value);
    const initialLng = toNumber(longitudeInput.value);
    if (initialLat != null && initialLng != null) {
      setMarker(window.L.latLng(initialLat, initialLng), { panTo: true, skipReverse: false });
    } else {
      setStatusMessage(statusLabel, '', 'info');
    }

    setTimeout(() => {
      map.invalidateSize();
    }, 300);

    let resizeObserver = null;
    if (typeof window.ResizeObserver !== 'undefined') {
      resizeObserver = new window.ResizeObserver(() => {
        map.invalidateSize();
      });
      resizeObserver.observe(mapElement);
    }

    const instance = {
      form,
      map,
      get marker() {
        return marker;
      },
      setMarker,
      clearMarker,
      destroy() {
        if (resizeObserver) {
          resizeObserver.disconnect();
        }
        map.remove();
        form._wasteRequestMapInstance = null;
      },
    };

    form._wasteRequestMapInstance = instance;
    return instance;
  };

  const reset = (form) => {
    const instance = getInstance(form);
    if (!instance) {
      return;
    }
    instance.clearMarker();
  };

  const destroy = (form) => {
    const instance = getInstance(form);
    if (!instance) {
      return;
    }
    instance.destroy();
  };

  window.WasteRequestMap = {
    init,
    reset,
    destroy,
  };
})(window, document);
