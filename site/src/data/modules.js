// Every module maps to a real folder in the repo. Status words are deliberate:
// "Live" = on main and runnable, "In review" = open pull request, "Reference" = read/plan only.
const REPO = 'https://github.com/IzzoSol/shaddai-asimov-project';
export const modules = [
  { id: 'robotics', n: '02', title: 'Robotics Lab', path: 'robotics/', status: 'In review', tone: 'warn',
    blurb: 'A CPU MuJoCo quadruped that trots through a tree plot, plus run notes and a fetch script for the robots we plan to build.',
    tab: 'quadrupeds', ext: `${REPO}/pull/1` },
  { id: 'asimov1', n: '03', title: 'Asimov-1 Tech', path: 'asimov-1-tech/', status: 'Live', tone: 'ok',
    blurb: 'Independent builder reference for the open Asimov-1 humanoid: teardown index, offline tools, CLI and MCP server.',
    tab: 'humanoids', ext: `${REPO}/tree/main/asimov-1-tech` },
  { id: 'sim', n: '04', title: 'Simulation & physical AI', path: 'docs/NVIDIA_STACK_VERDICT.md', status: 'Planning', tone: '',
    blurb: 'What runs on the laptop today, what waits for ROS 2, and the NVIDIA tools queued for a GPU host.',
    tab: 'sim', ext: `${REPO}/blob/main/docs/NVIDIA_STACK_VERDICT.md` },
  { id: 'forest', n: '05', title: 'Forest digital twin', path: 'sap-canopy/ · asimov-center/', status: 'Live', tone: 'ok',
    blurb: 'Three.js urban and mangrove twin, the EduTwin explainer and the Asimov Center 15-year canopy sim.',
    tab: 'forest', ext: `${REPO}/tree/main/asimov-center` },
  { id: 'pot', n: '05b', title: 'Proof-of-Tree tooling', path: 'backend/ · sap-canopy/contracts/', status: 'Tested locally', tone: 'ok',
    blurb: 'Escrow with a 1% tree fund, a Proof-of-Tree claim and a payments leg that records intent and never trades.',
    tab: 'forest', ext: `${REPO}/tree/main/sap-canopy/contracts` },
  { id: 'catalog', n: '06', title: 'Open-source catalog', path: 'docs/open-source-robotics-tools.md', status: 'In review', tone: 'warn',
    blurb: '32 vetted robotics projects with licenses and an honest "can we run it here" tag.',
    tab: null, href: '#catalog', ext: `${REPO}/pull/1` },
  { id: 'story', n: '08', title: 'Story & writing', path: 'bible/ · asimov-quill-skill/ · asimov-site/', status: 'Live', tone: 'ok',
    blurb: 'The project canon, the QUILL long-form writing skill and the original Asimov site.',
    tab: null, href: `${REPO}/tree/main/bible`, ext: `${REPO}/tree/main/bible` },
];

export const roadmap = [
  { state: 'done', label: 'Done', title: 'Payments leg and contracts published', body: 'Fee policy, treasury report and the AgentPay / TreeNFT contracts, with offline test suites.' },
  { state: 'done', label: 'Done', title: 'Asimov Center canopy twin', body: 'Immersive canopy view, 15-year restoration sim, mission control and system diagrams.' },
  { state: 'done', label: 'Done', title: 'Asimov-1 Tech reference', body: 'Teardown index, offline robot tools, CLI and MCP server for the open humanoid.' },
  { state: 'review', label: 'In review', title: 'Robotics catalog + MuJoCo starter', body: '32 vetted projects and a CPU quadruped walking a tree plot. Pull request #1.' },
  { state: 'review', label: 'In review', title: 'This hub site', body: 'Tabbed projects hub built on SH-UI, with a per-project page for each entry in projects.json.' },
  { state: 'next', label: 'Next', title: 'A real robot in the plot', body: 'Swap the starter body for a MuJoCo Menagerie model and keep it CPU-friendly.' },
  { state: 'next', label: 'Next', title: 'Seedling arm demo', body: 'LeRobot with the SO-ARM100: record a "place a seedling" dataset, replay it in sim first.' },
  { state: 'later', label: 'Needs GPU', title: 'Physical-AI training path', body: 'Isaac Lab training, a GR00T policy and jetson-inference tree checks, once a GPU or Jetson host exists.' },
];
