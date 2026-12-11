import { gsap } from 'gsap';

// Cinematic intro: letterbox, boot lines, a rapid cut through the hub's categories,
// the wordmark draws itself, then a shutter opens on the live 3D hero.
// Plays once per session, never for reduced motion or deep links, skippable any time.
// `?intro=1` forces it (handy for reviews and screenshots).
export function shouldPlayIntro() {
  const force = new URLSearchParams(location.search).has('intro');
  if (force) return true;
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return false;
  if (location.hash && !['#top', '#', '#/'].includes(location.hash)) return false;
  try { return !sessionStorage.getItem('asimov-intro'); } catch { return true; }
}

export function playIntro(root, { labels = [], onReveal, onDone } = {}) {
  const $ = (s) => root.querySelector(s);
  const cut = $('.intro-cut');
  cut.innerHTML = labels.map((l, i) => `<span><em>${String(i + 1).padStart(2, '0')}</em>${l}</span>`).join('');
  const cuts = [...cut.children];
  const path = $('.intro-mark path');
  const len = path.getTotalLength();
  gsap.set(path, { strokeDasharray: len, strokeDashoffset: len, fillOpacity: 0 });
  gsap.set(cuts, { autoAlpha: 0 });

  let revealed = false;
  const reveal = () => { if (!revealed) { revealed = true; onReveal?.(); } };
  const finish = () => {
    reveal();
    try { sessionStorage.setItem('asimov-intro', '1'); } catch { /* private mode */ }
    root.remove();
    document.documentElement.classList.remove('intro-on');
    onDone?.();
  };

  const tl = gsap.timeline({ onComplete: finish });
  tl.from('.intro-bar.t', { yPercent: -100, duration: 0.5, ease: 'power3.out' }, 0)
    .from('.intro-bar.b', { yPercent: 100, duration: 0.5, ease: 'power3.out' }, 0)
    .from('.intro-boot li', { autoAlpha: 0, x: -12, duration: 0.25, stagger: 0.16, ease: 'power2.out' }, 0.25)
    .to('.intro-scan', { scaleX: 1, duration: 1.1, ease: 'power2.inOut' }, 0.3)
    .to('.intro-boot', { autoAlpha: 0, duration: 0.25 }, 1.25);
  // rapid cut through the categories, each holds ~0.16s
  cuts.forEach((c, i) => {
    const at = 1.35 + i * 0.16;
    tl.set(c, { autoAlpha: 1 }, at).set(c, { autoAlpha: 0 }, at + 0.15);
  });
  const t2 = 1.4 + cuts.length * 0.16;
  tl.to(path, { strokeDashoffset: 0, duration: 0.9, ease: 'power2.inOut' }, t2)
    .to(path, { fillOpacity: 1, duration: 0.4 }, t2 + 0.7)
    .from('.intro-word span', { yPercent: 120, duration: 0.8, stagger: 0.05, ease: 'expo.out' }, t2 + 0.25)
    .from('.intro-tag', { autoAlpha: 0, y: 10, duration: 0.5 }, t2 + 0.7)
    .add(reveal, t2 + 1.45)
    .to('.intro-center', { scale: 1.08, autoAlpha: 0, duration: 0.6, ease: 'power2.in' }, t2 + 1.5)
    .to('.intro-shutter.t', { yPercent: -100, duration: 0.9, ease: 'expo.inOut' }, t2 + 1.6)
    .to('.intro-shutter.b', { yPercent: 100, duration: 0.9, ease: 'expo.inOut' }, t2 + 1.6)
    .to('.intro-bar', { autoAlpha: 0, duration: 0.4 }, t2 + 2.1);

  const skip = () => { tl.progress(1); };
  $('.intro-skip').addEventListener('click', skip);
  addEventListener('keydown', function k(e) { if (e.key === 'Escape' || e.key === 'Enter' || e.key === ' ') { removeEventListener('keydown', k); skip(); } });
  root.addEventListener('wheel', skip, { passive: true, once: true });
  return tl;
}
