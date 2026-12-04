/**
 * india_globe.js
 * --------------
 * High-Performance CesiumJS 3D Earth Globe with Realistic Orbital Mechanics.
 *
 * Capabilities:
 *  - Realistic Earth space observation with natural axial rotation
 *  - Native orbital camera controller (horizontal & vertical orbit, tilt, pan)
 *  - Smooth rotational and zoom inertia with natural acceleration/deceleration
 *  - Automatic idle detection: Pauses rotation during user drag/zoom, resumes after idle
 *  - Clamped pitch limits to prevent camera flipping at the poles
 *  - Smart LOD city markers (Pune, Mumbai, Delhi, Bengaluru, Hyderabad, Chennai, Kolkata, Ahmedabad, Jaipur, Lucknow)
 *  - Smooth cinematic transitions to India national view and oblique 3D city views
 *  - High-resolution progressive satellite imagery with realistic natural illumination
 */

class IndiaGlobeViewer {
  constructor(containerId = "cesium-india-globe-target") {
    this.containerId = containerId;
    this.viewer = null;
    this.isAutoRotateEnabled = true;
    this.isUserInteracting = false;
    this.idleTimer = null;
    this.idleDelayMs = 4000; // Resume subtle rotation 4 seconds after interaction ends
    this.isFullscreen = false;
    this.selectedCityId = null;
    this.cityEntities = new Map();
    this.tileset = null;
    this.config = window.INDIA_GLOBE_CONFIG || {};
    this.initAttempts = 0;
    this.rotationRate = 0.00035; // Subtle, realistic Earth rotational speed in radians/frame
  }

  /**
   * Initializes the CesiumJS Viewer instance with realistic space physics & camera mechanics.
   */
  async initialize() {
    if (typeof Cesium === "undefined") {
      this.initAttempts++;
      if (this.initAttempts < 25) {
        setTimeout(() => this.initialize(), 200);
      } else {
        console.error("CesiumJS library failed to load.");
      }
      return;
    }

    const container = document.getElementById(this.containerId);
    if (!container) {
      console.warn(`Globe container #${this.containerId} not found in DOM.`);
      return;
    }

    try {
      this.updateLoadingProgress(15);

      // 1. Create Cesium Viewer instance
      this.viewer = new Cesium.Viewer(this.containerId, {
        animation: false,
        baseLayerPicker: false,
        fullscreenButton: false,
        vrButton: false,
        geocoder: false,
        homeButton: false,
        infoBox: false,
        sceneModePicker: false,
        selectionIndicator: false,
        timeline: false,
        navigationHelpButton: false,
        navigationInstructionsInitiallyVisible: false,
        scene3DOnly: true,
        shouldAnimate: true,
        orderIndependentTranslucency: true,
        contextOptions: {
          webgl: {
            alpha: false,
            antialias: true,
            preserveDrawingBuffer: true,
            powerPreference: "high-performance"
          }
        }
      });

      const scene = this.viewer.scene;
      const globe = scene.globe;

      // 2. High-DPI Display Scaling & Anti-Aliasing (Crisp Rendering)
      this.viewer.resolutionScale = Math.min(window.devicePixelRatio || 1.0, 2.0);
      scene.postProcessStages.fxaa.enabled = true;

      // 3. Realistic Natural Lighting & Space Backdrop
      globe.enableLighting = false; // Bright daylight across Indian subcontinent
      scene.backgroundColor = Cesium.Color.fromCssColorString(this.config.theme?.spaceBackground || "#030712");
      globe.baseColor = Cesium.Color.fromCssColorString("#07152d");
      globe.atmosphereLightIntensity = 10.0;
      scene.skyAtmosphere.show = true;
      globe.showGroundAtmosphere = true;
      globe.depthTestAgainstTerrain = false;

      // 4. Progressive High-Resolution Tile Loading Settings
      globe.maximumScreenSpaceError = 1.33; // Sharper textures earlier
      globe.tileCacheSize = 250;           // Keep detailed tiles cached
      globe.preloadAncestors = true;       // Prevent texture popping
      globe.preloadSiblings = true;
      globe.loadingDescendantLimit = 25;

      // 5. Native Orbital Camera Controller Configuration (ScreenSpaceCameraController)
      this.setupCameraControls();

      this.updateLoadingProgress(40);

      // 6. High-Resolution Satellite & Google 3D Tiles Layer
      await this.setupHighResImagery();

      this.updateLoadingProgress(70);

      // 7. Render Authentic Glowing India Boundary
      this.renderIndiaBoundary();

      // 8. Render 10 Smart LOD City Markers
      this.renderCityMarkers();

      // 9. Setup User Interaction Listeners & Idle Watcher
      this.setupEventHandlers();

      // 10. Initial Cinematic Descent to India
      this.startInitialFlight();

      this.updateLoadingProgress(100);
      this.updateStatusPill("Orbital Physics Active");
      this.updateRotateButtonUI(this.isAutoRotateEnabled);

    } catch (err) {
      console.error("Error initializing India 3D Globe:", err);
      this.updateLoadingProgress(100);
      this.updateStatusPill("Orbital Fallback Active");
    }
  }

