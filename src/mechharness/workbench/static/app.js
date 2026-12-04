"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const content = $("content"), search = $("search"), notice = $("notice");
  const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[ch]);
  const icon = body => '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">' + body + "</svg>";
  const PAGES = {
    demos: {title: "Demo", icon: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9"/>'},
    observe: {title: "观测", icon: '<path d="M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12s-3.5 6.5-9.5 6.5S2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>'},
    tasks: {title: "任务", hint: "搜索任务、模型或项目",
      icon: '<rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M7.5 10l3 2.5-3 2.5M13 15h4"/>'},
    library: {title: "素材库", hint: "搜索名称、用途或关键词",
      icon: '<path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"/>'},
    lessons: {title: "经验", hint: "搜索规则、证据或项目",
      icon: '<path d="M9 18h6M10 21h4M8.5 14.5a6 6 0 1 1 7 0c-.6.6-1 1.3-1 2h-5c0-.7-.4-1.4-1-2z"/>'},
    proposals: {title: "提案", hint: "搜索提案或文档",
      icon: '<path d="M7 3.5h7l4 4V20a.5.5 0 0 1-.5.5h-10A.5.5 0 0 1 7 20z"/><path d="M14 3.5v4h4M9.5 12h6M9.5 15.5h6"/>'},
    document: {title: "文档", hidden: true}, bare: {title: "", hidden: true}
  };
  // One drawing per use tag. Meanings are the ones in methods/mechanism-library/README.md.
  const USES = {
    "收纳": ["把零件收入现有壳体或收拢在本体旁", '<path d="M8 17v15h24V17"/><path class="hot" d="M20 5v17m-5-5l5 5 5-5"/>'],
    "翻折": ["绕固定轴展开、折起或翻面", '<path d="M6 30h20"/><circle cx="28" cy="30" r="2"/><path class="hot" d="M28 28V9"/><path d="M11 30a17 17 0 0 1 17-17" stroke-dasharray="2.5 3"/>'],
    "滑动遮盖": ["用直线位移遮住或露出另一区域", '<rect x="5" y="17" width="30" height="12" rx="2"/><rect class="hot" x="17" y="13" width="14" height="20" rx="2"/><path class="hot" d="M7 8h11m-3-3l3 3-3 3"/>'],
    "关节换位": ["切换关节中心的位置", '<circle cx="11" cy="27" r="4.5" stroke-dasharray="2 2.5"/><circle class="hot" cx="29" cy="13" r="4.5"/><path d="M15 23.5l9-6.5"/><path d="M19.5 16l4.5 1-1 4.5"/>'],
    "单向限位": ["允许向一侧弯曲并约束反向运动", '<path d="M10 30h24"/><circle cx="10" cy="30" r="2"/><path class="hot" d="M11.5 28.5L27 13"/><path d="M32 30a22 22 0 0 0-5-13" stroke-dasharray="2.5 3"/><path d="M10 27V7M6 9l4 3M6 15l4 3"/>'],
    "可拆": ["在设计的装配路径上移除并装回零件", '<path d="M9 31h22v-9H9z"/><path class="hot" d="M14 15h12V8H14z"/><path d="M20 22v-5m-2.5 2.2L20 16.7l2.5 2.5" />'],
    "两轴关节": ["提供两条独立转轴", '<path d="M20 5v30M5 20h30"/><path class="hot" d="M14 9.5a6 2.6 0 1 0 12 0"/><path class="hot" d="M30.5 14a2.6 6 0 1 0 0 12"/>'],
    "末端切换": ["在不同用途的末端形态之间切换", '<path d="M5 20h13"/><circle cx="20" cy="20" r="2"/><rect class="hot" x="25" y="6" width="10" height="10" rx="2"/><rect x="25" y="24" width="10" height="10" rx="5" stroke-dasharray="2 2.5"/><path d="M21.5 18.5l3.5-4M21.5 21.5l3.5 4"/>'],
    "直线导向": ["约束零件沿一条线移动", '<path d="M4 27h32M4 13h32"/><rect class="hot" x="14" y="15" width="12" height="10" rx="1.5"/><path d="M7 20h4m-2-2l-2 2 2 2M33 20h-4m2-2l2 2-2 2"/>'],
    "同步联动": ["把多个运动坐标按几何或传动关系耦合", '<circle cx="12" cy="25" r="6"/><circle cx="28" cy="15" r="6"/><path class="hot" d="M9 19.8l16-10M15 30.2l16-10"/>'],
    "轴向止脱": ["阻止零件沿装配轴退出", '<path d="M4 16.5h26v7H4z"/><path class="hot" d="M26 10v20M23 10h6M23 30h6"/><path d="M33 20h4m-2-2l2 2-2 2"/>'],
    "轴向旋转": ["使零件绕自身纵轴转动", '<path d="M4 20h32"/><rect x="21" y="14" width="11" height="12" rx="1.5"/><path class="hot" d="M13 11a4 9 0 1 0 0 18"/><path class="hot" d="M10.5 12l2.6-1 .8 2.7"/>']
  };
  const useArt = tag => '<svg viewBox="0 0 40 40" aria-hidden="true">' + (USES[tag]?.[1] || '<circle cx="20" cy="20" r="9"/>') + "</svg>";
  const LABELS = {
    running: "运行中", done: "已完成", failed: "失败", unknown: "未知", pass: "通过", fail: "未通过", error: "出错",
    not_checked: "未检查", reference: "参考", inspected_asset: "已检查资产", native_template: "原生模板"
  };
  const TIERS = [
    ["native_template", "原生模板", "仓库里能直接生成的参数化样件，带名义检查和反例。"],
    ["inspected_asset", "已检查资产", "导入的外部 CAD 文件，量过包络和内孔。"],
    ["reference", "参考", "外链资料或 demo 里用过的做法。没有在本库跑过检查，查询结果是未检查。"]
  ];
  const state = {page: "", params: new URLSearchParams(), generation: 0, project: 0, filters: {}, sets: {}, open: new Set(),
    viewer: null, order: "desc", kind: "all", lightbox: null};
  let projects, delay;
  const lastHtml = new WeakMap();

  // ---------------------------------------------------------------- helpers
  async function api(endpoint, params = {}) {
    const response = await fetch("/api/" + endpoint + "?" + new URLSearchParams(params));
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);
    return body;
  }
  const localProjects = () => projects ??= api("projects").catch(error => { projects = null; throw error; });
  const pill = (status, label) => '<span class="pill ' + esc(status) + '">' + esc(label ?? LABELS[status] ?? status) + "</span>";
  const empty = (title, text = "") => '<div class="empty"><strong>' + esc(title) + "</strong>" + esc(text) + "</div>";
  const fileUrl = (project, path, v) => "/file?" + new URLSearchParams(v ? {project, path, v} : {project, path});
  const thumbUrl = (project, path, w, v) => "/thumb?" + new URLSearchParams({project, path, w, v: v || 1});
  const bytes = n => n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB";
  const clock = value => new Date(value).toLocaleTimeString("zh-CN", {hour: "2-digit", minute: "2-digit", hour12: false});
  const day = value => new Date(value).toLocaleDateString("zh-CN", {month: "long", day: "numeric", weekday: "short"});
  const when = value => value && !Number.isNaN(Date.parse(value)) ?
    new Date(value).toLocaleString("zh-CN", {month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false}) : "未知";
  function duration(seconds) {
    if (seconds == null) return "用时未知";
    if (seconds < 60) return seconds + " 秒";
    const minutes = Math.floor(seconds / 60);
    return minutes < 60 ? minutes + " 分 " + seconds % 60 + " 秒" : Math.floor(minutes / 60) + " 小时 " + minutes % 60 + " 分";
  }
  const docLink = (url, label) => /^(?:\/#document\?|https?:\/\/)/i.test(url || "") ?
    '<a href="' + esc(url) + '"' + (/^http/i.test(url) ? ' target="_blank" rel="noopener"' : "") + ">" + esc(label) + "</a>" : esc(label);
  const tabs = (scope, items, current) => '<div class="tabs" role="tablist">' + items.map(([id, label, count]) =>
    '<button role="tab" data-action="tab" data-scope="' + scope + '" data-tab="' + id + '" aria-selected="' + (id === current) + '">' +
    esc(label) + (count == null ? "" : '<span class="n">' + esc(count) + "</span>") + "</button>").join("") + "</div>";
  const seg = (action, items, current) => '<div class="seg">' + items.map(([id, label]) =>
    '<button data-action="' + action + '" data-value="' + esc(id) + '" aria-pressed="' + (id === current) + '">' + esc(label) + "</button>").join("") + "</div>";
  const matches = (...values) => values.join(" ").toLocaleLowerCase().includes(search.value.trim().toLocaleLowerCase());

  function replace(node, html) {
    if (lastHtml.get(node) === html) return false;
    const log = node.querySelector?.("#log-body");
    const follow = log && log.scrollHeight - log.clientHeight - log.scrollTop < 24, top = log?.scrollTop;
    node.innerHTML = html;
    lastHtml.set(node, html);
    const next = node.querySelector?.("#log-body");
    if (next) next.scrollTop = log && !follow ? top : next.scrollHeight;
    return true;
  }
  function update(changes, {push = false} = {}) {
    for (const [key, value] of Object.entries(changes)) {
      if (value == null || value === "") state.params.delete(key); else state.params.set(key, value);
    }
    const query = state.params.toString();
    history[push ? "pushState" : "replaceState"](null, "", "#" + state.page + (query ? "?" + query : ""));
    load();
  }
  // Pictures on a page are registered as a set, so the full-size view can step through them.
  function shot(set, item, width = 240) {
    const list = state.sets[set] ??= [];
    list.push(item);
    return '<button class="shot" data-action="shot" data-set="' + esc(set) + '" data-index="' + (list.length - 1) + '" title="' +
      esc(item.caption || item.path) + '"><img loading="lazy" alt="' + esc(item.name || item.path) + '" src="' +
      esc(thumbUrl(item.project, item.path, width, item.v)) + '"></button>';
  }
  const picture = (project, image) => ({project, path: image.path, name: image.name, v: Math.round(image.t || 0) || undefined,
    caption: image.path + (image.modified ? " · " + when(image.modified) : "")});

  // ---------------------------------------------------------------- timeline
  const KINDS = [["all", "全部"], ["images", "图"], ["check", "检查"], ["commit", "提交"], ["run", "任务"], ["release", "归档"]];
  function checkLine(check) {
    const parts = [];
    if (check.frames_checked != null) parts.push("查了 " + check.frames_checked + (check.frames_total ? " / " + check.frames_total : "") + " 帧");
    for (const [key, label] of [["hits", "干涉"], ["limit_violations", "越限"], ["ground", "穿地"]]) {
      if (check[key] != null) parts.push(label + " " + check[key]);
    }
    return parts.join(" · ");
  }
  function timelineHtml(data, project, set, {tools = true} = {}) {
    state.sets[set] = [];
    const events = data.events.filter(event => state.kind === "all" || event.kind === state.kind);
    if (state.order === "desc") events.reverse();
    const head = tools ? '<div class="tl-tools"><div class="chips">' + KINDS.filter(([id]) => id === "all" || data.counts[id]).map(([id, label]) =>
      '<button class="chip" data-action="kind" data-value="' + id + '" aria-pressed="' + (state.kind === id) + '">' + label +
      (id === "all" ? "" : " " + data.counts[id]) + "</button>").join("") + "</div>" +
      seg("order", [["desc", "最新在前"], ["asc", "从头看"]], state.order) + "</div>" : "";
    if (!events.length) return head + empty("这段时间里没有记录", "过程图取自 " + data.conventions.pictures.join("、") + " 目录。");
    let current = "";
    const rows = events.map(event => {
      const label = day(event.time);
      const header = label === current ? "" : '<div class="day">' + esc(label) + "</div>";
      current = label;
      let body = "", extra = "";
      if (event.kind === "images") {
        const key = set + "|" + event.folder + "|" + event.t, opened = state.open.has(key);
        const shown = opened ? event.images : event.images.slice(-7);
        const hidden = event.count - shown.length;
        body = '<div class="event-title"><b class="mono">' + esc(event.folder) + '</b><span class="kind">' + event.count + " 张图" +
          (event.started !== event.time ? " · " + clock(event.started) + " 起" : "") + "</span></div>" +
          '<div class="strip">' + shown.map(image => shot(set, picture(project, image))).join("") +
          (hidden > 0 && !opened ? '<button class="shot more" data-action="more" data-key="' + esc(key) + '">还有 ' + hidden + " 张</button>" : "") + "</div>";
      } else if (event.kind === "check") {
        extra = " " + esc(event.status);
        body = '<div class="event-title"><span class="kind">检查</span><b class="mono">' + esc(event.path) + "</b>" + pill(event.status) +
          '<span class="kind">' + esc(checkLine(event)) + "</span></div>";
      } else if (event.kind === "commit") {
        body = '<div class="event-title"><span class="kind">提交</span><code>' + esc(event.commit) + "</code><span>" + esc(event.subject) + "</span></div>";
      } else if (event.kind === "run") {
        extra = " " + esc(event.status);
        body = '<div class="event-title"><span class="kind">任务</span><a href="#tasks?run=' + esc(event.project + "/" + encodeURIComponent(event.id)) +
          '"><b>' + esc(event.title) + "</b></a>" + pill(event.status) + '<span class="kind">' +
          esc([event.model, duration(event.elapsed_seconds)].filter(Boolean).join(" · ")) + "</span></div>";
      } else if (event.kind === "release") {
        body = '<div class="event-title"><span class="kind">归档</span><b>' + esc(event.name) + "</b></div>";
      }
      return header + '<div class="event ' + esc(event.kind) + extra + '"><time>' + clock(event.time) + '</time><span class="dot"></span><div class="event-body">' +
        body + "</div></div>";
    });
    return head + rows.join("");
  }

  // ---------------------------------------------------------------- observe
  function disposeViewer() {
    if (state.viewer) { state.viewer.dispose(); state.viewer = null; }
  }
  const ghost = () => getComputedStyle(document.documentElement).getPropertyValue("--ghost").trim().split(/\s+/).map(Number);
  const swatch = color => "rgb(" + color.map(value => Math.round(Math.pow(Math.min(Math.max(value, 0), 1), 1 / 2.2) * 255)).join(",") + ")";
  const EVENT_NAMES = {land: "落地", belt: "腰带", fists: "出拳头", head_locked: "头部到位", pose_hero: "亮相", pose_punch: "出拳",
    pose_guts: "握拳", pose_guard: "防守", pose_stand: "站立", pose_final: "收尾"};

  function mountViewer(body, project, scene) {
    body.innerHTML = '<div class="viewer"><div class="stage"><canvas id="stage" aria-label="三维模型"></canvas>' +
      '<div class="stage-tools tl">' + [["iso", "轴测"], ["front", "正面"], ["left", "侧面"], ["back", "背面"], ["top", "俯视"]].map(([id, label]) =>
        '<button class="btn" data-action="view" data-value="' + id + '">' + label + "</button>").join("") + "</div>" +
      '<div class="stage-tools tr"><button class="btn" data-action="anchor" aria-pressed="false" title="让机身不动，只看其他零件相对它怎么动">固定机身</button>' +
      '<button class="btn" data-action="fit">适配窗口</button>' +
      '<button class="btn primary" id="scene-stale" data-action="reload-scene" hidden>场景包有更新 · 重新载入</button></div>' +
      '<div class="stage-tools bl" id="stage-label"></div><div class="stage-msg" id="stage-msg">正在读取场景包…</div>' +
      '<div class="progress"><i id="stage-progress"></i></div></div>' +
      '<aside class="parts"><div class="parts-head"><input id="part-search" type="search" placeholder="筛选零件" aria-label="筛选零件">' +
      '<div class="chips"><button class="btn" data-action="parts-all">全部显示</button><button class="btn" data-action="parts-only">只看选中</button></div></div>' +
      '<div class="parts-list" id="parts-list"></div>' +
      '<div class="parts-foot"><label for="explode">拆开看</label><input id="explode" type="range" min="0" max="1.5" step="0.01" value="0"></div></aside></div>' +
      '<div class="transport" id="transport" hidden><button class="play" data-action="play" id="play" aria-label="播放">▶</button>' +
      '<div class="track"><div class="ticks" id="ticks"></div><input id="frame" type="range" min="0" max="0" step="1" value="0" aria-label="帧"></div>' +
      '<span class="clock" id="clock"></span>' + '<select id="speed" aria-label="速度"><option value="0.25">0.25×</option><option value="0.5">0.5×</option>' +
      '<option value="1" selected>1×</option><option value="2">2×</option></select></div>' +
      '<div class="chips events" id="events"></div><p class="muted tier-note" id="scene-note" style="margin-top:10px"></p>';
    lastHtml.delete(body);
    let viewer;
    const message = $("stage-msg"), label = {selected: null, far: []};
    const showLabel = () => {
      $("stage-label").textContent = [label.selected ? "选中：" + label.selected : "",
        label.far.length ? label.far.join("、") + " 这一帧离得很远，取景时没算它" : ""].filter(Boolean).join(" · ");
    };
    const wanted = (state.params.get("parts") || "").split(",").filter(Boolean);
    const renderParts = () => {
      const term = $("part-search").value.trim().toLocaleLowerCase();
      const row = part =>
        '<div class="part' + (part.visible ? "" : " off") + '" aria-pressed="' + (viewer.selected === part.id) + '">' +
        '<input type="checkbox" data-part-toggle="' + esc(part.id) + '"' + (part.visible ? " checked" : "") + ' aria-label="显示 ' + esc(part.id) + '">' +
        '<button class="part-name mono" data-action="part" data-value="' + esc(part.id) + '" style="border:0;background:none;text-align:left;padding:0">' +
        esc(part.id) + '</button><span class="dots">' + [...new Map(part.source.map(piece => [piece.material, piece])).values()].slice(0, 5).map(piece =>
          '<i style="background:' + swatch(viewer.meta.materials[piece.material]?.color || [0.6, 0.6, 0.6]) + '" title="' + esc(piece.material) + '"></i>').join("") +
        "</span></div>";
      const listed = viewer.parts.filter(part => part.id.toLocaleLowerCase().includes(term));
      const groups = [...new Set(viewer.parts.map(part => part.group).filter(Boolean))];
      $("parts-list").innerHTML = listed.filter(part => !part.group).map(row).join("") + groups.map(group => {
        const members = viewer.parts.filter(part => part.group === group), on = members.some(part => part.visible);
        return '<button class="part-group" data-action="group" data-value="' + esc(group) + '" aria-pressed="' + on + '"><span>' + esc(group) +
          " · " + members.length + " 件</span><span>" + (on ? "隐藏" : "显示") + "</span></button>" +
          (on ? listed.filter(part => part.group === group).map(row).join("") : "");
      }).join("");
    };
    try {
      viewer = state.viewer = new MechViewer($("stage"), {
        onProgress: value => { $("stage-progress").style.width = (value >= 1 ? 0 : value * 100) + "%"; if (value > 0) message.hidden = true; },
        onMeta: meta => {
          renderParts();
          $("scene-note").textContent = "显示的是场景包 " + meta.scene + " 导出时的模型（" + when(meta.modified) + "），" + meta.part_count +
            " 个零件、" + meta.piece_count + " 块网格、" + bytes(meta.bytes) + "。左键旋转，右键或 Shift 拖动平移，滚轮缩放，点零件选中。" +
            (meta.source?.blend ? "来源：" + meta.source.blend + "。" : "") +
            (meta.warnings.length ? "导出时有 " + meta.warnings.length + " 条提示：" + meta.warnings.slice(0, 3).join("；") + "。" : "");
          if (!meta.frame_count) return;
          $("transport").hidden = false;
          $("frame").max = meta.frame_count - 1;
          $("ticks").innerHTML = meta.events.map(event => '<i style="left:' + event.frame / (meta.frame_count - 1) * 100 + '%"></i>').join("");
          $("events").innerHTML = [{frame: 0, name: "开头"}, ...meta.events].map(event => '<button class="chip" data-action="jump" data-value="' +
            event.frame + '">' + esc(EVENT_NAMES[event.name] || event.name) + "</button>").join("");
        },
        onFrame: frame => {
          $("frame").value = frame;
          $("clock").textContent = "第 " + frame + " 帧 · " + (frame / (viewer.meta.fps || 30)).toFixed(2) + " 秒";
        },
        onPlay: on => { $("play").textContent = on ? "❚❚" : "▶"; },
        onSelect: id => { label.selected = id; showLabel(); renderParts(); },
        onFar: ids => { label.far = ids; showLabel(); },
        onReady: () => { document.documentElement.dataset.ready = "1"; }
      });
    } catch (error) { message.textContent = error.message; return; }
    viewer.ghost = ghost();
    viewer.anchor = state.params.get("anchor") || null;
    if (state.params.get("focus")) viewer.focus = new Set(state.params.get("focus").split(","));
    document.querySelector('[data-action="anchor"]').setAttribute("aria-pressed", String(viewer.anchor != null));
    viewer.load(project, scene, {parts: wanted}).then(() => {
      const frame = Number(state.params.get("frame"));
      if (frame) viewer.setFrame(frame); else viewer.setFrame(0);
      viewer.fit();
    }).catch(error => { if (error.name !== "AbortError") { message.hidden = false; message.textContent = error.message || "读取场景包失败。"; } });
    $("part-search").oninput = renderParts;
    $("explode").oninput = event => viewer.set("explode", Number(event.target.value));
    $("frame").oninput = event => { viewer.play(false); viewer.setFrame(Number(event.target.value)); };
    $("speed").onchange = event => viewer.set("speed", Number(event.target.value));
    $("parts-list").onchange = event => {
      const id = event.target.dataset.partToggle;
      if (id) { viewer.show(id, event.target.checked); renderParts(); }
    };
    viewer.renderParts = renderParts;
  }
  const obTabs = {
    async model(active, body, info) {
      const scene = state.params.get("scene") || info.scene?.scene;
      if (!scene) {
        disposeViewer();
        replace(body, '<div class="panel">' + empty("这个项目还没有场景包", "把模型导出到 export/scene（scene.json 加 meshes 目录）后，这里会显示可旋转的三维模型和变形动画。") + "</div>");
        return;
      }
      const key = state.project + "|" + scene + "|" + (state.params.get("parts") || "");
      const stamp = scene === info.scene?.scene ? info.scene.modified : "";
      if (body.dataset.scene === key && state.viewer) {
        // The model on screen is the export it was loaded from; say so when a newer export appears.
        if ($("scene-stale")) $("scene-stale").hidden = !stamp || body.dataset.stamp === stamp;
        return;
      }
      disposeViewer();
      body.dataset.scene = key;
      body.dataset.stamp = stamp;
      mountViewer(body, state.project, scene);
    },
    async process(active, body) {
      const data = await api("timeline", {project: state.project});
      if (active()) replace(body, timelineHtml(data, state.project, "process"));
    },
    async references(active, body) {
      const data = await api("references", {project: state.project});
      if (!active()) return;
      state.sets.references = [];
      replace(body, data.count ? data.groups.map(group => {
        const top = !group.folder.includes("/");
        return '<div class="section-head"><h2>' + (top ? "总览图" : esc(group.folder.split("/").slice(1).join("/"))) + "</h2><p>" +
          '<span class="mono">' + esc(group.folder) + "</span> · " + group.images.length + ' 张</p></div><div class="gallery' + (top ? " wide" : "") + '">' +
          group.images.map(image => "<figure>" + shot("references", picture(state.project, image), top ? 480 : 240) + "<figcaption>" +
            esc(image.name) + "</figcaption></figure>").join("") + "</div>";
      }).join("") + (data.notes.length ? '<div class="section-head"><h2>来源记录</h2></div><div class="chips">' + data.notes.map(note =>
        '<span class="chip">' + docLink(note.url, note.path) + "</span>").join("") + "</div>" : "") :
        '<div class="panel">' + empty("没有参考图", "把参考图放进项目的 references 目录，这里会按子目录分组显示。") + "</div>");
    },
    async checks(active, body) {
      const data = await api("timeline", {project: state.project});
      if (!active()) return;
      const checks = data.events.filter(event => event.kind === "check").reverse();
      replace(body, checks.length ? '<div class="panel"><div class="table-wrap"><table><thead><tr><th>时间</th><th>检查报告</th><th>状态</th>' +
        "<th>查了多少帧</th><th>干涉</th><th>越限</th><th>穿地</th></tr></thead><tbody>" + checks.map(check => "<tr><td>" + when(check.time) +
        '</td><td class="mono">' + esc(check.path) + "</td><td>" + pill(check.status) + "</td><td>" + esc(check.frames_checked ?? "未记录") +
        (check.frames_total ? " / " + esc(check.frames_total) : "") + "</td><td>" + esc(check.hits ?? "未记录") + "</td><td>" +
        esc(check.limit_violations ?? "未记录") + "</td><td>" + esc(check.ground ?? "未记录") + "</td></tr>").join("") +
        '</tbody></table></div><p class="tier-note">只列出写明了状态的报告文件。数字是报告里的条目数，这里不做解释。</p></div>' :
        '<div class="panel">' + empty("没有带状态的检查报告", "检查报告放在项目的 checks 目录。") + "</div>");
    },
    async videos(active, body) {
      const data = await api("videos", {project: state.project});
      if (!active()) return;
      const player = (video, big) => '<figure class="film' + (big ? " big" : "") + '"><video controls preload="' + (big ? "metadata" : "none") +
        '" src="' + esc(fileUrl(state.project, video.path, Math.round(video.t))) + '"></video><figcaption><span class="mono">' + esc(video.path) +
        "</span> · " + when(video.modified) + " · " + bytes(video.size) + "</figcaption></figure>";
      const section = (title, note, items) => items.length ? '<div class="section-head"><h2>' + title + ' <span class="muted" style="font-weight:400">' +
        items.length + "</span></h2><p>" + note + '</p></div><div class="films">' + items.map(video => player(video, false)).join("") + "</div>" : "";
      replace(body, data.count ? (data.latest ? '<div class="section-head"><h2>最新成片</h2><p>releases、film、output 目录里修改时间最新的一段</p></div>' +
        player(data.latest, true) : "") + section("其他成片", "同样来自 releases、film、output", data.films.slice(1)) +
        section("参考视频", "参考目录里的实物或原作视频", data.references) + section("过程视频", "其余目录里的中间版本", data.process) :
        '<div class="panel">' + empty("这个项目里没有视频") + "</div>");
    },
    async deliverables(active, body) {
      const data = await api("deliverables");
      if (!active()) return;
      const project = data.projects.find(item => item.id === state.project);
      state.sets.releases = [];
      replace(body, project?.releases.length ? project.releases.map(version => '<article class="panel"><div class="detail-head"><h2>' +
        esc(version.name) + '</h2><span class="muted">' + when(version.modified) + "</span></div>" +
        (version.note_html ? '<div class="markdown">' + version.note_html + "</div>" : "") +
        version.videos.map(video => '<figure class="film"><video controls preload="metadata" src="' + esc(fileUrl(project.id, video.path)) +
          '"></video><figcaption>' + esc(video.name) + " · " + bytes(video.size) + "</figcaption></figure>").join("") +
        (version.images.length ? '<div class="section-head"><h2>预览图</h2><p>' + version.images.length + ' 张</p></div><div class="gallery">' +
          version.images.map(image => "<figure>" + shot("releases", {project: project.id, path: image.path, name: image.name, caption: image.path}) +
            "<figcaption>" + esc(image.name) + "</figcaption></figure>").join("") + "</div>" : "") +
        (version.models.length ? '<div class="section-head"><h2>模型文件</h2><p>' + version.models.length + ' 个</p></div><ul class="files">' +
          version.models.map(model => '<li><span class="mono">' + esc(model.path) + '</span><span class="muted">' + bytes(model.size) +
            '</span><button class="copy" data-action="copy" data-value="' + esc(project.path + "/" + model.path) + '">复制路径</button></li>').join("") +
          "</ul>" : "") + "</article>").join("") :
        '<div class="panel">' + empty("还没有归档版本", "归档放在项目的 releases 目录，每个版本一个子目录。") + "</div>");
    }
  };
  async function observe(active) {
    const info = await api("observe", {project: state.project});
    if (!active()) return;
    $("heading").textContent = info.title || info.name;
    $("sub").textContent = info.path;
    const tab = Object.hasOwn(obTabs, state.params.get("tab")) ? state.params.get("tab") : (info.scene ? "model" : "process");
    const key = "observe:" + state.project;
    if (content.dataset.view !== key) {
      disposeViewer();
      replace(content, '<div id="ob-stats"></div><div id="ob-tabs"></div><div id="ob-body"></div>');
      content.dataset.view = key;
    }
    const checks = info.checks, failed = (checks.fail || 0) + (checks.error || 0);
    const stat = (id, value, label, small) => '<button class="stat" data-action="tab" data-scope="tab" data-tab="' + id + '"><b>' + esc(value) +
      "</b><span>" + esc(label) + "</span><small>" + esc(small || " ") + "</small></button>";
    replace($("ob-stats"), '<div class="stats">' +
      stat("model", info.scene ? info.scene.part_count : "—", "模型零件", info.scene ? info.scene.frame_count + " 帧动画" : "没有场景包") +
      stat("process", info.pictures, "过程图", info.latest ? "最近 " + when(info.latest) : "") +
      stat("references", info.references, "参考图") +
      stat("checks", checks.total, "检查报告", checks.total ? "通过 " + (checks.pass || 0) + (failed ? " · 未通过 " + failed : "") : "") +
      stat("videos", info.videos.count, "视频", info.videos.films ? "成片 " + info.videos.films + " 段" : "") + "</div>");
    replace($("ob-tabs"), tabs("tab", [["model", "模型"], ["videos", "视频"], ["process", "过程"], ["references", "参考图"], ["checks", "检查"], ["deliverables", "交付"]], tab));
    const body = $("ob-body");
    if (body.dataset.tab !== tab) { disposeViewer(); body.dataset.tab = tab; body.dataset.scene = ""; replace(body, ""); }
    await obTabs[tab](active, body, info);
  }

  // ---------------------------------------------------------------- tasks
  const runKey = run => run.project + "/" + run.id;
  function runBody(run, tab, extra) {
    if (tab === "process") {
      if (!extra) return empty("这条记录没有开始时间", "划不出它的时间范围，过程图请到「观测」里看整个项目的。");
      const refs = extra.references;
      state.sets.runrefs = [];
      return (refs.count ? '<div class="section-head"><h2>参考图</h2><p><a href="#observe?project=' + run.work_project + '&tab=references">全部 ' + refs.count + ' 张</a></p></div><div class="strip">' +
        refs.groups.flatMap(group => group.images).slice(0, 8).map(image => shot("runrefs", picture(run.work_project, image))).join("") + "</div>" : "") +
        '<div class="section-head"><h2>这次任务期间产生的东西</h2><p>' + esc(extra.project.name) + " · " + when(run.started) + " 到 " +
        (run.finished ? when(run.finished) : run.status === "running" ? "现在" : "结束时间未知") + "</p></div>" + timelineHtml(extra.timeline, run.work_project, "run");
    }
    if (tab === "log") return run.log.length ? '<p class="tier-note">最近 40 行</p><pre id="log-body">' + esc(run.log.join("\n")) + "</pre>" : empty("暂无日志");
    if (tab === "order") return '<div class="markdown">' + (run.order_html || empty("缺少任务说明")) +
      (run.addendum_html ? "<h2>任务补充</h2>" + run.addendum_html : "") + "</div>";
    if (tab === "report") return '<div class="markdown">' + (run.report_html || run.last_message_html || empty("暂无报告")) + "</div>";
    const git = run.git;
    return git.available ? (git.files.length ? "<ul>" + git.files.map(name => '<li class="mono">' + esc(name) + "</li>").join("") + "</ul>" +
      (git.stat ? "<pre>" + esc(git.stat) + "</pre>" : "") : empty("相对派发时没有变化")) : empty("缺少可比的 Git 状态", "只有用工作台命令派发的任务会记录派发时的基线。");
  }
  async function tasks(active) {
    const [catalog, {runs}] = await Promise.all([localProjects(), api("runs")]);
    if (!active()) return;
    $("sub").textContent = "派出去的任务和它们的进度。运行中的每 4 秒刷新一次。";
    const rows = runs.filter(run => matches(run.title, run.model, run.cwd, catalog.projects[run.project]?.name));
    if (content.dataset.view !== "tasks") {
      replace(content, '<div class="split"><div><details class="fold"><summary>' + icon('<path d="M12 5v14M5 12h14"/>') + "派发新任务</summary>" +
        '<div class="fold-body" id="dispatch"></div></details><div id="run-list"></div></div><div id="run-detail"></div></div>');
      content.dataset.view = "tasks";
    }
    const home = catalog.projects[state.project] || catalog.projects[0];
    const command = 'python -m mechharness workbench dispatch --order "' + home.path.replaceAll("\\", "/") + '/orders/ORDER_任务名.md" --model gpt-6.2-sol --cd "' +
      home.path.replaceAll("\\", "/") + '"';
    replace($("dispatch"), "<p>网页是只读的。先把任务说明写成一个 Markdown 文件，再在命令行派发，派发后它会出现在下面的列表里。</p>" +
      '<div class="command"><pre>' + esc(command) + '</pre><button class="copy" data-action="copy" data-value="' + esc(command) + '">复制</button></div>' +
      '<p class="tier-note">可选参数：--effort 推理级别（默认 high），--title 标题。工作目录取自左侧选中的项目。</p>');
    const wanted = state.params.get("run");
    const selected = rows.find(run => runKey(run) === wanted) || (wanted ? null : rows[0]);
    replace($("run-list"), rows.length ? '<div class="runs">' + rows.map(run => '<button class="run" data-action="run" data-value="' + esc(runKey(run)) +
      '" aria-pressed="' + (run === selected) + '"><span class="run-top"><strong>' + esc(run.title) + "</strong>" + pill(run.status) + "</span><small>" +
      esc([catalog.projects[run.project]?.name, run.model || "模型未知", duration(run.elapsed_seconds), run.started ? when(run.started) : ""]
        .filter(Boolean).join(" · ")) + "</small></button>").join("") + "</div>" : '<div class="panel">' + empty("没有匹配的任务") + "</div>");
    const detail = $("run-detail");
    if (!selected) { replace(detail, '<div class="panel">' + empty("在左边选一条任务") + "</div>"); return; }
    const run = await api("run", {project: selected.project, id: selected.id});
    if (!active()) return;
    const since = run.window.since;
    const names = [["process", "过程"], ["log", "日志"], ["order", "说明"], ["report", "报告"], ["changes", "改动"]];
    const tab = names.some(([id]) => id === state.params.get("rt")) ? state.params.get("rt") : (since != null && run.status !== "running" ? "process" : "log");
    let extra = null;
    if (tab === "process" && since != null) {
      const [timeline, references] = await Promise.all([
        api("timeline", {project: run.work_project, since, until: run.window.until ?? ""}), api("references", {project: run.work_project})]);
      if (!active()) return;
      extra = {timeline, references, project: catalog.projects[run.work_project]};
    }
    replace(detail, '<article class="panel"><div class="detail-head"><h2>' + esc(run.title) + "</h2>" + pill(run.status) + '</div><div class="keyline">' +
      [["模型", [run.model, run.effort].filter(Boolean).join(" · ") || "未知"], ["开始", when(run.started)], ["用时", duration(run.elapsed_seconds)],
        ["退出码", run.exit_code ?? "未记录"], ["目录", run.cwd || "未知"]].map(([label, value]) => "<span>" + label + " <b>" + esc(value) + "</b></span>").join("") +
      "</div>" + (run.status_basis ? '<p class="tier-note">状态依据：' + esc(run.status_basis) + "</p>" : "") +
      (run.error ? '<p class="tier-note" style="color:var(--bad)">' + esc(run.error) + "</p>" : "") + tabs("rt", names, tab) + runBody(run, tab, extra) + "</article>");
  }

  // ---------------------------------------------------------------- library
  const table = (object, unit = "") => '<div class="table-wrap"><table><tbody>' + Object.entries(object).map(([key, value]) =>
    '<tr><th scope="row">' + esc(key) + "</th><td>" + esc(Array.isArray(value) ? value.join(" – ") : typeof value === "object" ? JSON.stringify(value) : value) +
    esc(unit) + "</td></tr>").join("") + "</tbody></table></div>";
  function entryHtml(entry) {
    state.sets.entry = [];
    const block = (title, body) => body ? '<div class="panel"><h2>' + title + "</h2>" + body + "</div>" : "";
    const items = (list, ordered) => list?.length ? "<" + (ordered ? "ol" : "ul") + ' style="margin:8px 0 0;padding-left:20px">' +
      list.map(item => "<li>" + esc(item) + "</li>").join("") + "</" + (ordered ? "ol" : "ul") + ">" : "";
    const source = entry.source || {};
    const sources = [...entry.source_files.map(item => "<li>" + esc(item.role) + "：" + docLink(item.url, item.path) + "</li>"),
      ...(source.url ? ["<li>" + docLink(source.url, source.url) + "</li>"] : []),
      ...["path", "motion_path", "evidence_path"].filter(key => source[key]).map(key => '<li class="mono">' + esc(source[key]) + "</li>"),
      ...(source.functions ? ["<li>建模函数：" + source.functions.map(name => "<code>" + esc(name) + "</code>").join(" ") + "</li>"] : []),
      ...[["author", "作者"], ["license", "许可"], ["revision", "版本"]].filter(([key]) => source[key]).map(([key, label]) => "<li>" + label + "：" + esc(source[key]) + "</li>")];
    const view = entry.view;
    const viewLink = view ? "#observe?" + new URLSearchParams({project: view.project, tab: "model", scene: view.scene, parts: view.parts.join(","),
      ...(view.anchor ? {anchor: view.anchor} : {}), ...(view.focus?.length ? {focus: view.focus.join(",")} : {}), ...(view.frames[0] ? {frame: view.frames[0].frame} : {})}) : "";
    return '<div class="detail-head"><h2>' + esc(entry.title) + '</h2><button class="btn" data-close>关闭</button></div>' +
      '<div class="chips">' + pill(entry.tier, LABELS[entry.tier]) + (entry.uses || []).map(use => '<span class="chip">' + esc(use) + "</span>").join("") +
      (entry.status ? '<span class="pill warn plain">' + esc(entry.status) + "</span>" : "") + "</div>" +
      (entry.images.length ? '<div class="drawer-art">' + entry.images.map(image => {
        state.sets.entry.push({...image, name: image.caption});
        return '<figure><img data-action="shot" data-set="entry" data-index="' + (state.sets.entry.length - 1) + '" alt="' + esc(image.caption) + '" src="' +
          esc(fileUrl(image.project, image.path, image.v)) + '"><figcaption>' + esc(image.caption) + "</figcaption></figure>";
      }).join("") + "</div>" : "") +
      (view ? '<p><a class="btn primary" href="' + esc(viewLink) + '">在三维里看这几个零件</a></p>' : "") +
      "<p>" + esc(entry.summary) + "</p>" +
      block("什么时候用", items(entry.use_examples)) +
      block("接口与状态", (entry.interfaces ? '<p class="tier-note">接口</p>' + items(entry.interfaces) : "") +
        (entry.states ? '<p class="tier-note" style="margin-top:8px">状态：' + entry.states.map(esc).join("、") + "</p>" : "")) +
      block("装配顺序", items(entry.assembly_order, true)) +
      block("参数（毫米）", entry.parameters_mm ? table(entry.parameters_mm) : "") +
      block("声明范围", entry.declared_ranges ? table(entry.declared_ranges) : "") +
      block("量测结果", entry.measured_ranges ? table(entry.measured_ranges) : "") +
      block("检查覆盖到哪", entry.coverage ? "<p style=\"margin-top:6px\">" + esc(entry.coverage) + "</p>" : "") +
      block("来源", sources.length ? '<ul style="margin:8px 0 0;padding-left:20px;overflow-wrap:anywhere">' + sources.join("") + "</ul>" : "") +
      (entry.deliverables ? '<p><a href="' + esc(entry.deliverables) + '">看这个项目的交付</a></p>' : "");
  }
  async function library(active) {
    const data = await api("library", {q: search.value.trim()});
    if (!active()) return;
    $("sub").textContent = "攒下来能复用的机构。按用途或可信程度找，点开看图、参数和量测。";
    const use = state.params.get("use") || "", tier = state.params.get("tier") || "";
    const shown = data.entries.filter(entry => (!use || (entry.uses || []).includes(use)) && (!tier || entry.tier === tier));
    const legend = '<div class="section-head"><h2>按用途找</h2><p>' + data.total + " 条素材 · " + data.use_tags.length + ' 种用途</p></div><div class="legend">' +
      data.use_tags.map(tag => '<button class="use" data-action="use" data-value="' + esc(tag) + '" aria-pressed="' + (tag === use) + '" title="' +
        esc(USES[tag]?.[0] || "") + '">' + useArt(tag) + "<b>" + esc(tag) + "</b><small>" + (data.use_counts[tag] || 0) + " 条</small></button>").join("") + "</div>";
    const filter = '<div class="section-head"><h2>' + (use ? "「" + esc(use) + "」" + esc(USES[use]?.[0] || "") : "全部素材") + "</h2>" +
      seg("tier", [["", "全部"], ...TIERS.map(([id, label]) => [id, label])], tier) + "</div>";
    const groups = TIERS.map(([id, label, note]) => {
      const entries = shown.filter(entry => entry.tier === id);
      if (!entries.length) return "";
      return '<div class="section-head"><h2>' + label + ' <span class="muted" style="font-weight:400">' + entries.length + '</span></h2><p>' + note + '</p></div><div class="cards">' +
        entries.map(entry => {
          const art = entry.images.length ? entry.images.slice(0, 2).map(image => '<img loading="lazy" alt="' + esc(image.caption) + '" src="' +
            esc(fileUrl(image.project, image.path, image.v)) + '">').join("") +
            (entry.images.length > 1 ? '<span class="pill plain tag">' + entry.images.length + " 种状态 · 悬停切换</span>" : "") :
            useArt((entry.uses || [])[0]) + '<span class="pill plain tag">' + (entry.external ? "外链资料，本库没有几何" : "暂无图") + "</span>";
          return '<button class="card" data-action="entry" data-value="' + esc(entry.id) + '"><div class="card-art' +
            (entry.images.length > 1 ? " pair" : "") + '">' + art + '</div><div class="card-text"><strong>' + esc(entry.title) + "</strong><p>" +
            esc(entry.summary) + '</p><div class="chips">' + (entry.uses || []).map(tag => '<span class="chip">' + esc(tag) + "</span>").join("") +
            (entry.counterexample ? '<span class="pill pass plain">带反例</span>' : "") +
            (entry.status ? '<span class="pill warn plain">' + esc(entry.status) + "</span>" : "") + "</div></div></button>";
        }).join("") + "</div>";
    }).join("");
    replace(content, legend + filter + (groups || '<div class="panel">' + empty("没有匹配的素材", "换一个用途或清空搜索试试。") + "</div>"));
    content.dataset.view = "library";
    const wanted = state.params.get("entry");
    if (wanted && $("drawer").dataset.entry !== wanted) {
      const entry = await api("entry", {id: wanted});
      if (!active()) return;
      $("drawer").dataset.entry = wanted;
      $("drawer-body").innerHTML = entryHtml(entry);
      $("drawer").hidden = false;
    } else if (!wanted) closeDrawer(false);
  }
  function closeDrawer(sync = true) {
    $("drawer").hidden = true;
    $("drawer").dataset.entry = "";
    if (sync && state.params.has("entry")) update({entry: null});
  }

  // ---------------------------------------------------------------- lessons, proposals, documents
  async function lessons(active) {
    const {lessons} = await api("lessons", {q: search.value});
    if (!active()) return;
    $("sub").textContent = "做过的项目留下的规则。通用的进 harness，专用的只对同类题目有效。";
    const group = state.params.get("group") || "";
    const rows = lessons.filter(row => !group || row.group === group);
    const count = name => lessons.filter(row => row.group === name).length;
    replace(content, '<div class="section-head"><h2>' + rows.length + " 条</h2>" +
      seg("group", [["", "全部"], ["通用", "通用 " + count("通用")], ["专用", "专用 " + count("专用")]], group) + '</div><div class="lesson-list">' +
      (rows.length ? rows.map(row => {
        const rule = row.columns.find(column => column.label === "规则"), where = row.columns.find(column => column.label.includes("harness"));
        const rest = row.columns.filter(column => column !== rule && column !== where);
        return '<article class="panel lesson"><div class="chips">' + pill(row.group === "通用" ? "pass" : "unknown", row.group) + '<span class="chip">' +
          docLink(row.source, row.proposal) + "</span></div>" + (rule ? "<h3>" + rule.html + "</h3>" : "") +
          rest.map(column => '<p class="what"><span class="muted">' + esc(column.label) + "：</span>" + column.html + "</p>").join("") +
          (where ? '<p class="where">' + where.html + "</p>" : "") + "</article>";
      }).join("") : '<div class="panel">' + empty("没有匹配的经验") + "</div>") + "</div>");
    content.dataset.view = "lessons";
  }
  async function proposals(active) {
    const data = await api("proposals");
    if (!active()) return;
    $("sub").textContent = "给 harness 的改进提案和它们的实施状态。";
    const groups = data.proposals.map(group => ({...group, documents: group.documents.filter(doc =>
      matches(group.title, group.id, doc.title, doc.name))})).filter(group => group.documents.length);
    const documents = groups.flatMap(group => group.documents);
    const selected = documents.find(doc => doc.path === state.params.get("doc")) || documents[0];
    if (content.dataset.view !== "proposals") {
      replace(content, '<div class="split"><div id="proposal-list"></div><div id="proposal-doc"></div></div>');
      content.dataset.view = "proposals";
    }
    replace($("proposal-list"), groups.length ? groups.map(group => '<div class="section-head"><h2>' + esc(group.title) + "</h2><p>" + esc(group.id) +
      '</p></div><div class="runs">' + group.documents.map(doc => '<button class="run" data-action="doc" data-value="' + esc(doc.path) + '" aria-pressed="' +
      (doc === selected) + '"><strong style="font-weight:' + (doc === selected ? 600 : 500) + '">' + esc(doc.name === "README.md" ? "实施顺序" : doc.title) +
      '</strong><small class="mono">' + esc(doc.name) + "</small></button>").join("") + "</div>").join("") : '<div class="panel">' + empty("没有匹配的提案") + "</div>");
    if (!selected) { replace($("proposal-doc"), ""); return; }
    const doc = await api("document", {project: data.project, path: selected.path});
    if (active()) replace($("proposal-doc"), '<article class="panel markdown">' + doc.html + "</article>");
  }
  async function documentView(active) {
    const data = await api("document", {project: state.params.get("project"), path: state.params.get("path")});
    if (!active()) return;
    $("heading").textContent = data.title;
    $("sub").textContent = data.path;
    replace(content, '<article class="panel markdown">' + data.html + "</article>");
    content.dataset.view = "document";
    const anchor = state.params.get("anchor");
    if (anchor) $(anchor)?.scrollIntoView();
  }
  // A single picture of a scene with no page around it; scripts/library_previews.py photographs this.
  async function bare() {
    if (state.viewer) return;
    content.innerHTML = '<canvas id="stage"></canvas>';
    const viewer = state.viewer = new MechViewer($("stage"), {});
    const params = state.params;
    viewer.ghost = ghost();
    viewer.grid = false;
    viewer.anchor = params.get("anchor") || null;
    if (params.get("focus")) viewer.focus = new Set(params.get("focus").split(","));
    await viewer.load(params.get("project"), params.get("scene"), {parts: (params.get("parts") || "").split(",").filter(Boolean)});
    viewer.setFrame(Number(params.get("frame")) || 0);
    if (params.has("yaw")) viewer.camera.yaw = Number(params.get("yaw"));
    if (params.has("pitch")) viewer.camera.pitch = Number(params.get("pitch"));
    viewer.fit();
    viewer.draw();
    document.documentElement.dataset.ready = "1";
  }

  // ---------------------------------------------------------------- routing
  // One card per project that has something to look at: a model to turn, or a film to play.
  async function demos(active) {
    const data = await api("demos");
    if (!active()) return;
    $("sub").textContent = "做过的 demo。每个都分两样：能拖着看的模型，和成片视频。";
    const shown = data.projects.filter(project => project.scene || project.films), rest = data.projects.filter(project => !shown.includes(project));
    replace(content, '<div class="demos">' + shown.map(project => {
      const open = tab => "#observe?" + new URLSearchParams({project: project.id, tab});
      const facts = [project.scene ? project.scene.part_count + " 个零件" : "没有场景包",
        project.scene?.frame_count ? project.scene.frame_count + " 帧动作" : "", project.films ? project.films + " 段成片" : "没有成片"].filter(Boolean);
      return '<article class="demo"><a class="demo-art" href="' + esc(open(project.scene ? "model" : "videos")) + '">' +
        (project.cover ? '<img alt="" src="' + esc(fileUrl(project.id, project.cover.path, Math.round(project.cover.t))) + '">' :
          '<span class="muted">还没有封面图</span>') + '</a><div class="demo-text"><h2>' + esc(project.title || project.name) + '</h2><p class="mono muted">' +
        esc(project.name) + '</p><p class="muted">' + esc(facts.join(" · ")) + '</p><div class="chips">' +
        (project.scene ? '<a class="btn primary" href="' + esc(open("model")) + '">拖动模型</a>' : "") +
        (project.films ? '<a class="btn" href="' + esc(open("videos")) + '">看视频</a>' : "") +
        '<a class="btn" href="' + esc(open("process")) + '">制作过程</a></div>' +
        (project.latest ? '<p class="tier-note">最新成片：' + esc(project.latest.name) + " · " + when(project.latest.modified) + "</p>" : "") +
        "</div></article>";
    }).join("") + "</div>" + (rest.length ? '<div class="section-head"><h2>其他登记的目录</h2><p>没有场景包也没有成片</p></div><div class="chips">' +
      rest.map(project => '<a class="chip" href="#observe?project=' + project.id + '">' + esc(project.title || project.name) + "</a>").join("") + "</div>" : ""));
    content.dataset.view = "demos";
  }

  const renderers = {demos, observe, tasks, library, lessons, proposals, document: documentView, bare};
  async function load() {
    const token = ++state.generation;
    const active = () => state.generation === token;
    try {
      await renderers[state.page](active);
      if (active()) { notice.hidden = true; notice.className = "muted"; }
    } catch (error) {
      if (active()) { notice.hidden = false; notice.className = "error"; notice.textContent = error.message || "读取失败。"; }
    }
  }
  function route() {
    clearTimeout(delay);
    const [wanted, query] = location.hash.slice(1).split("?", 2);
    const page = Object.hasOwn(PAGES, wanted) ? wanted : "demos";
    const params = new URLSearchParams(query);
    if (page === "observe" && params.has("project")) {
      state.project = Number(params.get("project")) || 0;
      params.delete("project");
      $("project").value = String(state.project);
    }
    if (page !== state.page) {
      disposeViewer();
      content.dataset.view = "";
      replace(content, "");
      closeDrawer(false);
      window.scrollTo(0, 0);
      notice.hidden = false; notice.className = "muted"; notice.textContent = "正在读取本地数据…";
    }
    state.page = page;
    state.params = params;
    $("heading").textContent = PAGES[page].title;
    $("sub").textContent = "";
    for (const link of document.querySelectorAll("#nav a")) {
      if (link.dataset.page === page) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
    }
    search.hidden = !PAGES[page].hint;
    search.placeholder = PAGES[page].hint || "";
    search.value = state.filters[page] || "";
    load();
  }

  // ---------------------------------------------------------------- full-size pictures
  function showPicture(set, index) {
    const list = state.sets[set] || [];
    if (!list.length) return;
    const at = (index + list.length) % list.length, item = list[at];
    state.lightbox = {set, index: at};
    $("lb-image").src = fileUrl(item.project, item.path, item.v);
    $("lb-caption").innerHTML = esc(item.caption || item.path) + " · " + (at + 1) + " / " + list.length +
      ' · <a target="_blank" rel="noopener" href="' + esc(fileUrl(item.project, item.path, item.v)) + '">打开原图</a>';
    $("lightbox").hidden = false;
  }
  function closePicture() { $("lightbox").hidden = true; $("lb-image").removeAttribute("src"); state.lightbox = null; }

  // ---------------------------------------------------------------- events
  const actions = {
    tab: target => update({[target.dataset.scope]: target.dataset.tab, ...(target.dataset.scope === "tab" ? {scene: null, parts: null, frame: null, anchor: null, focus: null} : {})}),
    kind: target => { state.kind = target.dataset.value; lastHtml.delete(content); load(); },
    order: target => { state.order = target.dataset.value; load(); },
    more: target => { state.open.add(target.dataset.key); load(); },
    shot: target => showPicture(target.dataset.set, Number(target.dataset.index)),
    run: target => update({run: target.dataset.value, rt: null}),
    use: target => update({use: state.params.get("use") === target.dataset.value ? null : target.dataset.value}),
    tier: target => update({tier: target.dataset.value}),
    group: target => update({group: target.dataset.value}),
    entry: target => update({entry: target.dataset.value}),
    doc: target => update({doc: target.dataset.value}),
    copy: async target => {
      try { await navigator.clipboard.writeText(target.dataset.value); target.textContent = "已复制"; }
      catch { target.textContent = "复制失败"; }
    },
    view: target => state.viewer?.view(target.dataset.value),
    fit: () => state.viewer?.fit(),
    "reload-scene": () => { disposeViewer(); load(); },
    play: () => state.viewer?.play(),
    jump: target => { state.viewer?.play(false); state.viewer?.setFrame(Number(target.dataset.value)); },
    anchor: target => {
      const viewer = state.viewer;
      if (!viewer?.meta) return;
      const on = viewer.anchor == null;
      viewer.set("anchor", on ? (viewer.meta.parts.find(part => part.id === "core") || viewer.meta.parts[0]).id : null);
      target.setAttribute("aria-pressed", String(on));
      viewer.fit();
    },
    part: target => {
      const viewer = state.viewer;
      viewer.set("selected", viewer.selected === target.dataset.value ? null : target.dataset.value);
      viewer.hooks.onSelect(viewer.selected);
    },
    "parts-all": () => { state.viewer.showOnly(null); state.viewer.renderParts(); },
    group: target => {
      const viewer = state.viewer;
      viewer.showGroup(target.dataset.value, target.getAttribute("aria-pressed") !== "true");
      viewer.renderParts();
    },
    "parts-only": () => { const viewer = state.viewer; if (viewer.selected) { viewer.showOnly([viewer.selected]); viewer.renderParts(); viewer.fit(); } }
  };
  document.addEventListener("click", event => {
    if (event.target.closest("#lightbox")) {
      const step = event.target.closest("[data-step]");
      if (step) showPicture(state.lightbox.set, state.lightbox.index + Number(step.dataset.step));
      else if (!event.target.closest("figure") || event.target.closest("[data-close]")) closePicture();
      return;
    }
    if (event.target.closest("[data-close]")) { closeDrawer(); return; }
    const target = event.target.closest("[data-action]");
    if (target && actions[target.dataset.action]) actions[target.dataset.action](target);
  });
  document.addEventListener("keydown", event => {
    if (state.lightbox) {
      if (event.key === "Escape") closePicture();
      if (event.key === "ArrowLeft") showPicture(state.lightbox.set, state.lightbox.index - 1);
      if (event.key === "ArrowRight") showPicture(state.lightbox.set, state.lightbox.index + 1);
    } else if (event.key === "Escape" && !$("drawer").hidden) closeDrawer();
    else if (event.key === " " && state.viewer && event.target === document.body) { event.preventDefault(); state.viewer.play(); }
  });
  search.addEventListener("input", () => {
    state.filters[state.page] = search.value;
    state.generation++;
    clearTimeout(delay);
    delay = setTimeout(load, 140);
  });
  function applyTheme(value) {
    document.documentElement.dataset.theme = value;
    for (const button of document.querySelectorAll("#theme button")) button.setAttribute("aria-pressed", String(button.dataset.theme === value));
    if (state.viewer) state.viewer.set("ghost", ghost());
  }
  $("theme").addEventListener("click", event => {
    const value = event.target.dataset.theme;
    if (!value) return;
    try { localStorage.setItem("workbench-theme", value); } catch {}
    applyTheme(value);
  });
  $("project").addEventListener("change", event => {
    state.project = Number(event.target.value);
    try { localStorage.setItem("workbench-project", event.target.value); } catch {}
    if (state.page === "observe") { state.params = new URLSearchParams(); history.replaceState(null, "", "#observe"); }
    load();
  });
  async function running() {
    try {
      const {runs} = await api("runs");
      const count = runs.filter(run => run.status === "running").length;
      const badge = document.querySelector('#nav a[data-page="tasks"] .count');
      badge.hidden = !count;
      badge.textContent = count + " 在跑";
    } catch {}
  }
  async function start() {
    $("nav").innerHTML = Object.entries(PAGES).filter(([, page]) => !page.hidden).map(([id, page]) => '<a href="#' + id + '" data-page="' + id + '">' +
      icon(page.icon) + "<span>" + page.title + "</span>" + (id === "tasks" ? '<span class="count" hidden></span>' : "") + "</a>").join("");
    applyTheme(document.documentElement.dataset.theme);
    if (!location.hash.startsWith("#bare")) {
      try {
        const catalog = await localProjects();
        $("project").innerHTML = catalog.projects.map(project => '<option value="' + project.id + '">' + esc(project.title || project.name) + "</option>").join("");
        let saved = 0;
        try { saved = Number(localStorage.getItem("workbench-project")) || 0; } catch {}
        state.project = saved < catalog.projects.length ? saved : 0;
        $("project").value = String(state.project);
      } catch (error) { notice.className = "error"; notice.textContent = error.message; }
      running();
      setInterval(running, 8000);
      let beat = 0;
      setInterval(() => {
        const quiet = document.hidden || !$("drawer").hidden || state.lightbox;
        beat += 1;                      // tasks every 4 s, the project view every 8 s
        if (!quiet && (state.page === "tasks" || (state.page === "observe" && beat % 2 === 0))) load();
      }, 4000);
    }
    window.addEventListener("hashchange", route);
    route();
  }
  start();
})();
