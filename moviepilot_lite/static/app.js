/* MoviePilot-Lite Web 后台前端逻辑（状态页 / 设置页 / 分类策略页） */
(function () {
  "use strict";

  var DICT = {"genre": [["28", "动作"], ["12", "冒险"], ["16", "动画"], ["35", "喜剧"], ["80", "犯罪"], ["99", "纪录"], ["18", "剧情"], ["10751", "家庭"], ["14", "奇幻"], ["36", "历史"], ["27", "恐怖"], ["10402", "音乐"], ["9648", "悬疑"], ["10749", "爱情"], ["878", "科幻"], ["10770", "电视电影"], ["53", "惊悚"], ["10752", "战争"], ["37", "西部"]], "lang": [["af", "南非语"], ["ar", "阿拉伯语"], ["az", "阿塞拜疆语"], ["be", "比利时语"], ["bg", "保加利亚语"], ["ca", "加泰隆语"], ["cs", "捷克语"], ["cy", "威尔士语"], ["da", "丹麦语"], ["de", "德语"], ["dv", "第维埃语"], ["el", "希腊语"], ["en", "英语"], ["eo", "世界语"], ["es", "西班牙语"], ["et", "爱沙尼亚语"], ["eu", "巴士克语"], ["fa", "法斯语"], ["fi", "芬兰语"], ["fo", "法罗语"], ["fr", "法语"], ["gl", "加里西亚语"], ["gu", "古吉拉特语"], ["he", "希伯来语"], ["hi", "印地语"], ["hr", "克罗地亚语"], ["hu", "匈牙利语"], ["hy", "亚美尼亚语"], ["id", "印度尼西亚语"], ["is", "冰岛语"], ["it", "意大利语"], ["ja", "日语"], ["ka", "格鲁吉亚语"], ["kk", "哈萨克语"], ["kn", "卡纳拉语"], ["ko", "朝鲜语"], ["kok", "孔卡尼语"], ["ky", "吉尔吉斯语"], ["lt", "立陶宛语"], ["lv", "拉脱维亚语"], ["mi", "毛利语"], ["mk", "马其顿语"], ["mn", "蒙古语"], ["mr", "马拉地语"], ["ms", "马来语"], ["mt", "马耳他语"], ["nb", "挪威语(伯克梅尔)"], ["nl", "荷兰语"], ["ns", "北梭托语"], ["pa", "旁遮普语"], ["pl", "波兰语"], ["pt", "葡萄牙语"], ["qu", "克丘亚语"], ["ro", "罗马尼亚语"], ["ru", "俄语"], ["sa", "梵文"], ["se", "北萨摩斯语"], ["sk", "斯洛伐克语"], ["sl", "斯洛文尼亚语"], ["sq", "阿尔巴尼亚语"], ["sv", "瑞典语"], ["sw", "斯瓦希里语"], ["syr", "叙利亚语"], ["ta", "泰米尔语"], ["te", "泰卢固语"], ["th", "泰语"], ["tl", "塔加路语"], ["tn", "茨瓦纳语"], ["tr", "土耳其语"], ["ts", "宗加语"], ["tt", "鞑靼语"], ["uk", "乌克兰语"], ["ur", "乌都语"], ["uz", "乌兹别克语"], ["vi", "越南语"], ["xh", "班图语"], ["zh", "中文"], ["cn", "中文"], ["zu", "祖鲁语"]], "country": [["AR", "阿根廷"], ["AU", "澳大利亚"], ["BE", "比利时"], ["BR", "巴西"], ["CA", "加拿大"], ["CH", "瑞士"], ["CL", "智利"], ["CO", "哥伦比亚"], ["CZ", "捷克"], ["DE", "德国"], ["DK", "丹麦"], ["EG", "埃及"], ["ES", "西班牙"], ["FR", "法国"], ["GR", "希腊"], ["HK", "香港"], ["IL", "以色列"], ["IN", "印度"], ["IQ", "伊拉克"], ["IR", "伊朗"], ["IT", "意大利"], ["JP", "日本"], ["MM", "缅甸"], ["MO", "澳门"], ["MX", "墨西哥"], ["MY", "马来西亚"], ["NL", "荷兰"], ["NO", "挪威"], ["PH", "菲律宾"], ["PK", "巴基斯坦"], ["PL", "波兰"], ["RU", "俄罗斯"], ["SE", "瑞典"], ["SG", "新加坡"], ["TH", "泰国"], ["TR", "土耳其"], ["US", "美国"], ["VN", "越南"], ["CN", "中国 内地"], ["GB", "英国"], ["TW", "中国台湾"], ["NZ", "新西兰"], ["SA", "沙特阿拉伯"], ["LA", "老挝"], ["KP", "朝鲜 北朝鲜"], ["KR", "韩国 南朝鲜"], ["PT", "葡萄牙"], ["MN", "蒙古国 蒙古"]]};

  var ICON_PAUSE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/></svg>';
  var ICON_PLAY = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="6 4 20 12 6 20 6 4"/></svg>';
  var ICON_ALERT = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>';
  var ICON_TV = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="7" width="20" height="15" rx="2"/><polyline points="17 2 12 7 7 2"/></svg>';
  var ICON_FILM = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="2" width="20" height="20" rx="2.5"/><line x1="7" y1="2" x2="7" y2="22"/><line x1="17" y1="2" x2="17" y2="22"/><line x1="2" y1="12" x2="22" y2="12"/></svg>';
  var ICON_COPY = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>';
  var ICON_UP = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="18 15 12 9 6 15"/></svg>';
  var ICON_DOWN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>';
  var ICON_CHEV_L = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="15 18 9 12 15 6"/></svg>';
  var ICON_CHEV_R = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 18 15 12 9 6"/></svg>';
  var ICON_TRASH = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>';

  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function fmtUptime(sec) {
    sec = Math.max(0, Math.floor(sec || 0));
    if (sec < 60) return sec + " 秒";
    var m = Math.floor(sec / 60), h = Math.floor(m / 60), d = Math.floor(h / 24);
    if (d > 0) return d + " 天 " + (h % 24) + " 小时";
    if (h > 0) return h + " 小时 " + (m % 60) + " 分";
    return m + " 分钟";
  }
  function toast(msg, kind) {
    var host = $("toastStack");
    if (!host) { return; }
    var el = document.createElement("div");
    el.className = "toast " + (kind || "info");
    el.innerHTML = '<span class="toast-dot"></span><span>' + esc(msg) + "</span>";
    host.appendChild(el);
    setTimeout(function () {
      el.classList.add("out");
      setTimeout(function () { el.remove(); }, 300);
    }, 3200);
  }
  function copyText(text, okMsg) {
    function fallback() {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand("copy"); } catch (e) {}
      ta.remove();
      toast(okMsg || "已复制", "ok");
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { toast(okMsg || "已复制", "ok"); }, fallback);
    } else { fallback(); }
  }
  function jsonPost(url, payload) {
    return fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "application/json", "X-Requested-With": "fetch" },
      body: JSON.stringify(payload || {})
    }).then(function (r) { return r.json().then(function (j) { return { ok: r.ok, status: r.status, data: j }; }); });
  }
  function readJsonScript(id) {
    var el = $(id);
    if (!el) return null;
    try { return JSON.parse(el.textContent || "null"); } catch (e) { return null; }
  }

  /* =====================================================================
   *  主题 / 明暗
   * ===================================================================== */
  function currentTheme() { return document.documentElement.getAttribute("data-theme") || "dark"; }
  function applyTheme(t) {
    document.documentElement.setAttribute("data-theme", t);
    try { localStorage.setItem("mp_theme", t); } catch (e) {}
    var lbl = document.querySelector("#themeToggle .theme-label");
    if (lbl) lbl.textContent = t === "dark" ? "浅色主题" : "深色主题";
  }
  function toggleTheme() {
    applyTheme(currentTheme() === "dark" ? "light" : "dark");
  }

  /* =====================================================================
   *  重启弹窗
   * ===================================================================== */
  var restarting = false;
  function openRestartModal() {
    var m = $("restartModal");
    if (!m) return;
    m.classList.add("show");
    m.setAttribute("aria-hidden", "false");
    if (!restarting) {
      if ($("restartProgress")) $("restartProgress").hidden = true;
      if ($("restartModalFoot")) $("restartModalFoot").style.display = "";
    }
  }
  function closeRestartModal() {
    if (restarting) return;
    var m = $("restartModal");
    if (!m) return;
    m.classList.remove("show");
    m.setAttribute("aria-hidden", "true");
  }
  function openEnvModal() {
    var m = $("envModal");
    if (!m) return;
    m.classList.add("show");
    m.setAttribute("aria-hidden", "false");
  }
  function closeEnvModal() {
    var m = $("envModal");
    if (!m) return;
    m.classList.remove("show");
    m.setAttribute("aria-hidden", "true");
  }
  function doRestart() {
    if (restarting) return;
    restarting = true;
    if ($("restartModalFoot")) $("restartModalFoot").style.display = "none";
    if ($("restartProgress")) $("restartProgress").hidden = false;
    if ($("restartStage")) $("restartStage").textContent = "正在发送重启指令…";
    if ($("restartSub")) $("restartSub").textContent = "自动检测服务恢复状态中，请稍候";
    fetch("/restart", { method: "POST", headers: { "Accept": "application/json", "X-Requested-With": "fetch" } })
      .catch(function () { return null; })
      .then(function () {
        if ($("restartStage")) $("restartStage").textContent = "服务正在重启…";
        var started = Date.now();
        var downSeen = false;
        var timer = setInterval(function () {
          var elapsed = Date.now() - started;
          if (elapsed > 90000) {
            clearInterval(timer);
            if ($("restartStage")) $("restartStage").textContent = "服务未在预期时间内恢复";
            if ($("restartSub")) $("restartSub").textContent = "请检查容器状态：docker ps / docker logs moviepilot-lite";
            restarting = false;
            if ($("restartModalFoot")) $("restartModalFoot").style.display = "";
            return;
          }
          fetch("/healthz", { cache: "no-store" }).then(function (r) {
            if (!r.ok) throw new Error("down");
            if (!downSeen && elapsed < 1200) return; // 刚发指令时还在
            clearInterval(timer);
            if ($("restartStage")) $("restartStage").textContent = "服务已恢复，正在刷新页面…";
            setTimeout(function () { location.reload(); }, 500);
          }).catch(function () { downSeen = true; });
        }, 1000);
      });
  }

  /* =====================================================================
   *  状态页（概览与日志）
   * ===================================================================== */
  var dash = {
    data: null,
    paused: false,
    timer: null,
    histType: "",
    histQuery: "",
    logLvl: "",
    logQuery: ""
  };

  function renderWarn() {
    var host = $("configWarnHost");
    if (!host || !dash.data) return;
    var probs = dash.data.config_problems || [];
    if (!probs.length) { host.innerHTML = ""; return; }
    host.innerHTML =
      '<div class="alert-banner warn">' +
      '<span class="ico">' + ICON_ALERT + "</span>" +
      '<div class="alert-body"><strong>检测到 ' + probs.length + " 项配置待完善：</strong>" +
      "<ul>" + probs.map(function (p) { return "<li>" + esc(p) + "</li>"; }).join("") + "</ul></div>" +
      '<a href="/settings" class="btn btn-secondary btn-sm alert-action">前往设置</a>' +
      "</div>";
  }

  function renderKpis() {
    var d = dash.data; if (!d) return;
    var s = d.summary || {};
    var st = d.stats || {};
    if ($("kpiDirs")) $("kpiDirs").textContent = (s.monitor_count != null ? s.monitor_count : 0) + " / " + (s.dir_count != null ? s.dir_count : 0);
    if ($("kpiDirsSub")) $("kpiDirsSub").textContent = "轮询 " + (s.monitor_interval || 3) + "s · 稳定 " + (s.stable_seconds || 6) + "s · 运行 " + fmtUptime(d.uptime_seconds);
    if ($("kpiTotal")) $("kpiTotal").textContent = st.total != null ? st.total : 0;
    if ($("kpiTotalSub")) $("kpiTotalSub").textContent = "今日 +" + (st.today || 0) + " · 剧集 " + (st.tv || 0) + " / 电影 " + (st.movies || 0);
    var tmdbEl = $("kpiTmdb");
    if (tmdbEl) {
      tmdbEl.textContent = s.tmdb_configured ? "已就绪" : "待配置 Key";
      tmdbEl.className = "kpi-value sm " + (s.tmdb_configured ? "ok" : "warn");
    }
    if ($("kpiTmdbSub")) $("kpiTmdbSub").textContent = (s.tmdb_lang || "zh-CN") + " · " + (s.proxy_host ? "代理 " + s.proxy_host : "直连");
    var jfEl = $("kpiJf");
    if (jfEl) {
      jfEl.textContent = s.jellyfin_enabled ? "已启用" : "未启用";
      jfEl.className = "kpi-value sm " + (s.jellyfin_enabled ? "ok" : "muted");
    }
    if ($("kpiJfSub")) $("kpiJfSub").textContent = (s.jellyfin_host || "未配置地址") + (s.jellyfin_enabled ? " · 延迟 " + (s.jellyfin_refresh_delay || 5) + "s" : "");
    if ($("jfQuickRefresh")) $("jfQuickRefresh").hidden = !s.jellyfin_enabled;
  }

  function chipType(mt) {
    if (mt === "电影") return '<span class="chip chip-movie">' + ICON_FILM + "电影</span>";
    if (mt === "电视剧") return '<span class="chip chip-tv">' + ICON_TV + "电视剧</span>";
    return '<span class="chip">全部类型</span>';
  }

  function renderRoutes() {
    var host = $("routeList");
    if (!host || !dash.data) return;
    var dirs = dash.data.directories || [];
    if (!dirs.length) { host.innerHTML = '<div class="empty-hint">尚未配置目录路由，请前往「系统设置」添加。</div>'; return; }
    host.innerHTML = dirs.map(function (d, i) {
      var chips = chipType(d.media_type) + (d.media_category ? '<span class="chip chip-cat">' + esc(d.media_category) + "</span>" : '<span class="chip">全部类别</span>');
      var flags = "";
      if (d.monitor_type === "monitor") flags += '<span class="flag ok">监控中</span>';
      else flags += '<span class="flag muted">不监控</span>';
      flags += '<span class="flag">' + esc(d.overwrite_mode || "size") + "</span>";
      flags += '<span class="flag">' + (d.scraping ? "刮削" : "不刮削") + "</span>";
      return '<div class="route-item">' +
        '<span class="route-idx">#' + (i + 1) + "</span>" +
        '<div class="route-main"><div class="route-name">' + esc(d.name || "未命名规则") + "</div>" +
        '<div class="route-chips">' + chips + "</div></div>" +
        '<div class="route-path"><code class="mono">' + esc(d.download_path || "") + '</code><span class="route-arrow">→</span><code class="mono">' + esc(d.library_path || "") + "</code></div>" +
        '<div class="route-flags">' + flags + "</div></div>";
    }).join("");
  }

  var HIST_PAGE_SIZE = 10;

  function renderHistory() {
    var host = $("historyList");
    if (!host || !dash.data) return;
    var rows = dash.data.history || [];
    var q = (dash.histQuery || "").trim().toLowerCase();
    var t = dash.histType || "";
    var filtered = rows.filter(function (h) {
      if (t && (h.media_type || "") !== t) return false;
      if (q) {
        var hay = [h.title, h.category, h.src, h.dest, h.year, h.tmdb_id].join(" ").toLowerCase();
        if (hay.indexOf(q) < 0) return false;
      }
      return true;
    });
    var totalPages = Math.max(1, Math.ceil(filtered.length / HIST_PAGE_SIZE));
    var page = dash.histPage || 1;
    if (page > totalPages) page = totalPages;
    if (page < 1) page = 1;
    dash.histPage = page;
    if ($("historyCountHint")) {
      $("historyCountHint").textContent = "共 " + rows.length + " 条记录"
        + (filtered.length !== rows.length ? "，筛选出 " + filtered.length + " 条" : "")
        + (filtered.length ? " · 第 " + page + " / " + totalPages + " 页" : "");
    }
    var pager = $("historyPager");
    if (!filtered.length) {
      host.innerHTML = '<div class="empty-hint">' + (rows.length ? "没有匹配筛选条件的记录" : "暂无整理记录，向监控目录放入视频后将自动出现在这里") + "</div>";
      if (pager) pager.innerHTML = "";
      return;
    }
    var start = (page - 1) * HIST_PAGE_SIZE;
    var pageRows = filtered.slice(start, start + HIST_PAGE_SIZE);
    host.innerHTML = pageRows.map(function (h) {
      var mt = h.media_type || "";
      var icon = mt === "电影" ? ICON_FILM : ICON_TV;
      var title = esc(h.title || "") + (h.year ? ' <span class="hist-year">(' + esc(h.year) + ")</span>" : "");
      var chips = '<span class="chip chip-type ' + (mt === "电影" ? "movie" : "tv") + '">' + icon + esc(mt) + "</span>";
      if (h.category) chips += '<span class="chip chip-cat">' + esc(h.category) + "</span>";
      if (h.tmdb_id) chips += '<span class="chip chip-tmdb">TMDB #' + esc(h.tmdb_id) + "</span>";
      return '<div class="history-item">' +
        '<div class="history-ico">' + icon + "</div>" +
        '<div class="history-main">' +
        '<div class="history-head"><span class="history-title">' + title + "</span>" + chips +
        '<span class="history-time">' + esc(h.time || "") + "</span></div>" +
        '<div class="history-path"><span class="path-label">源</span><code class="mono">' + esc(h.src || "") + "</code></div>" +
        '<div class="history-path"><span class="path-label">至</span><code class="mono">' + esc(h.dest || "") + "</code></div>" +
        "</div>" +
        '<button type="button" class="icon-btn sm" title="复制目标路径" onclick="MP.copyHistoryDest(this)" data-path="' + esc(h.dest || "") + '">' + ICON_COPY + "</button>" +
        "</div>";
    }).join("");
    if (pager) {
      pager.innerHTML =
        '<button type="button" class="icon-btn sm" title="上一页" onclick="MP.historyPage(-1)"' + (page <= 1 ? " disabled" : "") + ">" + ICON_CHEV_L + "</button>" +
        '<span class="pager-info">' + page + " / " + totalPages + "</span>" +
        '<button type="button" class="icon-btn sm" title="下一页" onclick="MP.historyPage(1)"' + (page >= totalPages ? " disabled" : "") + ">" + ICON_CHEV_R + "</button>";
    }
  }

  function filteredLogs() {
    var rows = (dash.data && dash.data.logs) || [];
    var q = (dash.logQuery || "").trim().toLowerCase();
    var lvl = dash.logLvl || "";
    return rows.filter(function (l) {
      if (lvl && (l.level || "") !== lvl) return false;
      if (q) {
        var hay = ((l.ts || "") + " " + (l.level || "") + " " + (l.module || "") + " " + (l.msg || "")).toLowerCase();
        if (hay.indexOf(q) < 0) return false;
      }
      return true;
    });
  }

  function renderLogs() {
    var host = $("logConsole");
    if (!host || !dash.data) return;
    var rows = filteredLogs();
    if ($("logMetaHint")) {
      $("logMetaHint").textContent = "moviepilot_lite.log · 最近 " + rows.length + " 行";
    }
    if (!rows.length) {
      host.innerHTML = '<div class="empty-hint">暂无日志</div>';
      return;
    }
    host.innerHTML = rows.map(function (l) {
      var lvl = (l.level || "INF").toUpperCase();
      var cls = lvl === "ERR" || lvl === "CRT" ? "lvl-err" : lvl === "WRN" ? "lvl-wrn" : lvl === "DBG" ? "lvl-dbg" : "lvl-inf";
      return '<div class="log-line ' + cls + '">' +
        '<span class="log-ts">' + esc(l.ts || "") + "</span>" +
        '<span class="log-lvl">' + esc(lvl.slice(0, 3)) + "</span>" +
        '<span class="log-mod">[' + esc(l.module || "sys") + "]</span>" +
        '<span class="log-msg">' + esc(l.msg || "") + "</span></div>";
    }).join("");
  }

  function setPollingUi() {
    var pill = $("livePill");
    if (pill) pill.classList.toggle("paused", dash.paused);
    if ($("liveStatusText")) $("liveStatusText").textContent = dash.paused ? "实时监控已暂停" : "实时监控 · 5s";
    if ($("pausePollLabel")) $("pausePollLabel").textContent = dash.paused ? "继续" : "暂停";
    if ($("pausePollIco")) $("pausePollIco").innerHTML = dash.paused ? ICON_PLAY : ICON_PAUSE;
    if ($("pausePollBtn")) $("pausePollBtn").setAttribute("aria-pressed", dash.paused ? "true" : "false");
  }

  function renderDashboard() {
    renderWarn();
    renderKpis();
    renderRoutes();
    renderHistory();
    renderLogs();
  }

  function refreshDashboard(manual) {
    return fetch("/api/dashboard", { headers: { "Accept": "application/json", "X-Requested-With": "fetch" }, cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        dash.data = j;
        renderDashboard();
        if (manual) toast("已刷新数据", "ok");
      })
      .catch(function () {
        if (manual) toast("刷新失败：无法连接服务", "err");
      });
  }

  function togglePolling() {
    dash.paused = !dash.paused;
    setPollingUi();
  }

  function initStatusPage() {
    dash.data = readJsonScript("initialDashboardData");
    if (!dash.data) { dash.data = {}; }
    renderDashboard();
    setPollingUi();

    var hf = $("historyTypeFilter");
    if (hf) {
      hf.addEventListener("click", function (ev) {
        var b = ev.target.closest(".seg-btn");
        if (!b) return;
        Array.prototype.forEach.call(hf.querySelectorAll(".seg-btn"), function (x) { x.classList.remove("active"); });
        b.classList.add("active");
        dash.histType = b.getAttribute("data-type") || "";
        dash.histPage = 1;
        renderHistory();
      });
    }
    var lf = $("logLevelFilter");
    if (lf) {
      lf.addEventListener("click", function (ev) {
        var b = ev.target.closest(".seg-btn");
        if (!b) return;
        Array.prototype.forEach.call(lf.querySelectorAll(".seg-btn"), function (x) { x.classList.remove("active"); });
        b.classList.add("active");
        dash.logLvl = b.getAttribute("data-lvl") || "";
        renderLogs();
      });
    }
    var hs = $("historySearch");
    if (hs) hs.addEventListener("input", function () { dash.histQuery = hs.value; renderHistory(); });
    var ls = $("logSearch");
    if (ls) ls.addEventListener("input", function () { dash.logQuery = ls.value; renderLogs(); });

    dash.timer = setInterval(function () {
      if (!dash.paused) refreshDashboard(false);
    }, 5000);
  }

  function triggerJellyfinRefresh() {
    var btn = $("jfQuickRefresh");
    if (btn) btn.disabled = true;
    jsonPost("/api/trigger-refresh", {}).then(function (r) {
      if (r.data && r.data.ok) toast(r.data.message || "已触发 Jellyfin 媒体库扫描", "ok");
      else toast((r.data && (r.data.message || r.data.error)) || "刷新失败", "err");
    }).catch(function () { toast("刷新失败：网络异常", "err"); })
      .then(function () { if (btn) btn.disabled = false; });
  }

  function copyLogs() {
    var rows = filteredLogs();
    if (!rows.length) { toast("没有可复制的日志", "info"); return; }
    copyText(rows.map(function (l) { return l.raw || (l.raw === "" ? "" : (l.raw)); }).join("\n") || rows.map(function (l) { return l.raw; }).join("\n"), "已复制 " + rows.length + " 行日志");
  }

  /* =====================================================================
   *  设置页
   * ===================================================================== */
  var settingsDirty = false;

  function markDirty(on) {
    settingsDirty = on !== false;
    var dot = $("dirtyDot");
    if (dot) dot.classList.toggle("on", settingsDirty);
    if ($("savebarText")) {
      $("savebarText").textContent = settingsDirty ? "有未保存的更改 · 按 Ctrl+S 或点击保存，重启服务后生效" : "修改后按 Ctrl+S 或点击保存，重启服务后生效";
    }
  }

  /* ---------- 目录路由规则：列表展示 + 弹窗新增/修改 ---------- */
  var dirRules = [];
  var dirEditIdx = -1;

  function dirDefaults() {
    return { name: "", download_path: "", library_path: "", media_type: "", media_category: "",
             monitor_type: "monitor", monitor_mode: "fast", transfer_type: "move", overwrite_mode: "size",
             renaming: true, scraping: true, notify: true };
  }

  function dirChipType(mt) {
    if (mt === "电影") return '<span class="chip chip-movie">' + ICON_FILM + "电影</span>";
    if (mt === "电视剧") return '<span class="chip chip-tv">' + ICON_TV + "电视剧</span>";
    return '<span class="chip">全部类型</span>';
  }

  function renderDirList() {
    var host = $("dirList");
    if (!host) return;
    if (!dirRules.length) {
      host.innerHTML = '<div class="empty-hint">暂无路由规则，点右上角「添加规则」新增</div>';
      return;
    }
    host.innerHTML = dirRules.map(function (d, i) {
      var chips = dirChipType(d.media_type) + (d.media_category ? '<span class="chip chip-cat">' + esc(d.media_category) + "</span>" : '<span class="chip">全部类别</span>');
      var flags = (d.monitor_type === "monitor" ? '<span class="flag ok">监控中</span>' : '<span class="flag muted">不监控</span>')
        + '<span class="flag">' + esc(d.overwrite_mode || "size") + "</span>"
        + '<span class="flag">' + (d.scraping ? "刮削" : "不刮削") + "</span>";
      return '<div class="dir-item">' +
        '<span class="route-idx">#' + (i + 1) + "</span>" +
        '<div class="dir-item-main"><div class="dir-item-name">' + esc(d.name || "未命名规则") + "</div>" +
        '<div class="dir-item-chips">' + chips + "</div></div>" +
        '<div class="dir-item-path"><code class="mono">' + esc(d.download_path || "") + '</code><span class="route-arrow">→</span><code class="mono">' + esc(d.library_path || "") + "</code></div>" +
        '<div class="dir-item-flags">' + flags + "</div>" +
        '<div class="dir-item-actions">' +
        '<button type="button" class="btn btn-secondary btn-sm" onclick="MP.openDirModal(' + i + ')">编辑</button>' +
        '<button type="button" class="icon-btn sm" title="上移" onclick="MP.moveDirRow(' + i + ', -1)"' + (i === 0 ? " disabled" : "") + '>' + ICON_UP + "</button>" +
        '<button type="button" class="icon-btn sm" title="下移" onclick="MP.moveDirRow(' + i + ', 1)"' + (i === dirRules.length - 1 ? " disabled" : "") + '>' + ICON_DOWN + "</button>" +
        '<button type="button" class="icon-btn sm danger" title="删除" onclick="MP.delDirRow(' + i + ')">' + ICON_TRASH + "</button>" +
        "</div></div>";
    }).join("");
  }

  function syncDirFields() {
    var host = $("dirFields");
    if (!host) return;
    host.innerHTML = "";
    dirRules.forEach(function (d, i) {
      ["name", "download_path", "library_path", "media_type", "media_category", "monitor_type",
       "monitor_mode", "transfer_type", "overwrite_mode"].forEach(function (f) {
        var inp = document.createElement("input");
        inp.type = "hidden";
        inp.name = "dir_" + i + "_" + f;
        inp.value = d[f] == null ? "" : String(d[f]);
        host.appendChild(inp);
      });
      ["renaming", "scraping", "notify"].forEach(function (f) {
        if (d[f]) {
          var inp = document.createElement("input");
          inp.type = "hidden";
          inp.name = "dir_" + i + "_" + f;
          inp.value = "on";
          host.appendChild(inp);
        }
      });
    });
    if ($("dir_count")) $("dir_count").value = dirRules.length;
  }

  function openDirModal(idx) {
    var m = $("dirModal");
    if (!m) return;
    dirEditIdx = (typeof idx === "number" && idx >= 0) ? idx : -1;
    var d = dirEditIdx >= 0 ? dirRules[dirEditIdx] : dirDefaults();
    $("dirModalTitle").textContent = dirEditIdx >= 0 ? "编辑规则" : "添加规则";
    $("dm_name").value = d.name || "";
    $("dm_download_path").value = d.download_path || "";
    $("dm_library_path").value = d.library_path || "";
    $("dm_media_type").value = d.media_type || "";
    $("dm_media_category").value = d.media_category || "";
    $("dm_monitor_type").value = d.monitor_type === "" ? "" : (d.monitor_type || "monitor");
    $("dm_monitor_mode").value = d.monitor_mode || "fast";
    $("dm_transfer_type").value = d.transfer_type || "move";
    $("dm_overwrite_mode").value = d.overwrite_mode || "size";
    $("dm_renaming").checked = d.renaming !== false;
    $("dm_scraping").checked = d.scraping !== false;
    $("dm_notify").checked = d.notify !== false;
    refreshSelectLabels(m);
    var detail = m.querySelector("details.adv");
    if (detail) detail.open = false;
    m.classList.add("show");
    m.setAttribute("aria-hidden", "false");
  }

  function closeDirModal() {
    var m = $("dirModal");
    if (!m) return;
    m.classList.remove("show");
    m.setAttribute("aria-hidden", "true");
  }

  function saveDirModal() {
    var d = {
      name: $("dm_name").value.trim(),
      download_path: $("dm_download_path").value.trim(),
      library_path: $("dm_library_path").value.trim(),
      media_type: $("dm_media_type").value,
      media_category: $("dm_media_category").value,
      monitor_type: $("dm_monitor_type").value,
      monitor_mode: $("dm_monitor_mode").value.trim() || "fast",
      transfer_type: $("dm_transfer_type").value || "move",
      overwrite_mode: $("dm_overwrite_mode").value || "size",
      renaming: $("dm_renaming").checked,
      scraping: $("dm_scraping").checked,
      notify: $("dm_notify").checked
    };
    if (!d.download_path || !d.library_path) {
      toast("请填写监控目录和入库目录", "err");
      return;
    }
    if (!d.name) d.name = "未命名规则";
    if (dirEditIdx >= 0) dirRules[dirEditIdx] = d;
    else dirRules.push(d);
    closeDirModal();
    renderDirList();
    syncDirFields();
    markDirty(true);
    toast(dirEditIdx >= 0 ? "已更新规则" : "已添加规则", "ok");
  }

  function delDirRow(idx) {
    if (idx < 0 || idx >= dirRules.length) return;
    dirRules.splice(idx, 1);
    renderDirList();
    syncDirFields();
    markDirty(true);
  }

  function moveDirRow(idx, dir) {
    var j = idx + dir;
    if (j < 0 || j >= dirRules.length) return;
    var t = dirRules[idx];
    dirRules[idx] = dirRules[j];
    dirRules[j] = t;
    renderDirList();
    syncDirFields();
    markDirty(true);
  }

  function insertVar(inputId, text) {
    var ta = $(inputId);
    if (!ta) return;
    var start = ta.selectionStart || 0, end = ta.selectionEnd || 0;
    ta.value = ta.value.slice(0, start) + text + ta.value.slice(end);
    ta.selectionStart = ta.selectionEnd = start + text.length;
    ta.focus();
    ta.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function togglePw(btn) {
    var wrap = btn.closest(".pw-wrap");
    var inp = wrap ? wrap.querySelector("input") : btn.parentNode.querySelector("input");
    if (!inp) return;
    var show = inp.type === "password";
    inp.type = show ? "text" : "password";
    btn.classList.toggle("on", show);
    btn.setAttribute("title", show ? "隐藏" : "显示");
  }

  function formValues() {
    var form = $("settingsForm");
    var fd = new FormData(form);
    var out = {};
    fd.forEach(function (v, k) { out[k] = v; });
    return out;
  }

  var previewTimer = null;

  function updateTemplatePreview(kind) {
    var ta = $("f_" + kind + "_rename_format");
    var out = $("preview_" + kind);
    if (!ta || !out) return;
    jsonPost("/api/preview-template", { template: ta.value, kind: kind }).then(function (r) {
      if (r.data && r.data.ok) {
        out.textContent = r.data.rendered || "(空)";
        out.classList.remove("err");
      } else {
        out.textContent = "模板错误：" + ((r.data && r.data.error) || "无法渲染");
        out.classList.add("err");
      }
    }).catch(function () { out.textContent = "预览失败"; });
  }

  function showSettingsErrors(errors) {
    var host = $("settingsAlertHost");
    if (!host) return;
    host.innerHTML = '<div class="alert-banner err"><span class="ico">' + ICON_ALERT + '</span><div><strong>保存失败：</strong><ul>' +
      (errors || []).map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul></div></div>";
    host.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function submitSettings() {
    syncDirFields();
    var form = $("settingsForm");
    if (!form) return;
    var body = new URLSearchParams();
    var fd = new FormData(form);
    fd.forEach(function (v, k) { body.append(k, v); });
    var btn = $("saveSettingsBtn");
    if (btn) btn.disabled = true;
    fetch("/settings", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json", "X-Requested-With": "fetch" },
      body: body.toString()
    }).then(function (r) {
      return r.json().then(function (j) { return { ok: r.ok, data: j }; });
    }).then(function (res) {
      if (btn) btn.disabled = false;
      if (res.data && res.data.ok) {
        markDirty(false);
        toast(res.data.message || "设置已保存，重启服务后生效", "ok");
        openRestartModal();
      } else {
        showSettingsErrors((res.data && res.data.errors) || ["保存失败"]);
        toast("保存失败，请检查表单", "err");
      }
    }).catch(function () {
      if (btn) btn.disabled = false;
      showSettingsErrors(["保存失败：无法连接服务"]);
    });
  }

  function onSettingsSubmit(ev) {
    if (ev) ev.preventDefault();
    submitSettings();
    return false;
  }

  function setBadge(el, ok, text) {
    if (!el) return;
    el.textContent = text;
    el.className = "test-badge " + (ok ? "ok" : "err");
  }

  function testConnection(target, btn) {
    var payload = { target: target || "all" };
    var m = {
      tmdb_api_key: "f_tmdb_api_key", tmdb_lang: "f_tmdb_lang", tmdb_api_domain: "f_tmdb_api_domain",
      tmdb_image_domain: "f_tmdb_image_domain", proxy_host: "f_proxy_host",
      jellyfin_host: "f_jellyfin_host", jellyfin_apikey: "f_jellyfin_apikey"
    };
    Object.keys(m).forEach(function (k) { var el = $(m[k]); if (el) payload[k] = el.value; });
    if (btn) btn.disabled = true;
    if ((target === "all" || target === "tmdb") && $("tmdbTestResult")) { $("tmdbTestResult").textContent = "测试中…"; $("tmdbTestResult").className = "test-badge"; }
    if ((target === "all" || target === "jellyfin") && $("jfTestResult")) { $("jfTestResult").textContent = "测试中…"; $("jfTestResult").className = "test-badge"; }
    jsonPost("/api/test", payload).then(function (r) {
      if (btn) btn.disabled = false;
      var d = r.data || {};
      if (d.tmdb) {
        setBadge($("tmdbTestResult"), d.tmdb.ok, (d.tmdb.ok ? "✓ " : "✗ ") + d.tmdb.message + (d.tmdb.ms ? " · " + d.tmdb.ms + "ms" : ""));
      }
      if (d.jellyfin) {
        setBadge($("jfTestResult"), d.jellyfin.ok, (d.jellyfin.ok ? "✓ " : "✗ ") + d.jellyfin.message + (d.jellyfin.ms ? " · " + d.jellyfin.ms + "ms" : ""));
      }
      var parts = [];
      if (d.tmdb) parts.push("TMDB " + (d.tmdb.ok ? "正常" : "失败"));
      if (d.jellyfin) parts.push("Jellyfin " + (d.jellyfin.ok ? "正常" : "失败"));
      var allOk = (!d.tmdb || d.tmdb.ok) && (!d.jellyfin || d.jellyfin.ok);
      toast(parts.join(" · ") || "检测完成", allOk ? "ok" : "err");
    }).catch(function () {
      if (btn) btn.disabled = false;
      toast("检测失败：无法连接服务", "err");
    });
  }

  /* ---------- 自定义下拉（替换系统原生 select 弹层，统一深色样式） ---------- */
  var CHEV = '<svg class="chev" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>';
  function closeSelects(except) {
    Array.prototype.forEach.call(document.querySelectorAll(".mp-select.open"), function (w) {
      if (w !== except) w.classList.remove("open");
    });
  }
  function enhanceSelects(root) {
    if (!root) return;
    Array.prototype.forEach.call(root.querySelectorAll("select:not([data-mp-enhanced])"), function (sel) {
      if (sel.multiple) return;
      sel.setAttribute("data-mp-enhanced", "1");
      var wrap = document.createElement("div");
      wrap.className = "mp-select";
      sel.parentNode.insertBefore(wrap, sel);
      wrap.appendChild(sel);
      sel.classList.add("mp-native");
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "mp-select-btn";
      btn.innerHTML = '<span class="mp-select-label"></span>' + CHEV;
      var menu = document.createElement("div");
      menu.className = "mp-select-menu";
      function syncLabel() {
        var o = sel.options[sel.selectedIndex];
        btn.querySelector(".mp-select-label").textContent = o ? o.textContent : "";
      }
      function renderMenu() {
        menu.innerHTML = "";
        Array.prototype.forEach.call(sel.options, function (o) {
          var it = document.createElement("div");
          it.className = "mp-select-option" + (o.selected ? " selected" : "");
          it.textContent = o.textContent;
          it.addEventListener("click", function (ev) {
            ev.stopPropagation();
            sel.value = o.value;
            syncLabel();
            renderMenu();
            wrap.classList.remove("open");
            sel.dispatchEvent(new Event("change", { bubbles: true }));
          });
          menu.appendChild(it);
        });
      }
      btn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        var willOpen = !wrap.classList.contains("open");
        closeSelects(wrap);
        if (willOpen) { wrap.classList.add("open"); renderMenu(); }
        else wrap.classList.remove("open");
      });
      wrap.appendChild(btn);
      wrap.appendChild(menu);
      syncLabel();
      renderMenu();
    });
  }
  document.addEventListener("click", function () { closeSelects(null); });

  function refreshSelectLabels(root) {
    Array.prototype.forEach.call((root || document).querySelectorAll(".mp-select"), function (wrap) {
      var sel = wrap.querySelector("select");
      var lab = wrap.querySelector(".mp-select-label");
      if (sel && lab) {
        var o = sel.options[sel.selectedIndex];
        lab.textContent = o ? o.textContent : "";
      }
    });
  }

  function initSettingsPage() {
    var form = $("settingsForm");
    if (!form) return;
    var initDirs = readJsonScript("initialDirsData") || [];
    dirRules = initDirs.map(function (d) {
      var x = dirDefaults();
      Object.keys(x).forEach(function (k) { if (d[k] !== undefined && d[k] !== null) x[k] = d[k]; });
      return x;
    });
    renderDirList();
    syncDirFields();
    enhanceSelects(form);
    var dm = $("dirModal");
    if (dm) enhanceSelects(dm);
    form.addEventListener("input", function (ev) {
      if (ev.target && ev.target.id === "categoryEditor") return;
      markDirty(true);
      var id = ev.target && ev.target.id;
      if (id === "f_movie_rename_format" || id === "f_tv_rename_format") {
        var kind = id.indexOf("movie") >= 0 ? "movie" : "tv";
        clearTimeout(previewTimer);
        previewTimer = setTimeout(function () { updateTemplatePreview(kind); }, 250);
      }
    });
    form.addEventListener("change", function () { markDirty(true); });

    // 锚点导航
    var tabs = document.querySelectorAll(".anchor-tab");
    tabs.forEach(function (a) {
      a.addEventListener("click", function () {
        tabs.forEach(function (x) { x.classList.remove("active"); });
        a.classList.add("active");
      });
    });
    var sections = ["sec-tmdb", "sec-dirs", "sec-rename", "sec-jellyfin", "sec-web"];
    if ("IntersectionObserver" in window) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (!e.isIntersecting) return;
          var id = e.target.id;
          tabs.forEach(function (a) {
            a.classList.toggle("active", a.getAttribute("href") === "#" + id);
          });
        });
      }, { rootMargin: "-20% 0px -70% 0px" });
      sections.forEach(function (id) { var el = $(id); if (el) io.observe(el); });
    }
    // 初始模板预览
    updateTemplatePreview("movie");
    updateTemplatePreview("tv");
    // 支持锚点直达
    if (location.hash) {
      var target = document.querySelector(location.hash);
      if (target) target.scrollIntoView({ block: "start" });
    }
  }

  /* =====================================================================
   *  分类策略页
   * ===================================================================== */
  var cat = { parsed: null, validateTimer: null, yamlOk: true, dictKind: "genre", dirty: false };

  function renderCatChains(parsed) {
    parsed = parsed || cat.parsed || { movie: [], tv: [] };
    function chain(items) {
      if (!items || !items.length) return '<div class="empty-hint">暂无分类规则</div>';
      return items.map(function (it, i) {
        var rules = (it.rules || []).map(function (r) {
          return '<span class="rule-chip"><span class="rule-k">' + esc(r.key) + '</span><span class="rule-eq">=</span><code>' + esc(r.val) + "</code></span>";
        }).join("");
        if (!rules) rules = '<span class="rule-chip fallback">兜底分类（无附加条件）</span>';
        return '<div class="cat-item">' +
          '<span class="cat-idx">' + (i + 1 < 10 ? "0" : "") + (i + 1) + "</span>" +
          '<div class="cat-body"><div class="cat-name">' + esc(it.name) + "</div>" +
          '<div class="cat-rules">' + rules + "</div></div></div>";
      }).join("");
    }
    if ($("catChainMovie")) $("catChainMovie").innerHTML = chain(parsed.movie);
    if ($("catChainTv")) $("catChainTv").innerHTML = chain(parsed.tv);
  }

  function setYamlStatus(ok, text) {
    cat.yamlOk = ok;
    var el = $("yamlStatus");
    if (!el) return;
    el.className = "yaml-status " + (ok ? "ok" : "err");
    el.textContent = text;
  }

  function syncEditorMeta() {
    var ta = $("categoryEditor");
    if (!ta) return;
    var lines = ta.value.split("\n");
    if ($("editorMeta")) $("editorMeta").textContent = lines.length + " 行 · " + ta.value.length + " 字符";
    var gutter = $("lineGutter");
    if (gutter) {
      var nums = [];
      for (var i = 1; i <= lines.length; i++) nums.push(i);
      gutter.textContent = nums.join("\n");
    }
  }

  function validateCategory(showToast) {
    var ta = $("categoryEditor");
    if (!ta) return;
    jsonPost("/api/validate-category", { content: ta.value }).then(function (r) {
      if (r.data && r.data.ok) {
        setYamlStatus(true, "YAML 格式正常");
        cat.parsed = r.data.parsed;
        renderCatChains(cat.parsed);
        if (showToast) toast("YAML 校验通过", "ok");
      } else {
        setYamlStatus(false, (r.data && r.data.error) || "YAML 语法错误");
        if (showToast) toast((r.data && r.data.error) || "YAML 语法错误", "err");
      }
    }).catch(function () {
      setYamlStatus(false, "校验请求失败");
    });
  }

  function submitCategory() {
    var ta = $("categoryEditor");
    if (!ta) return;
    var body = new URLSearchParams();
    body.append("content", ta.value);
    var btn = $("saveCategoryBtn");
    if (btn) btn.disabled = true;
    fetch("/category", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json", "X-Requested-With": "fetch" },
      body: body.toString()
    }).then(function (r) {
      return r.json().then(function (j) { return { ok: r.ok, data: j }; });
    }).then(function (res) {
      if (btn) btn.disabled = false;
      if (res.data && res.data.ok) {
        cat.dirty = false;
        toast(res.data.message || "分类策略已保存，重启服务后生效", "ok");
        if (res.data.parsed) { cat.parsed = res.data.parsed; renderCatChains(cat.parsed); }
        openRestartModal();
      } else {
        var host = $("catAlertHost");
        if (host) host.innerHTML = '<div class="alert-banner err"><span class="ico">' + ICON_ALERT + "</span><span>" + esc((res.data && res.data.error) || "保存失败") + "</span></div>";
        toast((res.data && res.data.error) || "保存失败", "err");
      }
    }).catch(function () {
      if (btn) btn.disabled = false;
      toast("保存失败：无法连接服务", "err");
    });
  }

  function onCategorySubmit(ev) {
    if (ev) ev.preventDefault();
    submitCategory();
    return false;
  }

  function renderDict() {
    var host = $("dictList");
    if (!host) return;
    var rows = DICT[cat.dictKind] || [];
    var q = (($("dictSearch") && $("dictSearch").value) || "").trim().toLowerCase();
    var list = rows.filter(function (r) {
      if (!q) return true;
      return String(r[0]).toLowerCase().indexOf(q) >= 0 || String(r[1]).toLowerCase().indexOf(q) >= 0;
    });
    if (!list.length) { host.innerHTML = '<div class="empty-hint">没有匹配的字典项</div>'; return; }
    host.innerHTML = list.map(function (r) {
      return '<button type="button" class="dict-item" data-code="' + esc(r[0]) + '" title="点击复制编码">' +
        '<code class="dict-code">' + esc(r[0]) + '</code><span class="dict-name">' + esc(r[1]) + "</span></button>";
    }).join("");
  }

  function copyDict(code) {
    copyText(String(code), "已复制编码：" + code);
  }

  function initCategoryPage() {
    cat.parsed = readJsonScript("initialCategoryData") || { movie: [], tv: [] };
    renderCatChains(cat.parsed);
    syncEditorMeta();
    renderDict();

    var ta = $("categoryEditor");
    if (ta) {
      ta.addEventListener("input", function () {
        cat.dirty = true;
        syncEditorMeta();
        clearTimeout(cat.validateTimer);
        cat.validateTimer = setTimeout(function () { validateCategory(false); }, 450);
      });
      ta.addEventListener("scroll", function () {
        var g = $("lineGutter");
        if (g) g.scrollTop = ta.scrollTop;
      });
      ta.addEventListener("keydown", function (ev) {
        if (ev.key === "Tab") {
          ev.preventDefault();
          var s = ta.selectionStart, e = ta.selectionEnd;
          ta.value = ta.value.slice(0, s) + "  " + ta.value.slice(e);
          ta.selectionStart = ta.selectionEnd = s + 2;
          ta.dispatchEvent(new Event("input", { bubbles: true }));
        }
      });
    }
    var tabs = $("dictTabs");
    if (tabs) {
      tabs.addEventListener("click", function (ev) {
        var b = ev.target.closest(".seg-btn");
        if (!b) return;
        Array.prototype.forEach.call(tabs.querySelectorAll(".seg-btn"), function (x) { x.classList.remove("active"); });
        b.classList.add("active");
        cat.dictKind = b.getAttribute("data-dict") || "genre";
        renderDict();
      });
    }
    var dl = $("dictList");
    if (dl) {
      dl.addEventListener("click", function (ev) {
        var b = ev.target.closest(".dict-item");
        if (b) copyDict(b.getAttribute("data-code"));
      });
    }
    var dt = $("dictTabs");
    void dt;
  }

  /* =====================================================================
   *  全局
   * ===================================================================== */
  function initGlobal() {
    applyTheme(currentTheme());

    var theme = $("themeToggle");
    if (theme) theme.addEventListener("click", toggleTheme);

    var rt = $("restartTrigger");
    if (rt) rt.addEventListener("click", openRestartModal);

    var modal = $("restartModal");
    if (modal) {
      modal.addEventListener("click", function (ev) {
        if (ev.target === modal) closeRestartModal();
      });
    }
    var envModal = $("envModal");
    if (envModal) {
      envModal.addEventListener("click", function (ev) {
        if (ev.target === envModal) closeEnvModal();
      });
    }
    var dirModalEl = $("dirModal");
    if (dirModalEl) {
      dirModalEl.addEventListener("click", function (ev) {
        if (ev.target === dirModalEl) closeDirModal();
      });
    }
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") {
        closeRestartModal();
        closeEnvModal();
        closeDirModal();
        closeSelects(null);
      }
      if ((ev.ctrlKey || ev.metaKey) && (ev.key === "s" || ev.key === "S")) {
        var page = document.body.getAttribute("data-page");
        if (page === "settings") { ev.preventDefault(); submitSettings(); }
        else if (page === "category") { ev.preventDefault(); submitCategory(); }
      }
    });
    window.addEventListener("beforeunload", function (ev) {
      var page = document.body.getAttribute("data-page");
      var dirty = (page === "settings" && settingsDirty) || (page === "category" && cat.dirty);
      if (dirty) {
        ev.preventDefault();
        ev.returnValue = "";
      }
    });
  }

  function init() {
    initGlobal();
    var page = document.body.getAttribute("data-page");
    if (page === "status") initStatusPage();
    else if (page === "settings") initSettingsPage();
    else if (page === "category") initCategoryPage();
  }

  window.MP = {
    // 全局
    toggleTheme: toggleTheme,
    openRestartModal: openRestartModal,
    closeRestartModal: closeRestartModal,
    openEnvModal: openEnvModal,
    closeEnvModal: closeEnvModal,
    doRestart: doRestart,
    togglePw: togglePw,
    copyHistoryDest: function (btn) { copyText(btn.getAttribute("data-path") || "", "已复制目标路径"); },
    // 状态页
    togglePolling: togglePolling,
    refreshDashboard: refreshDashboard,
    filterHistory: function () { var el = $("historySearch"); dash.histQuery = el ? el.value : ""; dash.histPage = 1; renderHistory(); },
    historyPage: function (delta) { dash.histPage = (dash.histPage || 1) + delta; renderHistory(); },
    renderLogs: function () { var el = $("logSearch"); dash.logQuery = el ? el.value : ""; renderLogs(); },
    copyLogs: copyLogs,
    triggerJellyfinRefresh: triggerJellyfinRefresh,
    // 设置页
    openDirModal: openDirModal,
    closeDirModal: closeDirModal,
    saveDirModal: saveDirModal,
    delDirRow: delDirRow,
    moveDirRow: moveDirRow,
    insertVar: insertVar,
    testConnection: testConnection,
    submitSettings: submitSettings,
    onSettingsSubmit: onSettingsSubmit,
    // 分类策略页
    validateCategory: validateCategory,
    submitCategory: submitCategory,
    onCategorySubmit: onCategorySubmit,
    renderDict: renderDict,
    copyDict: copyDict
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