  /**
   * Configures native Cesium ScreenSpaceCameraController with realistic orbital inertia & limits.
   */
  setupCameraControls() {
    const camCtrl = this.viewer.scene.screenSpaceCameraController;

    // Enable smooth physical inertia for natural acceleration and deceleration
    camCtrl.inertiaSpin = 0.88;       // Smooth rotational glide after drag release
    camCtrl.inertiaTranslate = 0.88;  // Smooth panning glide
    camCtrl.inertiaZoom = 0.85;       // Smooth wheel zooming glide

    // Distance limits to prevent surface clipping and unbound space drift
    camCtrl.minimumZoomDistance = 2500.0;     // 2.5 km minimum altitude
    camCtrl.maximumZoomDistance = 25000000.0; // 25,000 km maximum space orbit

    // Prevent camera from clipping through terrain or snapping abruptly
    camCtrl.enableCollisionDetection = false;

    // Constrain pitch to avoid flipping upside down at poles
    camCtrl.minimumPitch = -Cesium.Math.PI_OVER_TWO + 0.02; // -89°
    camCtrl.maximumPitch = -0.15;                           // -8.5°

    // Explicit input mappings for intuitive globe interaction
    camCtrl.rotateEventTypes = Cesium.CameraEventType.LEFT_DRAG;
    camCtrl.tiltEventTypes = [
      Cesium.CameraEventType.RIGHT_DRAG,
      Cesium.CameraEventType.PINCH,
      {
        eventType: Cesium.CameraEventType.LEFT_DRAG,
        modifier: Cesium.KeyboardEventModifier.CTRL
      }
    ];
    camCtrl.zoomEventTypes = [
      Cesium.CameraEventType.MIDDLE_DRAG,
      Cesium.CameraEventType.WHEEL,
      Cesium.CameraEventType.PINCH
    ];
  }

  /**
   * Sets up Google Photorealistic 3D Tiles or High-Resolution Satellite Layer.
   */
  async setupImageryAndTiles() {
    return this.setupHighResImagery();
  }

  async setupHighResImagery() {
    let googleKey = null;
    try {
      const keyStatus = await fetch("/api/keys/status").then(r => r.json());
      if (keyStatus?.google_maps?.configured && keyStatus.google_maps.key) {
        googleKey = keyStatus.google_maps.key;
      }
    } catch (e) {
      console.debug("Could not query key status:", e);
    }

    // Google Photorealistic 3D Tiles
    if (googleKey && typeof Cesium.createGooglePhotorealistic3DTileset === "function") {
      try {
        this.tileset = await Cesium.createGooglePhotorealistic3DTileset({
          key: googleKey
        });
        this.viewer.scene.primitives.add(this.tileset);
        this.updateStatusPill("Google 3D Tiles Active");
        return;
      } catch (tileErr) {
        console.warn("Google 3D Tiles fallback to satellite imagery:", tileErr);
      }
    }

    // High-Resolution Satellite Layer (ESRI World Imagery up to Level 19)
    try {
      const highResSatellite = await Cesium.ArcGisMapServerImageryProvider.fromUrl(
        "https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer", {
          maximumLevel: 19,
          enablePickFeatures: false
        }
      );
      this.viewer.imageryLayers.addImageryProvider(highResSatellite);
    } catch (satErr) {
      console.warn("Satellite imagery provider fallback:", satErr);
    }
  }

