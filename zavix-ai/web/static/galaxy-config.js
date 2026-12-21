// The seven planets of the Stock Market Galaxy. Each `page` is the data-page value of an
// existing nav button; selecting a planet clicks that button, so navigation is unchanged.
export const planets = [
  { page: "dashboard", name: "Dashboard", note: "Overview of your workspace", color: "#7ef0b0", dark: "#13402f", radius: 1.5, orbit: 8.5, speed: .18, style: "grid", subtitle: "OVERVIEW · HOLDINGS · DRIVERS" },
  { page: "market", name: "Market", note: "Indices, sectors and stocks", color: "#4aa8ff", dark: "#0f2c55", radius: 1.8, orbit: 11.5, speed: .14, style: "candles", subtitle: "INDICES · SECTORS · STOCKS" },
  { page: "watchlist", name: "Watchlist", note: "Symbols you are tracking", color: "#b49bff", dark: "#2c2163", radius: 1.2, orbit: 14, speed: .12, style: "radar", subtitle: "TRACKED SYMBOLS · ALERTS" },
  { page: "portfolio", name: "Portfolio", note: "Holdings and risk", color: "#ffd27a", dark: "#5a3d0c", radius: 1.6, orbit: 16.8, speed: .1, style: "pie", subtitle: "HOLDINGS · ALLOCATION · RISK" },
  { page: "trade", name: "Trade", note: "Virtual practice orders", color: "#ff8a7a", dark: "#5d1a12", radius: 1.3, orbit: 19.5, speed: .09, style: "twin", subtitle: "VIRTUAL ORDERS · PRACTICE BOOK" },
  { page: "assistant", name: "Assistant", note: "Ask about your data", color: "#6ff0ff", dark: "#0f4652", radius: 1.4, orbit: 22, speed: .08, style: "neural", subtitle: "QUESTIONS · SOURCES · EVIDENCE" },
  { page: "lab", name: "Data Lab", note: "Datasets and indicators", color: "#c6ff7a", dark: "#34500e", radius: 1.35, orbit: 24.5, speed: .07, style: "hex", subtitle: "DATASETS · INDICATORS · TESTS" },
];
