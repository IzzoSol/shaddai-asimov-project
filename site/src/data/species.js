// Same parameters and formulas as sap-canopy/urban_forest_explainer.py, so numbers match EduTwin.
export const SPECIES = {
  'Urban Oak (Quercus alba)': { max_h: 25, k: 0.08, canopy_factor: 0.6, carbon_factor: 0.45 },
  'Sugar Maple (Acer saccharum)': { max_h: 22, k: 0.09, canopy_factor: 0.55, carbon_factor: 0.42 },
  'Red Mangrove (Rhizophora mangle)': { max_h: 15, k: 0.12, canopy_factor: 0.7, carbon_factor: 0.55 },
  'Black Mangrove (Avicennia germinans)': { max_h: 12, k: 0.13, canopy_factor: 0.65, carbon_factor: 0.5 },
  'London Plane (Platanus x acerifolia)': { max_h: 20, k: 0.1, canopy_factor: 0.5, carbon_factor: 0.4 },
};
export const height = (age, p) => p.max_h * (1 - Math.exp(-p.k * age));
export const crown = (h, p) => Math.PI * ((h * p.canopy_factor) / 2) ** 2;
export const carbonT = (h, p) => (h * crown(h, p) * p.carbon_factor * 0.5 * 0.47) / 1000;