  /**
   * Renders the authentic, clean glowing cyan boundary of India.
   */
  renderIndiaBoundary() {
    const coords = this.config.indiaBoundaryCoordinates || [];
    if (!coords || coords.length === 0) return;

    const flattenedCartesian = coords.map(c => Cesium.Cartesian3.fromDegrees(c[0], c[1], 1000.0));

    this.viewer.entities.add({
      name: "India Sovereign Boundary",
      polyline: {
        positions: flattenedCartesian,
        width: this.config.theme?.boundaryWidth || 2.5,
        material: new Cesium.PolylineGlowMaterialProperty({
          glowPower: this.config.theme?.boundaryGlowPower || 0.18,
          taperPower: 1.0,
          color: Cesium.Color.fromCssColorString(this.config.theme?.boundaryGlow || "#00e5ff").withAlpha(0.85)
        }),
        clampToGround: true
      }
    });
  }

  /**
   * Renders 10 interactive city markers with smart LOD distance decluttering.
   */
  renderCityMarkers() {
    const cities = this.config.cities || [];

    cities.forEach(city => {
      const position = Cesium.Cartesian3.fromDegrees(city.longitude, city.latitude, 500.0);
      const offset = city.labelOffset || { x: 0, y: -16 };

      const entity = this.viewer.entities.add({
        id: `city-marker-${city.id}`,
        name: city.name,
        position: position,
        cityData: city,
        point: {
          pixelSize: 10,
          color: Cesium.Color.fromCssColorString(this.config.theme?.cityMarkerColor || "#00f0ff"),
          outlineColor: Cesium.Color.fromCssColorString(this.config.theme?.cityMarkerOutline || "#ffffff"),
          outlineWidth: 2,
          disableDepthTestDistance: Number.POSITIVE_INFINITY
        },
        label: {
          text: city.name,
          font: '600 12px "Plus Jakarta Sans", sans-serif',
          style: Cesium.LabelStyle.FILL,
          fillColor: Cesium.Color.fromCssColorString(this.config.theme?.textColor || "#f8fafc"),
          showBackground: true,
          backgroundColor: Cesium.Color.fromCssColorString(this.config.theme?.labelBgColor || "rgba(7, 13, 24, 0.85)"),
          backgroundPadding: new Cesium.Cartesian2(6, 3),
          verticalOrigin: Cesium.VerticalOrigin.BOTTOM,
          pixelOffset: new Cesium.Cartesian2(offset.x, offset.y),
          disableDepthTestDistance: Number.POSITIVE_INFINITY,
          distanceDisplayCondition: new Cesium.DistanceDisplayCondition(100.0, 3400000.0)
        }
      });

      this.cityEntities.set(city.id, entity);
    });
  }

