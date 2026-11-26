const BASE = "/assets";

/** Path helpers for the shared PNG asset pack served from `public/assets`. */
export const assetIcon = (name: string) => `${BASE}/icons/${name}.png`;
export const assetStatus = (name: string) => `${BASE}/status/${name}.png`;
export const assetGraphic = (name: string) => `${BASE}/graphics/${name}.png`;
