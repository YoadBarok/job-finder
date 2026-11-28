#!/usr/bin/env python3
"""Browser fallback for poll_boards.py, for when this shell has no internet (some cloud sandboxes).

    python3 browser_fetch.py --data <DATA> > fetch.js

Run fetch.js (prefixed with "await ") in a browser tab (Claude's built-in browser or Claude in Chrome) on a page of one of the job-board
APIs, e.g. https://boards-api.greenhouse.io/v1/boards/gitlab/jobs - the public board APIs allow cross-site reads.
It fetches every board in companies.json plus the free feeds, keeps only fresh, title-matching jobs, and stores
them on the page. It returns a short summary; then read the jobs page by page:

    JSON.stringify(window.__jf.jobs)   // all kept jobs; a large result is saved to a file by the tool
    window.__jf.page(0)                // or 30 at a time: page(1), page(2)... until it returns []

Pass the saved file (or the pages saved as one JSON list) to the same pipeline as a normal run:

    python3 poll_boards.py --data <DATA> --import <that file> --no-feeds

Only public, unauthenticated endpoints are read; nothing is sent anywhere. Job text is condensed to the sentences
that matter for eligibility and scoring (location, hiring rules, pay, skills), so pages stay small.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from jf_config import data_dir  # noqa: E402
import poll_boards as pb  # noqa: E402

JS = r"""
(async () => {
const CFG = __CFG__;
const now = Date.now();
const req = CFG.require.map(p => new RegExp(p, "i")), exc = CFG.exclude.map(p => new RegExp(p, "i"));
const keep = new RegExp(CFG.relevant, "i");
const titleOk = t => !exc.some(r => r.test(t)) && (!req.length || req.some(r => r.test(t)));
const strip = h => { let t = String(h || "");
  for (let i = 0; i < 2; i++) t = t.replace(/<[^>]+>/g, " ").replace(/&nbsp;/g, " ").replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&");
  return t.replace(/\s+/g, " ").trim(); };
const condense = t => { const s = strip(t); const parts = s.split(/(?<=[.!?;])\s+|\s[•·]\s/);
  const head = s.slice(0, 280); const hits = parts.filter(p => p.length < 400 && keep.test(p));
  return (head + " … " + hits.join(" ")).slice(0, CFG.maxText); };
const age = d => { if (d === null || d === undefined || d === "") return null;
  let v = d; if (typeof v === "string" && /^\d+$/.test(v)) v = Number(v);
  const ms = typeof v === "number" ? (v > 1e11 ? v : v * 1000) : Date.parse(String(v).replace(" UTC", "Z"));
  return isNaN(ms) ? null : Math.floor((now - ms) / 864e5); };
const out = [], errors = [], counts = {};
const add = j => { counts[j.ats] = (counts[j.ats] || 0) + 1; const a = age(j.posted);
  if (a === null || a > CFG.maxAge || !titleOk(j.title || "")) return;
  j.text = condense(j.text); out.push(j); };
const get = async (u, raw) => { const r = await fetch(u); if (!r.ok) throw new Error("HTTP " + r.status);
  return raw ? r.text() : r.json(); };
const N = {
  greenhouse: (c, s, d) => (d.jobs || []).forEach(j => add({company: c, slug: s, ats: "greenhouse", id: String(j.id),
    title: j.title, location: (j.location || {}).name || "", posted: j.first_published || j.updated_at,
    url: j.absolute_url, text: j.content, salary: null, remote_flag: null, workplace: null})),
  ashby: (c, s, d) => (d.jobs || []).forEach(j => { if (j.isListed === false) return;
    const locs = [j.location || ""].concat((j.secondaryLocations || []).map(x => (x || {}).location || ""));
    const comp = j.compensation || {}; const wp = String(j.workplaceType || "").toLowerCase();
    add({company: c, slug: s, ats: "ashby", id: j.id, title: j.title, location: locs.filter(Boolean).join("; "),
      posted: j.publishedAt, url: j.jobUrl, text: j.descriptionPlain || j.descriptionHtml,
      salary: comp.compensationTierSummary || comp.scrapeableCompensationSalarySummary || null,
      remote_flag: j.isRemote ?? null, workplace: wp.includes("remote") ? "remote" : wp.includes("hybrid") ? "hybrid" : wp ? "onsite" : null}); }),
  lever: (c, s, d) => (Array.isArray(d) ? d : []).forEach(j => { const cat = j.categories || {};
    const wp = String(j.workplaceType || "").toLowerCase();
    add({company: c, slug: s, ats: "lever", id: j.id, title: j.text, location: (cat.allLocations || []).join("; ") || cat.location || "",
      posted: j.createdAt, url: j.hostedUrl, text: (j.descriptionPlain || "") + " " + (j.lists || []).map(l => l.text + " " + strip(l.content)).join(" ") + " " + (j.additionalPlain || ""),
      salary: j.salaryRange ? `${j.salaryRange.currency} ${j.salaryRange.min}-${j.salaryRange.max}` : null,
      remote_flag: wp === "remote" || null, workplace: wp === "remote" ? "remote" : wp === "hybrid" ? "hybrid" : wp === "on-site" ? "onsite" : null}); }),
  workable: (c, s, d) => (d.jobs || []).forEach(j => { const locs = (j.locations || []).filter(l => !l.hidden)
      .map(l => [l.city, l.region, l.country].filter(Boolean).join(", "));
    add({company: c, slug: s, ats: "workable", id: String(j.shortcode || j.code || j.url), title: j.title,
      location: (locs.length ? locs : [[j.city, j.state, j.country].filter(Boolean).join(", ")]).join("; "),
      posted: j.published_on || j.created_at, url: j.url || j.shortlink, text: [j.department, j.function, j.employment_type].filter(Boolean).join(" "),
      salary: null, remote_flag: !!j.telecommuting, workplace: j.telecommuting ? "remote" : null, needs_description: true}); }),
  recruitee: (c, s, d) => (d.offers || []).forEach(j => { if (j.status && j.status !== "published") return;
    const sal = j.salary || {};
    add({company: c, slug: s, ats: "recruitee", id: String(j.id), title: j.title,
      location: j.location || [j.city, j.country].filter(Boolean).join(", "), posted: j.published_at || j.created_at,
      url: j.careers_url, text: (j.description || "") + " " + (j.requirements || ""),
      salary: sal.min || sal.max ? `${sal.currency || ""} ${sal.min}-${sal.max} ${sal.period || ""}`.trim() : null,
      remote_flag: !!j.remote, workplace: j.hybrid ? "hybrid" : j.remote ? "remote" : j.on_site ? "onsite" : null}); }),
  personio: (c, s, xml) => { const doc = new DOMParser().parseFromString(xml, "text/xml");
    [...doc.getElementsByTagName("position")].forEach(p => { const g = t => ((p.getElementsByTagName(t)[0] || {}).textContent || "").trim();
      const offices = [g("office")].concat([...p.getElementsByTagName("additionalOffice")].map(o => o.textContent.trim()));
      const desc = [...p.getElementsByTagName("jobDescription")].map(d => ((d.getElementsByTagName("name")[0] || {}).textContent || "") + " " + ((d.getElementsByTagName("value")[0] || {}).textContent || "")).join(" ");
      const id = g("id");
      add({company: c, slug: s, ats: "personio", id, title: g("name"), location: offices.filter(Boolean).join("; "),
        posted: g("createdAt"), url: /^\d+$/.test(id) ? `https://${s}.jobs.personio.de/job/${id}` : "",
        text: [g("department"), g("seniority"), g("schedule"), desc].join(" "), salary: null, remote_flag: null, workplace: null}); }); },
};
const FEEDS = {
  arbeitnow: d => (d.data || []).forEach(j => add({company: j.company_name, ats: "arbeitnow", id: j.slug, title: j.title,
    location: j.location, posted: j.created_at, url: j.url, text: (j.description || "") + " " + (j.tags || []).join(" "), salary: null,
    remote_flag: !!j.remote, workplace: j.remote ? "remote" : "onsite", source: "Arbeitnow (arbeitnow.com)", source_url: j.url})),
  jobicy: d => (d.jobs || []).forEach(j => add({company: j.companyName, ats: "jobicy", id: String(j.id), title: j.jobTitle,
    location: j.jobGeo, posted: j.pubDate, url: j.url, text: j.jobDescription || j.jobExcerpt,
    salary: j.annualSalaryMin ? `${j.salaryCurrency || ""} ${j.annualSalaryMin}-${j.annualSalaryMax} year` : null,
    remote_flag: true, workplace: "remote", source: "Jobicy (jobicy.com)", source_url: j.url})),
  remoteok: d => (Array.isArray(d) ? d : []).forEach(j => { if (!j || j.legal || !j.position) return;
    add({company: j.company, ats: "remoteok", id: String(j.id), title: j.position, location: j.location || "Remote",
      posted: j.epoch || j.date, url: j.apply_url || j.url, text: (j.description || "") + " " + (j.tags || []).join(" "),
      salary: j.salary_min ? `USD ${j.salary_min}-${j.salary_max} year` : null, remote_flag: true, workplace: "remote",
      source: "Remote OK (remoteok.com)", source_url: j.url}); }),
  remotive: d => (d.jobs || []).forEach(j => add({company: j.company_name, ats: "remotive", id: String(j.id), title: j.title,
    location: j.candidate_required_location || "Anywhere", posted: j.publication_date, url: j.url,
    text: (j.description || "") + " " + (j.tags || []).join(" "), salary: j.salary || null, remote_flag: true,
    workplace: "remote", source: "Remotive (remotive.com)", source_url: j.url})),
};
const queue = CFG.boards.map(b => b.split("|"));
const worker = async () => { while (queue.length) { const [ats, slug, c0] = queue.shift(); const c = c0 || slug;
  const url = CFG.endpoints[ats].replace("{slug}", slug);
  try { const d = await get(url, ats === "personio"); N[ats](c, slug, d); }
  catch (e) { errors.push(`${c} (${ats}/${slug}): ${e.message}`); }
  await new Promise(r => setTimeout(r, CFG.delayMs)); } };
await Promise.all(Array.from({length: 6}, worker));
for (const [name, urls] of CFG.feeds) { for (const u of urls) {
  try { FEEDS[name](await get(u)); } catch (e) { errors.push(`${name}: ${e.message}`); } } }
window.__jf = {jobs: out, errors, counts, page: n => out.slice(n * 30, n * 30 + 30)};
return {boards: CFG.boards.length, feeds: CFG.feeds.map(f => f[0]), checked: counts, kept: out.length,
  pages: Math.ceil(out.length / 30), errors: errors.slice(0, 40),
  next: "Read window.__jf.page(0), page(1), ... and save them as one JSON list for poll_boards.py --import"};
})()
"""


def build(s: dict, companies: list, feeds: list, max_text: int = 900, delay_ms: int = 250) -> str:
    boards = []
    for c in companies:
        ats, slug = c.get("ats"), c.get("slug")
        if c.get("disabled") or ats not in pb.ENDPOINTS or not pb.SLUG_OK.match(str(slug or "")):
            continue
        name = c.get("name") or slug
        boards.append(f"{ats}|{slug}" + ("" if name == slug else f"|{name}"))
    from urllib.parse import quote
    feed_urls = []
    for f in feeds:
        if f not in pb.FEEDS or f == "himalayas":  # Himalayas blocks browser (cross-site) reads
            continue
        url = pb.FEEDS[f][0]
        qs = pb.feed_queries(s) if "{q}" in url else [""]
        feed_urls.append([f, [url.format(q=quote(q)) for q in (qs or [""])]])
    words = [p for p in pb.HARD_US + pb.OPEN]
    words += [rf"\b{__import__('re').escape(k)}\b" for k in s.get("strongKeywords", []) + s.get("stackKeywords", [])]
    words += [r"remote", r"hybrid", r"on-?site", r"office", r"locat", r"based in", r"countr", r"time ?zone",
              r"salary", r"compensation", r"\$|€|£|usd|eur|czk", r"years", r"visa", r"sponsor", r"contract",
              r"fluent|native|proficien"] + [r"german|french|dutch|spanish|czech|hebrew|polish"]
    cfg = {"require": s.get("titleRequireAny", []), "exclude": s.get("titleExclude", []),
           "maxAge": int(s.get("maxAgeDays", 14)), "relevant": "|".join(f"(?:{w})" for w in words),
           "maxText": max_text, "delayMs": delay_ms, "boards": boards, "feeds": feed_urls,
           "endpoints": {k: v.replace("{slug}", "{slug}") + ("&content=true" if k == "greenhouse" and "content=true" not in v
                                                                else "") for k, v in pb.ENDPOINTS.items()}}
    return JS.replace("__CFG__", json.dumps(cfg, separators=(",", ":"), ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None)
    ap.add_argument("--max-text", type=int, default=900, help="characters of condensed job text kept per job")
    a = ap.parse_args()
    data = data_dir(a.data)
    s = json.loads((data / "search.json").read_text())
    companies = pb.load_json(data / "companies.json", None) or pb.load_json(pb.ROOT / "config/companies.json", [])
    if isinstance(companies, dict):
        companies = companies.get("companies", [])
    feeds = s.get("feeds") if "feeds" in s else list(pb.FEEDS)
    print(build(s, companies, feeds, a.max_text))


if __name__ == "__main__":
    main()