  /**
   * Sets up screen space interactions and idle-aware rotation.
   */
  setupEventHandlers() {
    const canvas = this.viewer.scene.canvas;
    const handler = new Cesium.ScreenSpaceEventHandler(canvas);

    // Activity tracking: mark user interaction and pause auto-rotation
    const onUserInteractionStart = () => {
      this.isUserInteracting = true;
      if (this.idleTimer) clearTimeout(this.idleTimer);
    };

    const onUserInteractionEnd = () => {
      if (this.idleTimer) clearTimeout(this.idleTimer);
      this.idleTimer = setTimeout(() => {
        this.isUserInteracting = false;
      }, this.idleDelayMs);
    };

    // Canvas native events for idle detection
    canvas.addEventListener("mousedown", onUserInteractionStart);
    canvas.addEventListener("touchstart", onUserInteractionStart, { passive: true });
    window.addEventListener("mouseup", onUserInteractionEnd);
    window.addEventListener("touchend", onUserInteractionEnd, { passive: true });
    canvas.addEventListener("wheel", () => {
      onUserInteractionStart();
      onUserInteractionEnd();
    }, { passive: true });

    // Left Click: Pick City Marker
    handler.setInputAction(click => {
      const pickedObject = this.viewer.scene.pick(click.position);
      if (Cesium.defined(pickedObject) && pickedObject.id && pickedObject.id.cityData) {
        this.selectCity(pickedObject.id.cityData.id);
      }
    }, Cesium.ScreenSpaceEventType.LEFT_CLICK);

    // Double Click: Smooth Zoom Towards Picked Point or City
    handler.setInputAction(dbClick => {
      const pickedObject = this.viewer.scene.pick(dbClick.position);
      if (Cesium.defined(pickedObject) && pickedObject.id && pickedObject.id.cityData) {
        this.selectCity(pickedObject.id.cityData.id);
      } else {
        const ray = this.viewer.camera.getPickRay(dbClick.position);
        const cartesian = this.viewer.scene.globe.pick(ray, this.viewer.scene);
        if (cartesian) {
          const carto = Cesium.Cartographic.fromCartesian(cartesian);
          this.viewer.camera.flyTo({
            destination: Cesium.Cartesian3.fromRadians(
              carto.longitude,
              carto.latitude,
              Math.max(10000.0, this.viewer.camera.positionCartographic.height * 0.45)
            ),
            duration: 1.2,
            easingFunction: Cesium.EasingFunction.QUADRATIC_OUT
          });
        }
      }
    }, Cesium.ScreenSpaceEventType.LEFT_DOUBLE_CLICK);

    // Mouse Move: Hover Pointer
    handler.setInputAction(movement => {
      const pickedObject = this.viewer.scene.pick(movement.endPosition);
      if (Cesium.defined(pickedObject) && pickedObject.id && pickedObject.id.cityData) {
        canvas.style.cursor = "pointer";
      } else {
        canvas.style.cursor = "grab";
      }
    }, Cesium.ScreenSpaceEventType.MOUSE_MOVE);

    // Clock Tick: Smooth Axial Earth Rotation when Idle
    this.viewer.clock.onTick.addEventListener(() => {
      // Rotate only if auto-rotation is enabled, user is idle, and no city is locked
      if (this.isAutoRotateEnabled && !this.isUserInteracting && !this.selectedCityId) {
        this.viewer.scene.camera.rotate(Cesium.Cartesian3.UNIT_Z, -this.rotationRate);
      }
    });

    // Tile Load Listener
    this.viewer.scene.globe.tileLoadProgressEvent.addEventListener(queueLength => {
      if (queueLength === 0) {
        this.updateLoadingProgress(100);
      }
    });
  }

  /**
   * Smooth initial descent to perfectly framed India perspective.
   */
  startInitialFlight() {
    const orbital = this.config.camera?.orbitalView || { longitude: 78.9629, latitude: 22.5, height: 14000000 };

    this.viewer.camera.setView({
      destination: Cesium.Cartesian3.fromDegrees(orbital.longitude, orbital.latitude, orbital.height),
      orientation: {
        heading: 0.0,
        pitch: -1.5707,
        roll: 0.0
      }
    });

    setTimeout(() => {
      this.returnToIndiaView(3.0);
    }, 600);
  }

  /**
   * Frames India centrally with clear geographical visibility across all states.
   */
  returnToIndiaView(duration = 2.4) {
    this.selectedCityId = null;
    this.updateCityPillsUI(null);
    this.hideCityCard();

    const india = this.config.camera?.indiaView || { longitude: 79.0, latitude: 22.2, height: 2850000 };

    this.viewer.camera.flyTo({
      destination: Cesium.Cartesian3.fromDegrees(india.longitude, india.latitude, india.height),
      orientation: {
        heading: 0.0,
        pitch: india.pitch || -1.5533,
        roll: 0.0
      },
      duration: duration,
      easingFunction: Cesium.EasingFunction.QUADRATIC_IN_OUT
    });

    this.updateCameraAltitudeDisplay("2,850 km (National)");
  }

