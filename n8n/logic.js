// Pure logic, shared by the tests and by the n8n Code node (see build.js).
const BASE = 'https://www.onlinejobs.ph';
const KEEP = 2000; // ponytail: ids kept; the page shows ~30 newest, so plenty

const decodeEntities = (s) => s
  .replace(/&#x([0-9a-f]+);/gi, (_, h) => String.fromCodePoint(parseInt(h, 16)))
  .replace(/&#(\d+);/g, (_, d) => String.fromCodePoint(+d))
  .replace(/&(amp|lt|gt|quot|apos|nbsp);/g, (_, n) => ({ amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' }[n]));
const clean = (s) => decodeEntities(s.replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim();

function parse(page) {
  const jobs = [];
  for (const m of page.matchAll(/<a href="(\/jobseekers\/job\/[^"]*?-(\d+))".*?<!-- End -->/gs)) {
    const b = m[0];
    const title = /<h4[^>]*>(.*?)(?:<span|<\/h4>)/s.exec(b);
    const rate = /<dd class="col">(.*?)<\/dd>/s.exec(b);
    const posted = /Posted on ([\d-]+ \d\d:\d\d)/.exec(b);
    jobs.push({
      id: m[2],
      title: title ? clean(title[1]) : '',
      rate: (rate && clean(rate[1])) || 'not stated',
      posted: posted ? posted[1] : '',
      url: BASE + m[1],
      text: clean(b), // title + desc snippet + category tags
    });
  }
  if (!jobs.length) throw new Error('no jobs parsed: site layout changed or blocked');
  return jobs;
}

const esc = (w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const has = (words, text) => words.some((w) => new RegExp('\\b' + esc(w) + '\\b', 'i').test(text));

function matches(job, cfg) {
  const t = job.text;
  const wanted = has(cfg.include, t) || (cfg.all_of || []).some((g) => g.every((w) => has([w], t)));
  return wanted && !has(cfg.exclude, t);
}

// seen: {id: 1} map, or null on first run (baseline: mark everything, send nothing)
function decide(jobs, seen, cfg) {
  const next = { ...(seen || {}) };
  const toSend = [];
  for (const j of jobs) {
    if (!seen) { next[j.id] = 1; continue; }
    if (!(j.id in next) && matches(j, cfg)) toSend.push(j);
    next[j.id] = 1;
  }
  return { seen: Object.fromEntries(Object.entries(next).slice(-KEEP)), toSend };
}

if (typeof module !== 'undefined') module.exports = { parse, matches, decide };
