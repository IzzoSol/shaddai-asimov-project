import raw from './tools.raw.json';

// Collapse the doc's free-text tags into three honest tiers.
const OVERRIDES = {
  'Tnkr': { tier: 'ref', status: 'Build hub, per-project licenses' },
  'NVIDIA/skills': { tier: 'now', status: 'Instruction-only, already adopted' },
  'MuJoCo': { tier: 'now', status: 'Runs on CPU, default sim here' },
  'MuJoCo Menagerie': { tier: 'now', status: 'CPU-friendly for viewing' },
  'FreeCAD': { tier: 'now', status: 'Runnable now' },
};

function tierOf(s) {
  const t = s.toLowerCase();
  if (t.startsWith('future') || t.includes('best first real hardware')) return 'future';
  if (t.includes('runnable now')) return 'now';
  return 'ref';
}

const KIND = {
  'Learn / build hubs': 'Hub',
  'Robot projects (hardware designs)': 'Robot',
  'Simulation and training': 'Sim',
  'Robot AI models and datasets': 'Model',
  'Frameworks, OS, and CAD': 'Framework',
};

const COPYLEFT = /GPL|CERN-OHL-S/;

export const tools = raw.map((t) => {
  const o = OVERRIDES[t.name] || {};
  const status = o.status || t.status || 'Reference';
  return {
    ...t,
    status,
    tier: o.tier || tierOf(status),
    kind: KIND[t.section] || 'Tool',
    copyleft: COPYLEFT.test(t.license),
    license: t.license.replace(/`/g, ''),
    use: t.use.replace(/\*\*/g, ''),
  };
});