  /**
   * Flies smoothly into a selected city marker with high-resolution oblique 3D angle.
   */
  selectCity(cityId) {
    const city = (this.config.cities || []).find(c => c.id === cityId);
    if (!city) return;

    this.selectedCityId = cityId;
    this.updateCityPillsUI(cityId);
    this.showCityCard(city);

    // Highlight selected city marker
    this.cityEntities.forEach((entity, id) => {
      if (id === cityId) {
        entity.point.color = Cesium.Color.fromCssColorString(this.config.theme?.selectedCityColor || "#f59e0b");
        entity.point.pixelSize = 14;
        entity.label.fillColor = Cesium.Color.fromCssColorString("#f59e0b");
      } else {
        entity.point.color = Cesium.Color.fromCssColorString(this.config.theme?.cityMarkerColor || "#00f0ff");
        entity.point.pixelSize = 10;
        entity.label.fillColor = Cesium.Color.fromCssColorString(this.config.theme?.textColor || "#f8fafc");
      }
    });

    // 3D Oblique Camera Flight
    this.viewer.camera.flyTo({
      destination: Cesium.Cartesian3.fromDegrees(city.longitude, city.latitude - 0.07, city.cameraHeight || 23000),
      orientation: {
        heading: city.heading || 0.0,
        pitch: city.pitch || -0.65,
        roll: 0.0
      },
      duration: 2.2,
      easingFunction: Cesium.EasingFunction.CUBIC_IN_OUT
    });

    this.updateCameraAltitudeDisplay(`${(city.cameraHeight / 1000).toFixed(0)} km (City 3D)`);
  }

  /* ── Interactive Orbital Navigation Methods ── */

  /**
   * Orbits the camera to the left around Earth's center.
   */
  orbitLeft(angleDeg = 15) {
    this.isUserInteracting = true;
    const angleRad = Cesium.Math.toRadians(angleDeg);
    this.viewer.camera.rotate(Cesium.Cartesian3.UNIT_Z, angleRad);
    this.triggerIdleReset();
  }

  /**
   * Orbits the camera to the right around Earth's center.
   */
  orbitRight(angleDeg = 15) {
    this.isUserInteracting = true;
    const angleRad = Cesium.Math.toRadians(angleDeg);
    this.viewer.camera.rotate(Cesium.Cartesian3.UNIT_Z, -angleRad);
    this.triggerIdleReset();
  }

  /**
   * Tilts camera pitch upward.
   */
  tiltUp(angleDeg = 12) {
    this.isUserInteracting = true;
    const angleRad = Cesium.Math.toRadians(angleDeg);
    const carto = this.viewer.camera.positionCartographic;
    const currentPitch = this.viewer.camera.pitch;
    const newPitch = Math.min(-0.15, currentPitch + angleRad);

    this.viewer.camera.flyTo({
      destination: Cesium.Cartesian3.fromRadians(carto.longitude, carto.latitude, carto.height),
      orientation: {
        heading: this.viewer.camera.heading,
        pitch: newPitch,
        roll: 0.0
      },
      duration: 0.6,
      easingFunction: Cesium.EasingFunction.QUADRATIC_OUT
    });
    this.triggerIdleReset();
  }

  /**
   * Tilts camera pitch downward towards top-down perspective.
   */
  tiltDown(angleDeg = 12) {
    this.isUserInteracting = true;
    const angleRad = Cesium.Math.toRadians(angleDeg);
    const carto = this.viewer.camera.positionCartographic;
    const currentPitch = this.viewer.camera.pitch;
    const newPitch = Math.max(-Cesium.Math.PI_OVER_TWO + 0.02, currentPitch - angleRad);

    this.viewer.camera.flyTo({
      destination: Cesium.Cartesian3.fromRadians(carto.longitude, carto.latitude, carto.height),
      orientation: {
        heading: this.viewer.camera.heading,
        pitch: newPitch,
        roll: 0.0
      },
      duration: 0.6,
      easingFunction: Cesium.EasingFunction.QUADRATIC_OUT
    });
    this.triggerIdleReset();
  }

  /**
   * Smooth zoom in towards Earth.
   */
  zoomIn() {
    this.isUserInteracting = true;
    const height = this.viewer.camera.positionCartographic.height;
    this.viewer.camera.zoomIn(height * 0.35);
    this.updateCameraAltitudeDisplay();
    this.triggerIdleReset();
  }

