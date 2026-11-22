const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

const models = window.MODELS || { done: [], next: [] };
const modelGrid = document.getElementById("models");
const tile = (m, i, kind) => {
  const el = document.createElement("article");
  el.className = `element reveal ${kind === "future" ? "future" : "tilt"} ${kind === "active" ? "active" : ""}`;
  el.style.setProperty("--score", m.score ?? 0);
  const top = document.createElement("div");
  top.className = "el-top";
  const nr = document.createElement("span");
  nr.textContent = m.nr;
  top.append(nr);
  if (kind !== "future") {
    const tag = document.createElement("span");
    tag.textContent = kind === "active" ? "aktiv" : m.date;
    top.append(tag);
  }
  const symbol = document.createElement("div");
  symbol.className = "el-symbol";
  symbol.textContent = m.symbol;
  const bottom = document.createElement("div");
  bottom.className = "el-bottom";
  const name = document.createElement("span");
  name.className = "el-name";
  name.textContent = m.name;
  bottom.append(name);
  if (kind !== "future") {
    const sub = document.createElement("span");
    sub.className = "el-sub";
    sub.textContent = `${m.score} % erkannt`;
    bottom.append(sub);
  }
  el.append(top, symbol, bottom);
  if (kind !== "future") {
    const bar = document.createElement("div");
    bar.className = "bar";
    bar.append(document.createElement("i"));
    el.append(bar);
  }
  el.style.transitionDelay = `${i * 0.08}s`;
  return el;
};
models.done.forEach((m, i) => modelGrid.append(tile(m, i, i === models.done.length - 1 ? "active" : "done")));
models.next.forEach((m, i) => modelGrid.append(tile(m, models.done.length + i, "future")));
const bench = models.bench || [];
if (bench.length) {
  document.getElementById("bench").hidden = false;
  const rows = document.getElementById("bench-rows");
  const cell = (v) => {
    const c = document.createElement("div");
    c.className = "bench-cell";
    c.style.setProperty("--v", v);
    c.textContent = `${v} %`;
    return c;
  };
  for (const b of bench) {
    const row = document.createElement("div");
    row.className = "bench-row";
    const name = document.createElement("span");
    name.textContent = b.name;
    row.append(name, cell(b.score), cell(b.found), cell(b.real));
    rows.append(row);
  }
}
const latest = models.done.at(-1);
if (latest) {
  document.getElementById("hero-nr").textContent = latest.nr;
  document.getElementById("hero-symbol").textContent = latest.symbol;
  document.getElementById("hero-name").textContent = latest.name;
  document.getElementById("hero-sub").textContent = `erkennt ${latest.score} % der Einheiten`;
  document.getElementById("dl-meta").textContent = `Modell ${latest.name} · Stand ${latest.date}`;
}

const nav = document.querySelector(".nav");
window.addEventListener("scroll", () => nav.classList.toggle("scrolled", window.scrollY > 8), { passive: true });

const countUp = (el) => {
  const target = parseFloat(el.dataset.count);
  const decimals = parseInt(el.dataset.decimals || "0", 10);
  const suffix = el.dataset.suffix || "";
  const format = (v) => v.toLocaleString("de-DE", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + suffix;
  if (calm) { el.textContent = format(target); return; }
  const start = performance.now(), duration = 1400;
  const step = (now) => {
    const t = Math.min((now - start) / duration, 1);
    el.textContent = format(target * (1 - Math.pow(1 - t, 3)));
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
};

const observer = new IntersectionObserver((entries) => {
  for (const e of entries) {
    if (!e.isIntersecting) continue;
    e.target.classList.add("visible");
    e.target.querySelectorAll("[data-count]").forEach(countUp);
    observer.unobserve(e.target);
  }
}, { threshold: 0.2 });
document.querySelectorAll(".reveal").forEach((el) => observer.observe(el));

if (!calm) {
  document.querySelectorAll(".tilt").forEach((card) => {
    card.addEventListener("pointermove", (ev) => {
      const r = card.getBoundingClientRect();
      const x = (ev.clientX - r.left) / r.width, y = (ev.clientY - r.top) / r.height;
      card.style.setProperty("--mx", `${x * 100}%`);
      card.style.setProperty("--my", `${y * 100}%`);
      card.style.transform = `rotateX(${(0.5 - y) * 10}deg) rotateY(${(x - 0.5) * 12}deg) translateZ(0)`;
    });
    card.addEventListener("pointerleave", () => { card.style.transform = ""; });
  });
}

const canvas = document.getElementById("bg");
const ctx = canvas.getContext("2d");
let dots = [], width = 0, height = 0;

const resize = () => {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  width = window.innerWidth; height = window.innerHeight;
  canvas.width = width * dpr; canvas.height = height * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const count = Math.round(Math.min(70, (width * height) / 22000));
  dots = Array.from({ length: count }, () => ({
    x: Math.random() * width, y: Math.random() * height,
    vx: (Math.random() - 0.5) * 0.25, vy: (Math.random() - 0.5) * 0.25,
    gold: Math.random() < 0.15,
  }));
};

const grid = () => {
  ctx.strokeStyle = "rgba(255,255,255,0.025)";
  ctx.lineWidth = 1;
  for (let x = 0; x < width; x += 48) { ctx.beginPath(); ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, height); ctx.stroke(); }
  for (let y = 0; y < height; y += 48) { ctx.beginPath(); ctx.moveTo(0, y + 0.5); ctx.lineTo(width, y + 0.5); ctx.stroke(); }
};

const paint = () => {
  ctx.clearRect(0, 0, width, height);
  grid();
  for (const p of dots) {
    if (!calm) {
      p.x += p.vx; p.y += p.vy;
      if (p.x < 0 || p.x > width) p.vx *= -1;
      if (p.y < 0 || p.y > height) p.vy *= -1;
    }
  }
  for (let i = 0; i < dots.length; i++) {
    for (let j = i + 1; j < dots.length; j++) {
      const a = dots[i], b = dots[j];
      const d = Math.hypot(a.x - b.x, a.y - b.y);
      if (d < 140) {
        ctx.strokeStyle = `rgba(154,163,175,${0.12 * (1 - d / 140)})`;
        ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); ctx.stroke();
      }
    }
  }
  for (const p of dots) {
    ctx.fillStyle = p.gold ? "rgba(242,179,61,0.8)" : "rgba(196,201,208,0.45)";
    ctx.beginPath(); ctx.arc(p.x, p.y, p.gold ? 2 : 1.4, 0, Math.PI * 2); ctx.fill();
  }
  if (!calm) requestAnimationFrame(paint);
};

window.addEventListener("resize", resize);
resize();
paint();

const toast = document.createElement("div");
toast.className = "toast";
toast.setAttribute("role", "status");
document.body.appendChild(toast);
document.getElementById("dl-btn").addEventListener("click", (ev) => {
  if (ev.currentTarget.getAttribute("href") !== "#") return;
  ev.preventDefault();
  toast.textContent = "Der Download ist noch privat. Frag nach Zugang.";
  toast.classList.add("show");
  setTimeout(() => toast.classList.remove("show"), 2600);
});
