import L from "leaflet";

export const SURAT_CENTER: [number, number] = [21.1702, 72.8311];

/** OpenStreetMap's own tiles, turned grey by the "quiet-tiles" class so the data on top stands out. */
export const TILES = {
  url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  className: "quiet-tiles",
  maxZoom: 19
};

const dot = (fill: string) =>
  L.divIcon({
    className: "",
    iconSize: [20, 20],
    html: `<div style="width:20px;height:20px;border-radius:50%;background:${fill};border:5px solid #1d1b16;box-shadow:0 0 0 2px #fff"></div>`
  });

export const START_ICON = dot("#fff");
export const END_ICON = dot("#1d1b16");
export const PLACE_ICON = dot("#ffc629");