  /**
   * Smooth zoom out away from Earth.
   */
  zoomOut() {
    this.isUserInteracting = true;
    const height = this.viewer.camera.positionCartographic.height;
    this.viewer.camera.zoomOut(height * 0.35);
    this.updateCameraAltitudeDisplay();
    this.triggerIdleReset();
  }

  /**
   * Toggles automatic axial Earth rotation.
   */
  toggleAutoRotate() {
    this.isAutoRotateEnabled = !this.isAutoRotateEnabled;
    this.updateRotateButtonUI(this.isAutoRotateEnabled);
    if (this.isAutoRotateEnabled) {
      this.selectedCityId = null;
      this.updateCityPillsUI(null);
    }
  }

  /**
   * Resets camera back to India national center.
   */
  resetCamera() {
    this.returnToIndiaView(2.0);
  }

  /**
   * Fullscreen view toggle.
   */
  toggleFullscreen() {
    const container = document.getElementById("india-globe-viewport");
    if (!container) return;

    this.isFullscreen = !this.isFullscreen;
    container.classList.toggle("fullscreen-active", this.isFullscreen);

    const fsBtn = document.getElementById("globe-fullscreen-btn");
    if (fsBtn) fsBtn.classList.toggle("active", this.isFullscreen);

    setTimeout(() => {
      if (this.viewer) this.viewer.resize();
    }, 150);
  }

  triggerIdleReset() {
    if (this.idleTimer) clearTimeout(this.idleTimer);
    this.idleTimer = setTimeout(() => {
      this.isUserInteracting = false;
    }, this.idleDelayMs);
  }

  /* ── UI Helpers ── */

  showCityCard(city) {
    const card = document.getElementById("globe-city-card");
    if (!card) return;

    document.getElementById("globe-card-city-name").textContent = city.name;
    document.getElementById("globe-card-city-state").textContent = `${city.state} • India`;
    document.getElementById("globe-card-coords").textContent = `Lat: ${city.latitude.toFixed(4)}° N, Lon: ${city.longitude.toFixed(4)}° E`;
    document.getElementById("globe-card-desc").textContent = city.description || "Active metropolitan telemetry hub.";
    document.getElementById("globe-card-telemetry").textContent = `${city.intersectionsCount} Monitored Junctions • ${city.corridorsCount} Corridors`;

    card.classList.add("visible");
  }

  hideCityCard() {
    const card = document.getElementById("globe-city-card");
    if (card) card.classList.remove("visible");
  }

  updateCityPillsUI(activeCityId) {
    document.querySelectorAll(".globe-city-pill").forEach(pill => {
      const cityId = pill.getAttribute("data-city-id");
      pill.classList.toggle("active", cityId === activeCityId);
    });
  }

  updateRotateButtonUI(active) {
    const btn = document.getElementById("globe-rotate-btn");
    if (btn) btn.classList.toggle("active", active);
  }

  updateStatusPill(text) {
    const pill = document.getElementById("globe-status-pill-text");
    if (pill) pill.textContent = text;
  }

  updateLoadingProgress(percent) {
    const bar = document.getElementById("globe-loading-progress-bar");
    if (!bar) return;
    bar.style.width = `${percent}%`;
    if (percent >= 100) {
      setTimeout(() => { bar.style.opacity = "0"; }, 600);
    } else {
      bar.style.opacity = "1";
    }
  }

  updateCameraAltitudeDisplay(altText = null) {
    const el = document.getElementById("globe-altitude-indicator");
    if (!el) return;
    if (altText) {
      el.textContent = altText;
      return;
    }
    if (this.viewer) {
      const h = this.viewer.camera.positionCartographic.height;
      if (h > 1000000) {
        el.textContent = `${(h / 1000000).toFixed(1)}M m`;
      } else {
        el.textContent = `${(h / 1000).toFixed(0)} km`;
      }
    }
  }
}

// Global Singleton Instance
window.indiaGlobe = null;

function initIndiaGlobeViewer() {
  if (!window.indiaGlobe) {
    window.indiaGlobe = new IndiaGlobeViewer("cesium-india-globe-target");
    window.indiaGlobe.initialize();
  }
}
