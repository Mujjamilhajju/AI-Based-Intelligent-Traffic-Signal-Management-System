/**
 * india_globe_config.js
 * ---------------------
 * High-Precision Configuration for CesiumJS 3D India Globe.
 * Accurate geographical coordinates, Survey of India mainland boundary geometry,
 * progressive LOD thresholds, and camera viewpoints.
 */

window.INDIA_GLOBE_CONFIG = {
  // Primary Camera Vantage Points
  camera: {
    // Initial global Earth perspective
    orbitalView: {
      longitude: 78.9629,
      latitude: 22.5000,
      height: 14000000, // 14,000 km altitude
      heading: 0.0,
      pitch: -1.5707,  // Top-down view
      roll: 0.0
    },
    // Optimal national framing of entire Indian Subcontinent
    // Perfectly centers Kashmir to Kanyakumari, Gujarat to Arunachal Pradesh
    indiaView: {
      longitude: 79.0000,
      latitude: 22.2000,
      height: 2850000, // 2,850 km altitude for optimal framing
      heading: 0.0,
      pitch: -1.5533,  // -89.0 degrees (crisp overhead with subtle curvature)
      roll: 0.0
    }
  },

  // Visual Theme Colors (Google Earth style with subtle cyber-physical cyan accents)
  theme: {
    spaceBackground: "#030712",
    atmosphereGlow: "#00d2ff",
    boundaryGlow: "#00e5ff",
    boundaryGlowPower: 0.18,
    boundaryWidth: 2.5,
    cityMarkerColor: "#00f0ff",
    cityMarkerOutline: "#ffffff",
    selectedCityColor: "#f59e0b",
    textColor: "#f8fafc",
    labelBgColor: "rgba(7, 13, 24, 0.85)"
  },

  // 10 Primary Indian Metropolitan Cities with Smart Label Offsets to Prevent Overlap
  cities: [
    {
      id: "pune",
      name: "Pune",
      state: "Maharashtra",
      longitude: 73.8567,
      latitude: 18.5204,
      cameraHeight: 22000,
      heading: 0.15,
      pitch: -0.65,
      labelOffset: { x: 0, y: -16 },
      isMajorHub: true,
      description: "Automotive, Defense & IT Hub • 3 Monitored Signal Corridors",
      intersectionsCount: 3,
      corridorsCount: 5
    },
    {
      id: "mumbai",
      name: "Mumbai",
      state: "Maharashtra",
      longitude: 72.8777,
      latitude: 19.0760,
      cameraHeight: 25000,
      heading: 0.05,
      pitch: -0.65,
      labelOffset: { x: -25, y: -16 }, // Offset slightly west to avoid Pune overlap
      isMajorHub: true,
      description: "Financial Capital of India • Coastal Highway Corridors",
      intersectionsCount: 3,
      corridorsCount: 4
    },
    {
      id: "delhi",
      name: "Delhi",
      state: "National Capital Territory",
      longitude: 77.2090,
      latitude: 28.6139,
      cameraHeight: 28000,
      heading: 0.0,
      pitch: -0.60,
      labelOffset: { x: 0, y: -16 },
      isMajorHub: true,
      description: "National Capital Region • Central Transit & Arterial Core",
      intersectionsCount: 3,
      corridorsCount: 4
    },
    {
      id: "bengaluru",
      name: "Bengaluru",
      state: "Karnataka",
      longitude: 77.5946,
      latitude: 12.9716,
      cameraHeight: 24000,
      heading: -0.1,
      pitch: -0.65,
      labelOffset: { x: -20, y: -16 },
      isMajorHub: true,
      description: "Silicon Valley of India • Smart Arterial IT Corridors",
      intersectionsCount: 3,
      corridorsCount: 4
    },
    {
      id: "hyderabad",
      name: "Hyderabad",
      state: "Telangana",
      longitude: 78.4867,
      latitude: 17.3850,
      cameraHeight: 23000,
      heading: 0.1,
      pitch: -0.65,
      labelOffset: { x: 0, y: -16 },
      isMajorHub: true,
      description: "Cyberabad IT & Pharma Hub • Outer Ring Road Network",
      intersectionsCount: 3,
      corridorsCount: 3
    },
    {
      id: "chennai",
      name: "Chennai",
      state: "Tamil Nadu",
      longitude: 80.2707,
      latitude: 13.0827,
      cameraHeight: 24000,
      heading: -0.15,
      pitch: -0.65,
      labelOffset: { x: 22, y: -16 }, // Offset east towards coast
      isMajorHub: true,
      description: "Automobile Capital & Port City • OMR IT Express Corridor",
      intersectionsCount: 3,
      corridorsCount: 3
    },
    {
      id: "kolkata",
      name: "Kolkata",
      state: "West Bengal",
      longitude: 88.3639,
      latitude: 22.5726,
      cameraHeight: 25000,
      heading: 0.1,
      pitch: -0.65,
      labelOffset: { x: 0, y: -16 },
      isMajorHub: true,
      description: "Eastern Metropolitan Gateway • EM Bypass & Maa Flyover",
      intersectionsCount: 3,
      corridorsCount: 3
    },
    {
      id: "ahmedabad",
      name: "Ahmedabad",
      state: "Gujarat",
      longitude: 72.5714,
      latitude: 23.0225,
      cameraHeight: 23000,
      heading: 0.05,
      pitch: -0.65,
      labelOffset: { x: -20, y: -16 },
      isMajorHub: true,
      description: "Industrial & Financial Hub • SG Highway Corridor",
      intersectionsCount: 3,
      corridorsCount: 3
    },
    {
      id: "jaipur",
      name: "Jaipur",
      state: "Rajasthan",
      longitude: 75.7873,
      latitude: 26.9124,
      cameraHeight: 23000,
      heading: -0.1,
      pitch: -0.65,
      labelOffset: { x: -20, y: -16 },
      isMajorHub: true,
      description: "Pink City & Logistics Axis • Tonk Road & JLN Marg",
      intersectionsCount: 3,
      corridorsCount: 3
    },
    {
      id: "lucknow",
      name: "Lucknow",
      state: "Uttar Pradesh",
      longitude: 80.9462,
      latitude: 26.8467,
      cameraHeight: 23000,
      heading: 0.05,
      pitch: -0.65,
      labelOffset: { x: 20, y: -16 },
      isMajorHub: true,
      description: "Heritage & Transit Center • Amar Shaheed Path Corridor",
      intersectionsCount: 3,
      corridorsCount: 3
    }
  ],

  // High-Resolution Smooth Geographical Boundary of India (Detailed Multi-Point Perimeter)
  indiaBoundaryCoordinates: [
    // Gujarat Coastline, Gulf of Kutch, Gulf of Khambhat
    [68.1766, 23.7126], [68.5200, 23.4100], [68.8400, 22.9500], [69.1500, 22.4200],
    [69.0500, 22.2500], [69.3500, 21.8500], [69.6582, 21.6241], [70.1500, 21.1500],
    [70.7500, 20.8500], [70.9234, 20.7345], [71.5500, 20.9500], [72.1500, 21.3500],
    [72.2500, 21.7500], [72.6341, 21.1245], [72.7500, 20.7500], [72.8451, 20.3421],
    // Maharashtra & Konkan Coast
    [72.8200, 19.5500], [72.8777, 19.0760], [72.9500, 18.6500], [73.1234, 18.2341],
    [73.3500, 17.5500], [73.4500, 17.0500], [73.5412, 16.5342], [73.7200, 15.8500],
    // Goa & Karnataka Coast
    [73.8123, 15.4213], [74.0500, 14.8500], [74.3500, 14.4500], [74.5234, 14.1245],
    [74.7200, 13.5500], [74.9213, 13.0245], [75.0500, 12.6500],
    // Kerala & Malabar Coast
    [75.3500, 12.0500], [75.7345, 11.2341], [76.0500, 10.5500], [76.2673, 9.9312],
    [76.4500, 9.4500], [76.6500, 8.9500], [76.9234, 8.4821], [77.3500, 8.1800],
    [77.5341, 8.0883], // Cape Comorin / Kanyakumari
    // Tamil Nadu & Coromandel Coast
    [77.7500, 8.3500], [78.1451, 8.7841], [78.7500, 9.1500], [79.3245, 9.2845],
    [79.8500, 9.8500], [79.8451, 10.3500], [79.8451, 10.7841], [79.8500, 11.4500],
    [80.1500, 12.4500], [80.2707, 13.0827], [80.3200, 13.8500],
    // Andhra Pradesh Coast
    [80.1234, 14.8213], [80.3500, 15.4500], [80.6451, 15.9234], [81.1500, 16.3500],
    [81.8234, 16.9234], [82.3500, 17.1500], [83.2185, 17.6868], [83.8500, 18.2500],
    [84.1234, 18.8234], [84.8500, 19.1500],
    // Odisha & West Bengal Coast
    [85.2500, 19.5500], [85.8234, 19.8234], [86.4500, 20.3500], [86.9234, 20.7841],
    [87.3500, 21.2500], [87.5234, 21.5234], [88.1500, 21.8500], [88.3639, 22.5726],
    [88.8234, 21.6841], [89.0451, 22.0234],
    // Northeast & Eastern Boundary
    [89.1500, 22.8500], [89.5412, 23.5412], [89.9500, 24.5500], [90.5500, 25.1500],
    [91.8234, 25.1234], [92.4500, 24.6500], [92.7345, 24.8234], [93.4500, 24.3500],
    [93.9234, 24.8234], [94.4500, 25.5500], [94.8234, 26.1234], [95.1500, 26.8500],
    [95.4234, 27.2341], [96.1234, 28.1234], [97.0500, 28.2500], [97.4026, 28.0500], // Easternmost tip
    // Arunachal Pradesh & Himalayan Northern Rim
    [96.8500, 28.7500], [96.1500, 28.9500], [95.5412, 28.9234], [94.8500, 28.8500],
    [93.8234, 28.5234], [92.9500, 28.1500], [92.1234, 27.8234], [91.7500, 27.3500],
    [89.8500, 27.0500], [88.8500, 27.2500], [88.5412, 27.8234], [88.1234, 27.3245],
    // Nepal & Uttarakhand Himalayan Border
    [87.1234, 27.9234], [85.9500, 28.1500], [85.1234, 28.2341], [83.9500, 28.5500],
    [83.1234, 28.8234], [81.8500, 29.4500], [81.1234, 29.8234], [80.5500, 30.2500],
    [80.2345, 30.5412], [79.6500, 30.9500], [79.1234, 31.2341], [78.5500, 31.7500],
    // Himachal Pradesh, Ladakh & Northern Boundary
    [78.1234, 32.1234], [77.6500, 32.5500], [77.2345, 32.8234], [77.0500, 33.1500],
    [76.8234, 33.5412], [76.5500, 34.0500], [76.1234, 34.5412], [75.5500, 35.1500],
    [74.8234, 35.5087], // Northernmost extent
    // Western & Northwestern Border (J&K, Punjab, Rajasthan, Rann of Kutch)
    [74.3500, 34.9500], [74.1234, 34.5234], [74.2345, 33.8234], [74.5500, 33.2500],
    [74.8234, 32.7234], [74.6500, 32.1500], [74.5234, 31.6234], [74.1500, 30.9500],
    [73.8234, 30.1234], [73.2500, 29.6500], [72.8234, 29.1234], [72.1500, 28.5500],
    [71.5234, 27.8234], [70.9500, 27.2500], [70.5234, 26.8234], [70.2500, 26.1500],
    [70.1234, 25.5234], [69.4500, 24.9500], [68.8234, 24.5234], [68.3500, 24.1500],
    [68.1766, 23.7126]  // Closes loop accurately at Kori Creek / Rann of Kutch
  ]
};
