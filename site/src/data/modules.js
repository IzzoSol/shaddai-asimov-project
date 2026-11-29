// Every module maps to a real folder in the repo. Status words are deliberate:
// "Live" = on main and runnable, "In review" = open pull request, "Reference" = read/plan only.
const REPO = 'https://github.com/IzzoSol/shaddai-asimov-project';
export const modules = [
  { id: 'robotics', n: '02', title: 'Robotics Lab', path: 'robotics/', status: 'In review', tone: 'warn',
    blurb: 'A CPU MuJoCo quadruped that trots through a tree plot, plus run notes and a fetch script for the robots we plan to build.',
    tab: 'quadrupeds', ext: `${REPO}/pull/1` },
  { id: 'asimov1', n: '03', title: 'Asimov-1 Tech', path: 'asimov-1-tech/', status: 'Live', tone: 'ok',
    blurb: 'Independent builder reference for the open Asimov-1 humanoid: verified specs, 273-part teardown, 11 offline tools, 75-entry knowledge base, 7+1 field policies, CLI and MCP server. 24/24 checks passed.',
    tab: 'humanoids', ext: `${REPO}/tree/main/asimov-1-tech` },
  { id: 'sim', n: '04', title: 'Simulation & physical AI', path: 'docs/NVIDIA_STACK_VERDICT.md', status: 'Planning', tone: '',
    blurb: 'What runs on the laptop today, what waits for ROS 2, and the NVIDIA tools queued for a GPU host.',
    tab: 'sim', ext: `${REPO}/blob/main/docs/NVIDIA_STACK_VERDICT.md` },
  { id: 'catalog', n: '06', title: 'Open-source catalog', path: 'docs/open-source-robotics-tools.md', status: 'In review', tone: 'warn',
    blurb: '32 vetted robotics projects with licenses and an honest "can we run it here" tag.',
    tab: null, href: '#/catalog', ext: `${REPO}/pull/1` },
  { id: 'forest', n: '05', title: 'Forest digital twin', path: 'sap-canopy/ · asimov-center/', status: 'Live', tone: 'ok',
    blurb: 'A plot-scale digital twin — Three.js urban and mangrove scenes, the EduTwin explainer and a 15-year canopy sim — and the field-robot path that would walk it.',
    tab: 'forest', ext: `${REPO}/tree/main/asimov-center` },
  { id: 'sap', n: '07', title: 'S.A.P. — the full program', path: 'sap-canopy/ · backend/ · docs/', status: 'Live', tone: 'ok',
    blurb: 'Our own green-initiative stack in three legs: the EduTwin explainer and canopy twin, a treasury that records fee routing without custody, and escrow contracts. Tests behind each leg, honest limits on the page.',
    tab: 'sap', ext: `${REPO}/blob/main/README.md` },
];

export const roadmap = [
  { state: 'done', label: 'Done', title: 'Asimov-1 Tech reference', body: 'Builder\'s reference on main: 11 offline tools, CLI, MCP, 75-entry knowledge base, 7+1 field policies. 24/24 checks passed.' },
  { state: 'done', label: 'Done', title: 'Forest digital twin and EduTwin', body: 'A plot-scale canopy twin and explainer, the kind of world a field robot would inspect.' },
  { state: 'review', label: 'In review', title: 'Robotics catalog + MuJoCo starter', body: '32 vetted projects and a CPU quadruped walking a tree plot. Pull request #1.' },
  { state: 'review', label: 'In review', title: 'This hub site', body: 'Cinematic hub on SH-UI: an intro sequence, a scroll-driven chapter reel, a HyperFrames video reel and a page for every entry in projects.json.' },
  { state: 'next', label: 'Next', title: 'A real robot in the plot', body: 'Swap the starter body for a MuJoCo Menagerie model and keep it CPU-friendly.' },
  { state: 'next', label: 'Next', title: 'Seedling arm demo', body: 'LeRobot with the SO-ARM100: record a "place a seedling" dataset, replay it in sim first.' },
  { state: 'later', label: 'Needs GPU', title: 'Physical-AI training path', body: 'Isaac Lab training, a GR00T policy and jetson-inference vision on the edge, once a GPU or Jetson host exists.' },
];
