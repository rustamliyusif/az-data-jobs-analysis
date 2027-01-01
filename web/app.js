(() => {
  const D = JSON.parse(document.getElementById("data").textContent);
  const S = D.skills;
  const LANG = new Set(D.languages);
  const TECH = S.map((s, i) => i).filter(i => !LANG.has(S[i]));
  const LEVELS = ["Intern", "Junior / Mid", "Senior", "Lead / Head"];
  const FORMATS = ["Ofis", "Hibrid", "Remote"];
  const SOURCES = ["hellojob.az", "busy.az", "jobsearch.az", "smartjob.az"];
  const TABS = ["Bacarıqlar", "Vakansiyalar", "Junior", "Nə öyrənməli?", "Maaşlar", "Şirkətlər", "Trend"];
  const MATCH = 0.5;
  const UPDATED = new Date(D.updated + "T00:00:00");
  const DAY = 86400000;
  const V = D.vacancies.map(v => ({ ...v, ks: new Set(v.k), date: new Date(v.p + "T00:00:00") }));
  V.forEach(v => { v.age = Math.round((UPDATED - v.date) / DAY); v.isNew = v.age <= 2; });

  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const idx = name => S.indexOf(name);
  const pct = (n, d) => d ? Math.round(n / d * 100) : 0;
  const $ = id => document.getElementById(id);
  const fmtDate = d => `${String(d.getDate()).padStart(2, "0")}.${String(d.getMonth() + 1).padStart(2, "0")}.${d.getFullYear()}`;
  const money = v => v.sf == null ? "" : `${v.sf}${v.st && v.st !== v.sf ? "–" + v.st : ""} ₼`;
  const mid = v => v.sf == null ? null : (v.sf + (v.st ?? v.sf)) / 2;
  const median = a => { const s = [...a].sort((x, y) => x - y); const m = s.length >> 1; return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : null; };

  const demandAll = TECH.map(i => [i, V.filter(v => v.ks.has(i)).length]).sort((a, b) => b[1] - a[1]);
  const PICKABLE = demandAll.filter(d => d[1] > 0).slice(0, 24).map(d => S[d[0]]).concat(D.languages);

  const params = new URLSearchParams(location.search);
  const listParam = (key, allowed) => (params.get(key) || "").split(",").filter(x => allowed.includes(x));
  const roles = [...new Set(V.map(v => v.r))].sort();
  const state = {
    mine: listParam("bacariq", S).length ? listParam("bacariq", S) : ["SQL", "Python", "English"],
    role: roles.includes(params.get("rol")) ? params.get("rol") : "",
    levels: listParam("seviyye", LEVELS), formats: listParam("format", FORMATS), sources: listParam("menbe", SOURCES),
    noRu: params.get("rus") === "yox", noEn: params.get("ingilis") === "yox",
    tab: TABS.includes(params.get("tab")) ? params.get("tab") : "Bacarıqlar",
    query: "", companies: [], lastWeek: false, learnRole: "", company: params.get("sirket") || "",
  };
  if (state.company) state.tab = "Şirkətlər";

  function syncUrl() {
    const p = new URLSearchParams();
    if (state.mine.length) p.set("bacariq", state.mine.join(","));
    if (state.role) p.set("rol", state.role);
    if (state.levels.length) p.set("seviyye", state.levels.join(","));
    if (state.formats.length) p.set("format", state.formats.join(","));
    if (state.sources.length) p.set("menbe", state.sources.join(","));
    if (state.noRu) p.set("rus", "yox");
    if (state.noEn) p.set("ingilis", "yox");
    if (state.tab !== "Bacarıqlar") p.set("tab", state.tab);
    if (state.tab === "Şirkətlər" && state.company) p.set("sirket", state.company);
    const q = p.toString().replace(/%2C/g, ",");
    history.replaceState(null, "", q ? "?" + q : location.pathname);
  }

  function view() {
    return V.filter(v =>
      (!state.role || v.r === state.role) &&
      (!state.levels.length || state.levels.includes(v.l)) &&
      (!state.formats.length || state.formats.includes(v.f)) &&
      (!state.sources.length || v.s.some(s => state.sources.includes(s))) &&
      (!state.noRu || !v.ks.has(idx("Russian"))) &&
      (!state.noEn || !v.ks.has(idx("English"))));
  }

  const mineIdx = () => state.mine.map(idx).filter(i => i >= 0);
  function coverage(v, mine) { if (!v.k.length) return 0; let h = 0; for (const i of v.k) if (mine.includes(i)) h++; return h / v.k.length; }
  const ready = (pool, mine) => pool.filter(v => coverage(v, mine) >= MATCH).length;
  function bestNext(pool, mine) {
    const base = ready(pool, mine); let best = null, gain = 0;
    S.forEach((s, i) => {
      if (mine.includes(i) || !pool.some(v => v.ks.has(i))) return;
      const g = ready(pool, mine.concat(i)) - base;
      if (g > gain) { gain = g; best = s; }
    });
    return [best, gain];
  }
  function demand(pool, indices) {
    return indices.map(i => [S[i], pct(pool.filter(v => v.ks.has(i)).length, pool.length)]).filter(d => d[1] > 0).sort((a, b) => b[1] - a[1]);
  }
  const count = (pool, key) => Object.entries(pool.reduce((m, v) => (m[v[key]] = (m[v[key]] || 0) + 1, m), {})).sort((a, b) => b[1] - a[1]);

  function bars(items, { mine = [], suffix = "%", solid = false, max } = {}) {
    if (!items.length) return `<p class="note">Data yoxdur.</p>`;
    const top = max ?? Math.max(...items.map(d => d[1]));
    return `<div class="bars${solid ? " solid" : ""}">` + items.map(([name, value]) =>
      `<div class="bar${mine.includes(name) ? " mine" : ""}"><span class="name" title="${esc(name)}">${esc(name)}</span>` +
      `<span class="track"><span class="fill" style="width:${top ? value / top * 82 : 0}%"></span>` +
      `<span class="val" style="left:${top ? value / top * 82 : 0}%">${Number(value).toLocaleString("az")}${suffix}</span></span></div>`).join("") + `</div>`;
  }

  function jobTable(pool, { match = null } = {}) {
    if (!pool.length) return `<p class="note">Bu seçimə uyğun vakansiya yoxdur. Filtrləri dəyiş.</p>`;
    const head = match ? `<th>Uyğunluq</th><th>Çatışmayan</th>` : `<th>Rol</th><th>Təcrübə</th><th>Maaş</th><th>Format</th><th>Bacarıqlar</th>`;
    const rows = pool.slice(0, 400).map(v => {
      const title = `${v.isNew ? '<span class="new">YENİ</span>' : ""}<a href="${esc(v.u)}" target="_blank" rel="noopener nofollow">${esc(v.t)}</a>`;
      const date = `${fmtDate(v.date)}${v.age > 60 ? ` <span class="warn" title="${v.age} gündür açıqdır, köhnəlmiş ola bilər">⚠</span>` : ""}`;
      if (match) {
        const c = Math.round(coverage(v, match) * 100);
        const miss = v.k.filter(i => !match.includes(i)).map(i => S[i]).join(", ");
        return `<tr><td>${title}</td><td>${esc(v.c)}</td><td class="num"><span class="match"><i style="width:${c}%"></i></span>${c}%</td><td>${esc(miss)}</td></tr>`;
      }
      const skills = v.k.filter(i => !LANG.has(S[i])).map(i => S[i]).join(", ");
      return `<tr><td>${title}</td><td>${esc(v.c)}</td><td>${esc(v.r)}</td><td class="num">${v.x == null ? "—" : v.x + " il"}</td>` +
        `<td class="num">${money(v)}</td><td>${esc(v.f)}</td><td>${esc(skills)}</td><td class="num">${date}</td><td>${esc(v.s.join(", "))}</td></tr>`;
    }).join("");
    const extra = match ? "" : `<th class="num">Tarix</th><th>Mənbə</th>`;
    return `<div class="tablewrap"><table><thead><tr><th>Vəzifə</th><th>Şirkət</th>${head}${extra}</tr></thead><tbody>${rows}</tbody></table></div>`;
  }

  function renderPicker() {
    $("pills").innerHTML = PICKABLE.map(s => `<button type="button" class="pill" aria-pressed="${state.mine.includes(s)}" data-skill="${esc(s)}">${esc(s)}</button>`).join("");
  }

  function renderVerdict(pool) {
    const mine = mineIdx();
    if (!mine.length) { $("verdict").innerHTML = "Yuxarıdan ən azı bir bacarıq seç."; return; }
    const r = ready(pool, mine);
    const [skill, gain] = bestNext(pool, mine);
    $("verdict").innerHTML = `Bu bacarıqlarla <b>${r}</b> vakansiyanın tələblərinin ən azı yarısını qarşılayırsan.` +
      (skill ? ` Növbəti addım: <span class="next">${esc(skill)}</span> öyrənsən, bu say <b>${r + gain}</b> olur.` : "");
    const bot = D.bot ? `<a href="https://t.me/${esc(D.bot)}" target="_blank" rel="noopener">@${esc(D.bot)}</a>` : "Telegram botumuz";
    $("botline").innerHTML = `Hər səhər sənə uyğun yeni vakansiyaları Telegram-da almaq üçün ${bot}-a <code>/skills ${esc(state.mine.slice(0, 3).join(", ") || "SQL, Python")}</code> yaz.`;
  }

  function renderFacts(pool) {
    const d = demand(pool, TECH);
    const recent = pool.filter(v => v.age <= 7).length;
    const juniors = pool.filter(v => v.j);
    const interns = juniors.filter(v => /təcrübə proqram|intern|trainee/i.test(v.t)).length;
    $("facts").innerHTML = (d.length ? `<div class="fact"><b>${esc(d[0][0])}</b>ən çox istənən bacarıqdır: hər 100 vakansiyadan ${d[0][1]}-ində yazılıb.</div>` : "") +
      `<div class="fact"><b>${recent} yeni elan</b>son 7 gündə dərc olunub.</div>` +
      `<div class="fact"><b>${juniors.length} junior vakansiya</b>təcrübəsi az olanlar üçündür${interns ? `, ${interns}-i təcrübə proqramıdır` : ""}.</div>`;
  }

  function chipGroup(name, options, selected) {
    return `<div class="field"><span class="label">${name}</span><div class="pills">` +
      options.map(o => `<button type="button" class="pill" data-group="${name}" data-value="${esc(o)}" aria-pressed="${selected.includes(o)}">${esc(o)}</button>`).join("") + `</div></div>`;
  }
  function renderFilters() {
    $("filtergrid").innerHTML =
      `<div class="field"><label for="f-role">Rol</label><select id="f-role"><option value="">Hamısı</option>${roles.map(r => `<option${r === state.role ? " selected" : ""}>${esc(r)}</option>`).join("")}</select></div>` +
      chipGroup("Səviyyə", LEVELS, state.levels) + chipGroup("İş formatı", FORMATS, state.formats) + chipGroup("Mənbə", SOURCES, state.sources) +
      `<div class="field"><span class="label">Dil</span><label class="check"><input type="checkbox" id="f-noru"${state.noRu ? " checked" : ""}> Rus dili tələb olunmayanlar</label>` +
      `<label class="check"><input type="checkbox" id="f-noen"${state.noEn ? " checked" : ""}> İngilis dili tələb olunmayanlar</label></div>`;
    const n = (state.role ? 1 : 0) + state.levels.length + state.formats.length + state.sources.length + state.noRu + state.noEn;
    $("filtercount").textContent = n ? `(${n})` : "";
    if (n) $("filters").open = true;
  }

  const tabRenderers = {
    "Bacarıqlar": pool => {
      const d = demand(pool, TECH).slice(0, 20);
      const lang = D.languages.map(l => [l, pct(pool.filter(v => v.ks.has(idx(l))).length, pool.length)]);
      const topRoles = count(pool, "r").slice(0, 10).map(r => r[0]);
      const topSkills = d.slice(0, 12).map(x => x[0]);
      let heat = "";
      if (topRoles.length > 1 && topSkills.length) {
        const rows = topRoles.map(role => {
          const rp = pool.filter(v => v.r === role);
          const cells = topSkills.map(s => {
            const p = pct(rp.filter(v => v.ks.has(idx(s))).length, rp.length);
            return `<td style="background:color-mix(in srgb, var(--heat-1) ${p}%, var(--heat-0));color:${p > 55 ? "#fff" : "var(--ink)"}" title="${esc(role)} · ${esc(s)}: ${p}%">${p}</td>`;
          }).join("");
          return `<tr><td class="rowname">${esc(role)}</td>${cells}</tr>`;
        }).join("");
        heat = `<div class="heat"><h3>Hər rol nə istəyir?</h3><p class="note">Xanadakı rəqəm həmin rolun elanlarının neçə faizində bacarığın yazıldığını göstərir.</p>` +
          `<table><thead><tr><th></th>${topSkills.map(s => `<th>${esc(s)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table></div>`;
      }
      return `<p class="note">Rəngli zolaqlar sənin seçdiyin bacarıqlardır.</p><div class="grid2"><div><h3>Ən çox tələb olunan 20 bacarıq, vakansiyaların faizi ilə</h3>${bars(d, { mine: state.mine })}</div>` +
        `<div><h3>Dil tələbləri</h3>${bars(lang, { mine: state.mine, max: 100 })}</div></div>${heat}`;
    },
    "Vakansiyalar": pool => {
      const companies = count(pool, "c").map(c => c[0]).filter(Boolean).sort((a, b) => a.localeCompare(b, "az"));
      let found = pool;
      if (state.query) { const q = state.query.toLocaleLowerCase("az"); found = found.filter(v => (v.t + " " + v.c + " " + v.g + " " + v.k.map(i => S[i]).join(" ")).toLocaleLowerCase("az").includes(q)); }
      if (state.companies.length) found = found.filter(v => state.companies.includes(v.c));
      if (state.lastWeek) found = found.filter(v => v.age <= 7);
      return `<div class="toolbar"><div class="field"><label for="q">Axtar</label><input type="search" id="q" placeholder="Vəzifə, şirkət və ya bacarıq: Java, ABB, Power BI" value="${esc(state.query)}"></div>` +
        `<div class="field"><label for="co">Şirkət</label><select id="co"><option value="">Hamısı</option>${companies.map(c => `<option${state.companies.includes(c) ? " selected" : ""}>${esc(c)}</option>`).join("")}</select></div>` +
        `<label class="check"><input type="checkbox" id="lw"${state.lastWeek ? " checked" : ""}> Son 7 gün</label>` +
        `<button type="button" class="btn ghost" id="csv">CSV yüklə</button></div>` +
        `<p class="note">${found.length} vakansiya. YENİ: son 2 gündə dərc olunub. ⚠: 60 gündən çox açıqdır.</p><div id="results">${jobTable(found)}</div>`;
    },
    "Junior": pool => {
      const juniors = pool.filter(v => v.j);
      if (!juniors.length) return `<p class="note">Seçdiyin filtrlərdə junior vakansiya yoxdur.</p>`;
      return `<p class="note">Başlığında junior, təcrübəçi, intern, kiçik mütəxəssis yazılan və ya ən çox 1 il təcrübə istəyən vakansiyalar.</p>` +
        `<div class="grid12"><div><h3>Junior elanlarda bacarıqlar</h3>${bars(demand(juniors, TECH).slice(0, 10), { mine: state.mine })}</div><div>${jobTable(juniors)}</div></div>`;
    },
    "Nə öyrənməli?": pool => {
      const rc = count(pool, "r");
      const target = rc.some(r => r[0] === state.learnRole) ? state.learnRole : "";
      const sub = target ? pool.filter(v => v.r === target) : pool;
      const mine = mineIdx();
      const missing = demand(sub, S.map((s, i) => i).filter(i => !mine.includes(i))).slice(0, 10);
      const links = missing.filter(m => D.learn[m[0]]).map(m => `<li><a href="${esc(D.learn[m[0]])}" target="_blank" rel="noopener">${esc(m[0])}</a></li>`).join("");
      const sorted = [...sub].sort((a, b) => coverage(b, mine) - coverage(a, mine) || (a.x ?? 99) - (b.x ?? 99));
      return `<div class="field" style="max-width:420px"><label for="lr">Hansı rolda işləmək istəyirsən?</label><select id="lr"><option value="">Bütün rollar</option>` +
        rc.map(([r, n]) => `<option value="${esc(r)}"${r === target ? " selected" : ""}>${esc(r)} (${n} vakansiya)</option>`).join("") + `</select></div>` +
        `<p class="note" style="margin-top:12px">Seçdiyin bacarıqlarla bu roldakı ${sub.length} vakansiyadan ${ready(sub, mine)}-nə uyğunsan. Bacarıqları yuxarıdakı "Nə bilirsən?" hissəsindən dəyiş.</p>` +
        `<div class="grid12"><div><h3>Sənə çatışmayan bacarıqlar</h3>${missing.length ? bars(missing) : `<p class="note">Bu rol üçün tələb olunan bütün bacarıqları seçmisən.</p>`}` +
        (links ? `<h3 style="margin-top:22px">Haradan öyrənim? Pulsuz rəsmi resurslar:</h3><ul class="learnlist">${links}</ul>` : "") +
        `</div><div>${jobTable(sorted, { match: mine })}</div></div>`;
    },
    "Maaşlar": pool => {
      let survey;
      if (D.survey.length) {
        survey = `<div class="tablewrap" style="max-height:none"><table><thead><tr><th>Rol</th><th>Səviyyə</th><th class="num">Cavab</th><th class="num">Median</th><th class="num">25%</th><th class="num">75%</th></tr></thead><tbody>` +
          D.survey.map(r => `<tr><td>${esc(r.role)}</td><td>${esc(r.level)}</td><td class="num">${r.n}</td><td class="num">${Math.round(r.median)} ₼</td><td class="num">${Math.round(r.p25)} ₼</td><td class="num">${Math.round(r.p75)} ₼</td></tr>`).join("") + `</tbody></table></div>`;
      } else {
        survey = `<p class="note">Hələ kifayət qədər cavab yoxdur. Hər qrup üçün ən azı 5 cavab toplananda burada median maaşlar görünəcək. Sən də töhfə ver: ${D.bot ? `<a href="https://t.me/${esc(D.bot)}" target="_blank" rel="noopener">@${esc(D.bot)}</a>` : "Telegram botumuza"} <code>/maas Data Analyst, Junior, 1, 1200</code> yaz.</p>`;
      }
      const paid = pool.filter(v => v.sf != null);
      let posted = `<p class="note">Maaş yalnız ${paid.length} vakansiyada göstərilib (${pct(paid.length, pool.length)}%). Rəqəmlər bu elanlara əsaslanır və bütün bazarı təmsil etməyə bilər.</p>`;
      if (paid.length >= 3) {
        const byRole = Object.entries(paid.reduce((m, v) => ((m[v.r] = m[v.r] || []).push(mid(v)), m), {})).filter(([, a]) => a.length >= 2).map(([r, a]) => [r, Math.round(median(a))]).sort((a, b) => b[1] - a[1]);
        posted += `<div class="metrics"><div class="metric"><span>Median maaş</span><b>${Math.round(median(paid.map(mid))).toLocaleString("az")} ₼</b></div>` +
          `<div class="metric"><span>Ən aşağı</span><b>${Math.min(...paid.map(v => v.sf)).toLocaleString("az")} ₼</b></div>` +
          `<div class="metric"><span>Ən yuxarı</span><b>${Math.max(...paid.map(v => v.st ?? v.sf)).toLocaleString("az")} ₼</b></div></div>` +
          `<div class="grid2"><div>${byRole.length ? `<h3>Rol üzrə median maaş (ən azı 2 elan)</h3>${bars(byRole, { suffix: " ₼", solid: true })}` : ""}</div><div></div></div><div style="margin-top:24px">${jobTable([...paid].sort((a, b) => mid(b) - mid(a)))}</div>`;
      }
      return `<h3>İşçilərin anonim cavabları</h3>${survey}<h3 style="margin-top:30px">Elanlarda göstərilən maaşlar</h3>${posted}`;
    },
    "Şirkətlər": pool => {
      const cc = count(pool, "c").filter(c => c[0]);
      const selected = cc.some(c => c[0] === state.company) ? state.company : "";
      let profile = "";
      if (selected) {
        const jobs = pool.filter(v => v.c === selected);
        const slug = D.slugs.company[selected];
        profile = `<div class="metrics"><div class="metric"><span>Aktiv vakansiya</span><b>${jobs.length}</b></div><div class="metric"><span>Rollar</span><b>${new Set(jobs.map(v => v.r)).size}</b></div>` +
          `<div class="metric"><span>Maaşı açıqlayır</span><b>${pct(jobs.filter(v => v.sf != null).length, jobs.length)}%</b></div></div>` +
          `<div class="grid12"><div><h3>${esc(selected)} nə istəyir?</h3>${bars(demand(jobs, TECH).slice(0, 10), { mine: state.mine })}${slug ? `<p><a href="sirket/${slug}/">Şirkət səhifəsi</a></p>` : ""}</div><div>${jobTable(jobs)}</div></div><hr style="border:0;border-top:1px solid var(--line);margin:30px 0">`;
      }
      return `<div class="field" style="max-width:420px;margin-bottom:20px"><label for="cp">Şirkət profili</label><select id="cp"><option value="">Bütün şirkətlər</option>` +
        cc.map(([c, n]) => `<option value="${esc(c)}"${c === selected ? " selected" : ""}>${esc(c)} (${n} vakansiya)</option>`).join("") + `</select></div>${profile}` +
        `<div class="grid2"><div><h3>Ən çox işə götürən şirkətlər</h3>${bars(cc.slice(0, 15), { suffix: "", solid: true })}</div>` +
        `<div class="columns"><div><h3>Rollar</h3>${bars(count(pool, "r"), { suffix: "", solid: true })}</div>` +
        `<div><h3>Səviyyə</h3>${bars(LEVELS.map(l => [l, pool.filter(v => v.l === l).length]).filter(x => x[1]), { suffix: "", solid: true })}</div></div></div>`;
    },
    "Trend": () => {
      const w = D.weekly;
      const top = Math.max(1, ...w.map(x => x[1]));
      const note = D.snapshots < 7 ? `<p class="note">Trendlər üçün data hər gün yığılır. Bir neçə həftədən sonra burada bacarıqların necə dəyişdiyini görəcəksən.</p>` : "";
      if (w.length < 2) return note;
      return note + `<h3>Həftəlik dərc olunan vakansiyalar</h3><div class="trend">${w.map(([d, n]) => `<div style="height:${n / top * 100}%" title="${d}: ${n}"><span>${n}</span></div>`).join("")}</div>` +
        `<div class="trendaxis">${w.map(([d]) => `<span>${d.slice(8, 10)}.${d.slice(5, 7)}</span>`).join("")}</div>`;
    },
  };

  function renderTabs() {
    $("tabs").innerHTML = TABS.map(t => `<button type="button" role="tab" class="tab" aria-selected="${t === state.tab}" data-tab="${esc(t)}">${esc(t)}</button>`).join("");
  }
  function renderPanel(pool) { $("panel").innerHTML = tabRenderers[state.tab](pool); }

  function render({ panel = true } = {}) {
    const pool = view();
    renderPicker(); renderVerdict(pool); renderFacts(pool); renderTabs();
    if (panel) renderPanel(pool);
    syncUrl();
  }

  function csv(pool) {
    const rows = [["Vəzifə", "Şirkət", "Rol", "Səviyyə", "Təcrübə", "Maaş", "Format", "Bacarıqlar", "Tarix", "Mənbə", "Link"]]
      .concat(pool.map(v => [v.t, v.c, v.r, v.l, v.x ?? "", money(v), v.f, v.k.map(i => S[i]).join("; "), v.p, v.s.join("; "), v.u]));
    const text = "﻿" + rows.map(r => r.map(c => `"${String(c).replace(/"/g, '""')}"`).join(",")).join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" }));
    a.download = "az_it_vakansiyalar.csv"; a.click(); URL.revokeObjectURL(a.href);
  }

  document.addEventListener("click", e => {
    const pill = e.target.closest(".pill[data-skill]");
    if (pill) { const s = pill.dataset.skill; state.mine = state.mine.includes(s) ? state.mine.filter(x => x !== s) : state.mine.concat(s); render(); return; }
    const chip = e.target.closest(".pill[data-group]");
    if (chip) {
      const key = { "Səviyyə": "levels", "İş formatı": "formats", "Mənbə": "sources" }[chip.dataset.group];
      const v = chip.dataset.value;
      state[key] = state[key].includes(v) ? state[key].filter(x => x !== v) : state[key].concat(v);
      renderFilters(); render(); return;
    }
    const tab = e.target.closest(".tab");
    if (tab) { state.tab = tab.dataset.tab; render(); return; }
    if (e.target.id === "csv") {
      const pool = view(); const q = state.query.toLocaleLowerCase("az");
      csv(pool.filter(v => (!q || (v.t + " " + v.c + " " + v.g + " " + v.k.map(i => S[i]).join(" ")).toLocaleLowerCase("az").includes(q)) &&
        (!state.companies.length || state.companies.includes(v.c)) && (!state.lastWeek || v.age <= 7)));
    }
  });
  document.addEventListener("change", e => {
    const t = e.target;
    if (t.id === "f-role") { state.role = t.value; renderFilters(); render(); }
    else if (t.id === "f-noru") { state.noRu = t.checked; renderFilters(); render(); }
    else if (t.id === "f-noen") { state.noEn = t.checked; renderFilters(); render(); }
    else if (t.id === "co") { state.companies = t.value ? [t.value] : []; render(); }
    else if (t.id === "lw") { state.lastWeek = t.checked; render(); }
    else if (t.id === "lr") { state.learnRole = t.value; render(); }
    else if (t.id === "cp") { state.company = t.value; render(); }
  });
  let typing;
  document.addEventListener("input", e => {
    if (e.target.id !== "q") return;
    state.query = e.target.value;
    clearTimeout(typing);
    typing = setTimeout(() => {
      const el = $("q"); const pos = el.selectionStart;
      render();
      const again = $("q"); again.focus(); again.setSelectionRange(pos, pos);
    }, 200);
  });

  renderFilters();
  render();
})();
