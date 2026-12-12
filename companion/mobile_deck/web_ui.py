"""Clean, visual web-based Stream Deck configuration studio served on loopback only."""

WEB_CONFIG_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>TapDeck Companion</title>
  <link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1024 1024'%3E%3Crect x='12' y='12' width='1000' height='1000' rx='230' fill='%23070B22'/%3E%3Crect x='404' y='408' width='216' height='216' rx='52' fill='%233B6BFF'/%3E%3C/svg%3E" />
  <style>
    :root {
      --ink: #0a0b0e;
      --panel: #111319;
      --raised: #171a23;
      --bezel: #0d0f14;
      --cap: #1b1e24;
      --cap-hi: #252933;
      --line: rgba(255,255,255,0.08);
      --line-hi: rgba(255,255,255,0.16);
      --fg: #f3f5f8;
      --muted: #9aa1ad;
      --dim: #666c78;
      --accent: #4c9dff;
      --live: #34d27b;
      --warn: #f5b33d;
      --fail: #f2545b;
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", system-ui, sans-serif;
    }
    * { box-sizing: border-box; }
    body { margin: 0; background: var(--ink); color: var(--fg); -webkit-font-smoothing: antialiased; user-select: none; -webkit-user-select: none; }
    input, textarea, .mono { user-select: text; -webkit-user-select: text; }
    button, input, select, textarea { font: inherit; color: inherit; }
    button {
      height: 34px; padding: 0 12px; border-radius: 10px;
      border: 1px solid var(--line); background: var(--raised);
      cursor: pointer; font-size: 12px; font-weight: 600;
      display: inline-flex; align-items: center; justify-content: center; gap: 6px;
      transition: background 0.14s ease, border-color 0.14s ease, transform 0.1s ease;
    }
    button:hover { background: var(--cap-hi); border-color: var(--line-hi); }
    button:active { transform: scale(0.97); }
    button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
    button.primary:hover { filter: brightness(1.08); background: var(--accent); }
    button.ghost { background: transparent; border-color: transparent; color: var(--muted); }
    button.ghost:hover { background: rgba(255,255,255,0.06); color: var(--fg); }
    button.danger-outline { background: transparent; color: var(--fail); border-color: rgba(242,84,91,0.35); }
    button.danger-outline:hover { background: rgba(242,84,91,0.12); }
    .mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }

    /* Minimal Top Bar */
    header {
      height: 60px; padding: 0 22px; background: var(--panel);
      border-bottom: 1px solid var(--line);
      display: flex; align-items: center; justify-content: space-between; gap: 16px;
    }
    .brand { display: flex; align-items: center; gap: 12px; }
    .logo-cap {
      width: 34px; height: 34px; border-radius: 10px; background: var(--cap-hi);
      border: 1px solid var(--line-hi); display: flex; align-items: center; justify-content: center;
    }
    .logo-grid { display: grid; grid-template-columns: repeat(3, 4px); gap: 2.5px; }
    .logo-dot { width: 4px; height: 4px; border-radius: 1px; background: var(--muted); }
    .logo-dot.center { background: var(--accent); }
    .brand h1 { margin: 0; font-size: 14px; font-weight: 700; letter-spacing: -0.2px; }
    .conn-pill {
      display: inline-flex; align-items: center; gap: 6px; margin-top: 2px;
      font-size: 11px; color: var(--muted);
    }
    .dot { width: 7px; height: 7px; border-radius: 999px; display: inline-block; }
    .toolbar { display: flex; align-items: center; gap: 8px; }
    .unsaved-dot {
      display: none; align-items: center; gap: 5px; font-size: 11px; font-weight: 600;
      color: var(--warn); background: rgba(245,179,61,0.12); padding: 4px 10px; border-radius: 999px;
    }
    .unsaved-dot.show { display: inline-flex; }

    /* Main Workspace */
    .workspace { display: grid; grid-template-columns: 1fr 390px; height: calc(100vh - 60px); }
    @media (max-width: 1024px) { .workspace { grid-template-columns: 1fr; height: auto; } }

    .canvas {
      padding: 20px 28px; display: flex; flex-direction: column; overflow-y: auto;
      background: radial-gradient(circle at 50% 0%, rgba(76,157,255,0.06), transparent 55%);
    }
    .canvas-top { display: flex; flex-direction: column; gap: 10px; }
    .bar-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
    .pill-group {
      display: flex; align-items: center; gap: 4px; padding: 3px; border-radius: 12px;
      background: rgba(255,255,255,0.03); border: 1px solid var(--line);
    }
    .pill-tab {
      height: 28px; padding: 0 11px; border-radius: 9px; border: 0;
      background: transparent; color: var(--muted); font-size: 12px; font-weight: 600;
    }
    .pill-tab:hover { color: var(--fg); background: rgba(255,255,255,0.05); }
    .pill-tab.active { background: var(--cap-hi); color: var(--fg); box-shadow: 0 2px 8px rgba(0,0,0,0.35); }
    .pill-tab .x-del { margin-left: 4px; opacity: 0.4; font-weight: 700; }
    .pill-tab .x-del:hover { opacity: 1; color: var(--fail); }
    .grid-sel {
      height: 28px; padding: 0 10px; border-radius: 9px; border: 1px solid var(--line);
      background: var(--raised); color: var(--fg); font-size: 12px; font-weight: 600;
    }
    .folder-bar {
      display: none; align-items: center; gap: 10px; padding: 7px 12px; border-radius: 11px;
      background: rgba(76,157,255,0.12); border: 1px solid rgba(76,157,255,0.3); font-size: 12px;
    }
    .folder-bar.open { display: flex; }

    /* Deck Grid */
    .bezel-wrap { flex: 1; display: flex; align-items: center; justify-content: center; padding: 20px 0; }
    .bezel-box { width: 100%; max-width: 820px; }
    .deck-grid { display: grid; gap: 12px; justify-content: center; }
    .slot-cell { min-width: 0; min-height: 0; position: relative; }
    .keycap-tile {
      width: 100%; height: 100%; border-radius: 20px; border: 1px solid rgba(255,255,255,0.09);
      border-top-color: rgba(255,255,255,0.18); border-bottom-width: 2.5px; border-bottom-color: rgba(0,0,0,0.55);
      padding: 8px; display: flex; flex-direction: column; align-items: center; justify-content: center;
      position: relative; overflow: hidden; cursor: pointer; color: var(--fg);
      box-shadow: 0 8px 18px -6px rgba(0,0,0,0.7);
      transition: transform 0.12s ease, border-color 0.14s ease, box-shadow 0.14s ease;
    }
    .keycap-tile:hover { border-color: rgba(255,255,255,0.24); transform: translateY(-1px); }
    .keycap-tile.selected { box-shadow: 0 0 0 2px var(--accent), 0 10px 24px -6px rgba(76,157,255,0.4); border-color: var(--accent); }
    .keycap-tile.empty {
      border: 1.5px dashed rgba(255,255,255,0.12); background: rgba(255,255,255,0.02);
      color: var(--dim); box-shadow: none;
    }
    .keycap-tile.empty:hover { border-color: rgba(76,157,255,0.55); color: var(--accent); background: rgba(76,157,255,0.06); }
    .keycap-tile.empty.selected { border-style: solid; border-color: var(--accent); color: var(--accent); background: rgba(76,157,255,0.08); }
    .keycap-tile.drop-over { box-shadow: 0 0 0 2px var(--warn); border-color: var(--warn); }
    .keycap-label { margin-top: 6px; width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; text-align: center; font-size: 11px; font-weight: 600; color: #e5e7eb; }
    .icon-badge { width: 38px; height: 38px; border-radius: 12px; display: flex; align-items: center; justify-content: center; font-size: 17px; }
    .icon-badge svg, .svg-ic { width: 20px; height: 20px; stroke: currentColor; fill: none; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
    .icon-badge.app-fallback { width: 66%; height: 66%; border-radius: 26%; }
    .icon-badge.app-fallback svg { width: 56%; height: 56%; }
    .keycap-tile.app-tile { padding: 0; }
    .app-img { width: 100%; height: 100%; border-radius: inherit; object-fit: cover; display: block; }
    .toggle-dot { position: absolute; right: 8px; top: 8px; width: 7px; height: 7px; border-radius: 999px; background: #4a5160; }
    .corner-mark { position: absolute; right: 8px; top: 6px; font-size: 11px; color: rgba(255,255,255,0.45); }
    .live-val { font-size: 20px; font-weight: 700; line-height: 1; }
    .resize-handle {
      position: absolute; right: 5px; bottom: 5px; width: 16px; height: 16px; border-radius: 5px;
      cursor: nwse-resize; display: flex; align-items: flex-end; justify-content: flex-end; padding: 2px;
      opacity: 0; transition: opacity 0.14s ease; z-index: 6;
    }
    .slot-cell:hover .resize-handle, .keycap-tile.selected .resize-handle { opacity: 0.9; }
    .resize-handle::after { content: ""; width: 7px; height: 7px; border-right: 2px solid rgba(255,255,255,0.7); border-bottom: 2px solid rgba(255,255,255,0.7); border-radius: 1px; }
    .resize-badge { position: absolute; top: 7px; left: 7px; padding: 2px 7px; border-radius: 999px; background: var(--accent); color: #fff; font-size: 10px; font-weight: 700; z-index: 7; }
    .w-cal-bar { width: 100%; background: #ff453a; color: #fff; font-size: 9px; font-weight: 800; padding: 3px 0; text-align: center; letter-spacing: 0.6px; }
    .w-vitals-bars { width: 100%; display: flex; flex-direction: column; gap: 4px; padding: 0 4px; }
    .w-vrow { display: flex; align-items: center; gap: 6px; font-size: 10px; font-weight: 700; }
    .w-vtrack { flex: 1; height: 5px; border-radius: 999px; background: rgba(255,255,255,0.12); overflow: hidden; }
    .w-vfill { height: 100%; border-radius: 999px; }

    .empty-banner {
      margin-top: 16px; padding: 14px 18px; border-radius: 16px; background: rgba(76,157,255,0.06);
      border: 1px dashed rgba(76,157,255,0.28); display: flex; align-items: center; justify-content: space-between; gap: 12px;
    }

    /* Visual Studio Sidebar */
    aside {
      background: var(--panel); border-left: 1px solid var(--line);
      display: flex; flex-direction: column; overflow: hidden;
    }
    .aside-scroll { flex: 1; overflow-y: auto; padding: 18px 20px 24px; display: flex; flex-direction: column; gap: 16px; }
    .empty-inspector {
      flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center;
      text-align: center; padding: 28px; color: var(--muted); gap: 12px;
    }
    .empty-inspector-ic {
      width: 54px; height: 54px; border-radius: 18px; background: rgba(255,255,255,0.04);
      border: 1px solid var(--line); display: flex; align-items: center; justify-content: center; color: var(--dim);
    }

    /* Live Preview Card */
    .preview-row { display: flex; align-items: center; gap: 14px; padding: 12px; border-radius: 16px; background: var(--bezel); border: 1px solid var(--line); }
    .preview-cap {
      width: 66px; height: 66px; flex-shrink: 0; border-radius: 16px; border: 1px solid rgba(255,255,255,0.14);
      display: flex; flex-direction: column; align-items: center; justify-content: center; overflow: hidden; position: relative;
      padding: 6px;
    }
    .preview-meta { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
    .label-input {
      width: 100%; border: 0; border-radius: 9px; padding: 8px 10px;
      background: var(--raised); color: var(--fg); font-size: 13px; font-weight: 600;
    }
    .label-input:focus, .clean-input:focus, .clean-textarea:focus { outline: 2px solid rgba(76,157,255,0.65); }
    .clean-input, .clean-textarea, .clean-select {
      width: 100%; border: 1px solid var(--line); border-radius: 10px; padding: 8px 10px;
      background: var(--bezel); color: var(--fg); font-size: 12.5px;
    }

    .sec-title { font-size: 11px; font-weight: 700; color: var(--muted); text-transform: uppercase; letter-spacing: 0.7px; margin-bottom: 8px; display: block; }

    /* Visual Action Picker Grid */
    .action-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
    .act-card {
      height: 54px; padding: 6px 4px; border-radius: 11px; background: var(--raised); border: 1px solid var(--line);
      flex-direction: column; gap: 4px; font-size: 10.5px; font-weight: 600; color: var(--muted);
    }
    .act-card:hover { color: var(--fg); background: var(--cap-hi); }
    .act-card.active { background: rgba(76,157,255,0.16); border-color: var(--accent); color: #fff; }
    .act-card svg { width: 16px; height: 16px; stroke: currentColor; fill: none; stroke-width: 2; }

    /* Visual Option Pills */
    .choice-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px; }
    .choice-pill {
      height: 36px; padding: 0 10px; border-radius: 10px; background: var(--raised); border: 1px solid var(--line);
      justify-content: flex-start; font-size: 12px; color: var(--muted);
    }
    .choice-pill.active { background: rgba(76,157,255,0.16); border-color: var(--accent); color: #fff; }

    /* Visual App Picker */
    .app-picker-list {
      max-height: 170px; overflow-y: auto; display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px;
      margin-top: 6px; padding-right: 2px;
    }
    .app-pick-item {
      height: 40px; padding: 0 8px; border-radius: 10px; background: var(--raised); border: 1px solid var(--line);
      justify-content: flex-start; gap: 8px; font-size: 11.5px; color: var(--fg); overflow: hidden;
    }
    .app-pick-item.active { border-color: var(--accent); background: rgba(76,157,255,0.16); }
    .app-pick-item img { width: 22px; height: 22px; border-radius: 6px; flex-shrink: 0; object-fit: cover; }
    .app-pick-item span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

    /* Visual Icon Gallery + Color Swatches */
    .icon-gallery { display: grid; grid-template-columns: repeat(7, 1fr); gap: 5px; }
    .ic-btn {
      height: 34px; padding: 0; border-radius: 9px; background: var(--raised); border: 1px solid var(--line); color: var(--muted);
    }
    .ic-btn.active { border-color: var(--accent); background: rgba(76,157,255,0.18); color: #fff; }
    .ic-btn svg { width: 16px; height: 16px; stroke: currentColor; fill: none; stroke-width: 2; }

    .swatch-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
    .swatch {
      width: 24px; height: 24px; min-width: 24px; padding: 0; border-radius: 999px;
      border: 2px solid rgba(255,255,255,0.14);
    }
    .swatch.active { box-shadow: 0 0 0 2px var(--accent); border-color: #fff; }
    .custom-color-wrap { width: 24px; height: 24px; border-radius: 999px; overflow: hidden; border: 2px solid var(--line-hi); position: relative; }
    .custom-color-wrap input { position: absolute; inset: -6px; width: 36px; height: 36px; border: 0; padding: 0; cursor: pointer; background: transparent; }

    /* Visual Size Selector */
    .span-row { display: flex; gap: 6px; }
    .span-btn { flex: 1; height: 32px; border-radius: 9px; font-size: 11px; color: var(--muted); }
    .span-btn.active { background: rgba(76,157,255,0.18); border-color: var(--accent); color: #fff; }

    /* Recorder Box */
    .rec-box {
      display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 11px;
      background: var(--bezel); border: 1px solid var(--line);
    }
    .rec-btn { height: 30px; padding: 0 12px; border-radius: 8px; font-size: 11px; flex-shrink: 0; }
    .rec-btn.recording { background: var(--fail); border-color: var(--fail); color: #fff; }

    .aside-footer {
      padding: 12px 20px; border-top: 1px solid var(--line); background: var(--panel);
      display: flex; gap: 8px;
    }

    /* Modals */
    .modal-backdrop {
      position: fixed; inset: 0; background: rgba(4,6,10,0.78); backdrop-filter: blur(8px);
      display: none; align-items: center; justify-content: center; z-index: 60; padding: 24px;
    }
    .modal-backdrop.open { display: flex; }
    .modal-card {
      width: 100%; max-width: 760px; max-height: 86vh; overflow-y: auto; border-radius: 20px;
      background: #14171f; border: 1px solid rgba(255,255,255,0.12); padding: 22px;
      box-shadow: 0 24px 60px rgba(0,0,0,0.72);
    }
    .tpl-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(310px, 1fr)); gap: 12px; margin-top: 16px; }
    .tpl-card { background: #1b1f29; border: 1px solid var(--line); border-radius: 16px; padding: 15px; display: flex; flex-direction: column; gap: 10px; }
    .tpl-head { display: flex; align-items: center; gap: 12px; }
    .tpl-icon { width: 40px; height: 40px; border-radius: 12px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
    .tpl-icon svg { width: 20px; height: 20px; stroke: currentColor; fill: none; stroke-width: 2; }
    .tpl-actions { display: flex; gap: 8px; flex-wrap: wrap; }
    .tpl-actions button { height: 30px; padding: 0 11px; font-size: 11px; border-radius: 8px; }

    .settings-sec { padding: 14px 0; border-bottom: 1px solid var(--line); }
    .settings-sec:last-child { border-bottom: 0; }
    .dev-item { display: flex; align-items: center; gap: 12px; padding: 8px 0; }
  </style>
</head>
<body>
<header>
  <div class="brand">
    <span class="logo-cap" style="padding:0; background:transparent; border:0; box-shadow:none;">
      <svg viewBox="0 0 1024 1024" width="36" height="36" style="display:block; border-radius:9px;">
        <defs>
          <linearGradient id="tdBg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#070B22"/><stop offset="1" stop-color="#040716"/></linearGradient>
          <linearGradient id="tdKey" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2E2C5E"/><stop offset="1" stop-color="#14203A"/></linearGradient>
          <linearGradient id="tdRim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8B5CF6"/><stop offset="1" stop-color="#22D3EE"/></linearGradient>
          <linearGradient id="tdAct" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8B2CF5"/><stop offset="0.5" stop-color="#3B6BFF"/><stop offset="1" stop-color="#06D6F5"/></linearGradient>
          <g id="tdIdle"><rect width="216" height="216" rx="52" fill="url(#tdKey)"/><rect x="3" y="3" width="210" height="210" rx="49" fill="none" stroke="url(#tdRim)" stroke-width="6"/></g>
        </defs>
        <rect x="12" y="12" width="1000" height="1000" rx="230" fill="url(#tdBg)"/>
        <use href="#tdIdle" x="159" y="163"/><use href="#tdIdle" x="404" y="163"/><use href="#tdIdle" x="649" y="163"/>
        <use href="#tdIdle" x="159" y="408"/><use href="#tdIdle" x="649" y="408"/>
        <use href="#tdIdle" x="159" y="653"/><use href="#tdIdle" x="404" y="653"/><use href="#tdIdle" x="649" y="653"/>
        <rect x="404" y="408" width="216" height="216" rx="52" fill="url(#tdAct)"/>
        <g stroke="#FFFFFF" stroke-width="18" stroke-linecap="round"><line x1="589" y1="336" x2="577" y2="376"/><line x1="645" y1="372" x2="613" y2="399"/><line x1="670" y1="425" x2="634" y2="437"/></g>
        <line x1="520" y1="530" x2="598" y2="708" stroke="#FFFFFF" stroke-width="58" stroke-linecap="round"/>
        <line x1="606" y1="612" x2="650" y2="712" stroke="#E4E6F5" stroke-width="60" stroke-linecap="round"/>
      </svg>
    </span>
    <div>
      <h1>TapDeck Companion</h1>
      <span id="connLine" class="conn-pill"><span class="dot" style="background:var(--dim)"></span> Connecting…</span>
    </div>
  </div>
  <div class="toolbar">
    <span id="unsavedFlag" class="unsaved-dot"><span class="dot" style="background:var(--warn)"></span> Unsaved</span>
    <button onclick="openQrModal()" title="Pair Phone via QR">Pair Phone</button>
    <button onclick="openWidgetsModal()">+ Apple Widgets</button>
    <button onclick="openTemplatesModal()">Templates</button>
    <button onclick="openSettingsModal()" title="Settings, Pairing & Auto-Switch">Settings</button>
    <button id="syncBtn" class="primary" onclick="saveAndSync()">Save & Sync</button>
  </div>
</header>

<div class="workspace">
  <section class="canvas">
    <div class="canvas-top">
      <div class="bar-row">
        <div id="profileTabs" class="pill-group"></div>
        <button class="ghost" onclick="addProfile()">+ Profile</button>
        <div style="width:1px; height:18px; background:var(--line); margin:0 4px;"></div>
        <div id="pageTabs" class="pill-group"></div>
        <button class="ghost" onclick="addPage()">+ Page</button>
        <select id="gridSizeSelect" class="grid-sel mono" style="margin-left:auto;" onchange="changeGridSize()">
          <option value="3x6">3×6</option>
          <option value="3x5">3×5</option>
          <option value="4x6">4×6</option>
          <option value="5x8">5×8</option>
        </select>
        <button class="danger-outline" style="height:28px; padding:0 10px; font-size:11px;" onclick="clearCurrentPage()">Clear</button>
      </div>
      <div id="folderBar" class="folder-bar">
        <button style="height:26px; padding:0 10px; font-size:11px;" onclick="popFolder()">← Back</button>
        <span id="folderBarTitle" style="font-weight:600;"></span>
      </div>
    </div>

    <div class="bezel-wrap">
      <div class="bezel-box">
        <div id="deckGrid" class="deck-grid"></div>
        <div id="emptyBanner" class="empty-banner" style="display:none;">
          <div>
            <div style="font-size:13px; font-weight:600;">Blank Canvas</div>
            <div style="font-size:12px; color:var(--muted);">Click any + tile to design a button, add Apple Widgets, or pick a Starter Template.</div>
          </div>
          <div style="display:flex; gap:8px; flex-shrink:0;">
            <button onclick="openWidgetsModal()">+ Apple Widgets</button>
            <button class="primary" onclick="openTemplatesModal()">Browse Templates</button>
          </div>
        </div>
      </div>
    </div>
    <p id="statusNote" style="margin:0; text-align:center; font-size:12px; color:var(--dim);">
      Click any tile to edit · Drag tiles to reorder · Drag bottom-right corner to resize
    </p>
  </section>

  <aside>
    <div id="emptyInspector" class="empty-inspector">
      <div class="empty-inspector-ic">
        <svg class="svg-ic" viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>
      </div>
      <div style="font-size:14px; font-weight:700; color:var(--fg);">Select a Tile</div>
      <div style="font-size:12px; line-height:1.5;">Click any slot on the grid to visually pick an action, app icon, Apple widget, or tile size.</div>
    </div>

    <div id="inspectorBody" style="display:none; flex:1; flex-direction:column; overflow:hidden;">
      <div class="aside-scroll">
        <!-- Live Preview + Label -->
        <div class="preview-row">
          <div id="livePreviewCap" class="preview-cap"></div>
          <div class="preview-meta">
            <span id="inspectorTitle" style="font-size:11px; color:var(--muted); font-weight:600;">Slot 1</span>
            <input id="btnLabel" class="label-input" placeholder="Button label" oninput="draft.customLabel=Boolean(this.value.trim()); updateLivePreview(); markDirty()" />
          </div>
        </div>

        <!-- Visual Action Type Grid -->
        <div>
          <span class="sec-title">Action</span>
          <div id="actionTypeGrid" class="action-grid"></div>
        </div>

        <!-- Contextual Action Visual Editor -->
        <div id="actionFields"></div>

        <!-- Visual Icon & Color Section -->
        <div id="appearanceSection">
          <span class="sec-title">Icon & Color</span>
          <div id="iconGallery" class="icon-gallery"></div>
          <div style="display:flex; gap:6px; margin-top:8px; align-items:center;">
            <input id="btnIconVal" class="clean-input mono" style="flex:1; padding:6px 8px; font-size:11px;" placeholder="Icon name or emoji" oninput="onManualIconInput()" />
            <input id="iconImageFile" type="file" accept="image/*" style="display:none" onchange="handleIconImageUpload(event)" />
            <button type="button" style="height:31px; padding:0 10px; font-size:11px;" onclick="document.getElementById('iconImageFile').click()">Image…</button>
          </div>
          <div id="colorSwatches" class="swatch-row" style="margin-top:10px;"></div>
        </div>

        <!-- Visual Tile Size -->
        <div>
          <span class="sec-title">Tile Size</span>
          <div id="spanRow" class="span-row">
            <button type="button" class="span-btn" onclick="setSpanPreset(1,1)">1×1</button>
            <button type="button" class="span-btn" onclick="setSpanPreset(1,2)">1×2</button>
            <button type="button" class="span-btn" onclick="setSpanPreset(2,1)">2×1</button>
            <button type="button" class="span-btn" onclick="setSpanPreset(2,2)">2×2</button>
            <button type="button" class="span-btn" onclick="setSpanPreset(1,3)">1×3</button>
          </div>
        </div>

        <!-- Optional Long-Press -->
        <div>
          <button type="button" id="lpToggleBtn" class="ghost" style="height:28px; padding:0 6px; font-size:11px;" onclick="toggleLongPressSection()">+ Long-press action</button>
          <div id="lpFieldsBox" style="display:none; margin-top:8px; display:none; flex-direction:column; gap:6px;">
            <select id="lpActionType" class="clean-select" onchange="markDirty()">
              <option value="">None</option>
              <option value="hotkey">Hotkey</option>
              <option value="media">Media</option>
              <option value="system">System</option>
              <option value="open_target">URL / File</option>
              <option value="type_text">Type Text</option>
              <option value="switch_app">Switch App</option>
              <option value="run_script">Script ID</option>
            </select>
            <input id="lpActionVal" class="clean-input mono" placeholder="e.g. cmd+q or https://..." oninput="markDirty()" />
          </div>
        </div>
      </div>

      <div class="aside-footer">
        <button class="primary" style="flex:1; height:38px;" onclick="applyButtonEdit()">Apply Tile</button>
        <button class="danger-outline" style="height:38px; padding:0 14px;" onclick="deleteSelectedButton()">Delete</button>
      </div>
    </div>
  </aside>
</div>

<!-- Templates Modal -->
<div id="tplBackdrop" class="modal-backdrop" onclick="if(event.target===this) closeModal('tplBackdrop')">
  <div class="modal-card">
    <div style="display:flex; align-items:center; justify-content:space-between; gap:12px;">
      <div>
        <h2 style="margin:0; font-size:17px;">Templates & Creative Panels</h2>
        <p style="margin:4px 0 0; font-size:12px; color:var(--muted);">Load app-specific panels (Photoshop, After Effects, DaVinci...) or add manual shortcuts.</p>
      </div>
      <button onclick="closeModal('tplBackdrop')">Close</button>
    </div>
    <div id="tplFilterRow" class="pill-group" style="margin-top:12px; width:fit-content;">
      <button type="button" class="pill-tab active" onclick="setTplFilter('all', this)">All</button>
      <button type="button" class="pill-tab" onclick="setTplFilter('creative', this)">Creative Apps</button>
      <button type="button" class="pill-tab" onclick="setTplFilter('general', this)">General</button>
      <button type="button" class="pill-tab" onclick="setTplFilter('manual', this)">+ Manual Shortcut</button>
    </div>
    <div id="tplGrid" class="tpl-grid"></div>
    <div id="manualShortcutPanel" style="display:none; margin-top:16px; padding:16px; border-radius:16px; background:#1b1f29; border:1px solid var(--line); flex-direction:column; gap:12px;">
      <div style="font-size:14px; font-weight:700;">Add Manual Shortcut to Current Page</div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
        <div>
          <span class="sec-title">Shortcut Label</span>
          <input id="manLabel" class="clean-input" placeholder="e.g. Liquify, Easy Ease, Blade" />
        </div>
        <div>
          <span class="sec-title">Target Key</span>
          <div class="rec-box" style="padding:4px 6px;">
            <input id="manKey" class="clean-input mono" style="border:0; background:transparent; padding:4px;" placeholder="x, space, f9, [" />
            <button id="manRecBtn" type="button" class="rec-btn" onclick="toggleManualRecord()">Record</button>
          </div>
        </div>
      </div>
      <div>
        <span class="sec-title">Modifiers</span>
        <div id="manMods" style="display:flex; gap:6px; flex-wrap:wrap;">
          <button type="button" class="span-btn" data-mod="cmd" onclick="this.classList.toggle('active')">⌘ Cmd</button>
          <button type="button" class="span-btn" data-mod="ctrl" onclick="this.classList.toggle('active')">⌃ Ctrl</button>
          <button type="button" class="span-btn" data-mod="alt" onclick="this.classList.toggle('active')">⌥ Alt</button>
          <button type="button" class="span-btn" data-mod="shift" onclick="this.classList.toggle('active')">⇧ Shift</button>
        </div>
      </div>
      <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; margin-top:4px;">
        <span id="manStatus" style="font-size:12px; color:var(--live);"></span>
        <button type="button" class="primary" onclick="addManualShortcutTile()">+ Add Shortcut to Page</button>
      </div>
    </div>
  </div>
</div>

<!-- Apple Widgets Modal -->
<div id="widgetBackdrop" class="modal-backdrop" onclick="if(event.target===this) closeModal('widgetBackdrop')">
  <div class="modal-card">
    <div style="display:flex; align-items:center; justify-content:space-between;">
      <div>
        <h2 style="margin:0; font-size:17px;">Apple-Style Widget Library</h2>
        <p style="margin:4px 0 0; font-size:12px; color:var(--muted);">Insert live Apple-style widgets onto your page and drag corners to resize.</p>
      </div>
      <button onclick="closeModal('widgetBackdrop')">Close</button>
    </div>
    <div id="widgetCatPills" class="choice-grid" style="margin-top:10px;"></div>
    <div id="widgetGrid" class="tpl-grid"></div>
  </div>
</div>

<!-- Settings Modal -->
<div id="settingsBackdrop" class="modal-backdrop" onclick="if(event.target===this) closeModal('settingsBackdrop')">
  <div class="modal-card" style="max-width:600px;">
    <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:8px;">
      <h2 style="margin:0; font-size:17px;">Deck Settings</h2>
      <button onclick="closeModal('settingsBackdrop')">Close</button>
    </div>

    <div class="settings-sec">
      <span class="sec-title" id="autoSwitchTitle">Auto-Switch Profile on Active App</span>
      <p style="margin:0 0 8px; font-size:12px; color:var(--muted);">Click installed apps that should automatically switch your phone to the active profile.</p>
      <input id="settingsAppSearch" class="clean-input" style="margin-bottom:8px;" placeholder="Search all installed apps…" oninput="renderSettingsAppLinks(this.value)" />
      <div id="settingsAppLinks" class="app-picker-list" style="max-height:190px;"></div>
    </div>

    <div class="settings-sec">
      <span class="sec-title">Companion & Backup</span>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <button onclick="openQrModal()">Show Pairing QR</button>
        <button id="autostartBtn" onclick="toggleAutostart()">Autostart: ...</button>
        <button onclick="exportConfig()">Export JSON</button>
        <button onclick="document.getElementById('importFile').click()">Import JSON</button>
        <input id="importFile" type="file" accept="application/json" style="display:none" onchange="importConfig(event)" />
      </div>
    </div>

    <div class="settings-sec">
      <span class="sec-title">Cloudflare Workers Relay (Remote Access)</span>
      <p style="margin:0 0 8px; font-size:12px; color:var(--muted);">Deploy <span class="mono">/relay</span> to Cloudflare Workers so your phone can connect from anywhere over 5G or another Wi-Fi.</p>
      <div style="display:flex; gap:8px; align-items:center; margin-bottom:8px;">
        <input id="relayUrlInput" class="clean-input mono" style="flex:1;" placeholder="https://tapdeck.dpdns.org" />
        <button id="relayToggleBtn" onclick="saveRelaySettings(true)">Enable & Connect</button>
      </div>
      <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap;">
        <span id="relayStatusLine" style="font-size:12px; color:var(--muted);">Relay: Disabled</span>
        <div style="display:flex; gap:6px;">
          <button onclick="saveRelaySettings(false)">Disable</button>
          <button onclick="refreshRelayStatus()">Refresh</button>
        </div>
      </div>
    </div>

    <div class="settings-sec">
      <span class="sec-title">Paired Phones</span>
      <div id="devicesList"></div>
    </div>
  </div>
</div>

<!-- Native In-App Pairing QR Modal -->
<div id="qrBackdrop" class="modal-backdrop" onclick="if(event.target===this) closeModal('qrBackdrop')">
  <div class="modal-card" style="max-width:440px; align-items:center; text-align:center;">
    <div style="display:flex; width:100%; align-items:center; justify-content:space-between;">
      <h2 style="margin:0; font-size:17px;">Pair Your Phone</h2>
      <button onclick="closeModal('qrBackdrop')">Close</button>
    </div>
    <p style="margin:0; font-size:12px; color:var(--muted);">Open TapDeck on your phone and scan this QR code.</p>
    <div id="qrSvgWrap" style="width:240px;height:240px;background:#fff;border-radius:16px;padding:14px;display:flex;align-items:center;justify-content:center;margin:4px 0;"></div>
    <div style="width:100%; background:var(--raised); border:1px solid var(--line); border-radius:12px; padding:10px 12px; text-align:left; font-size:12px;">
      <div style="color:var(--dim); font-size:10px; font-weight:700; text-transform:uppercase; margin-bottom:2px;">WebSocket Address</div>
      <div id="qrWsUrl" class="mono" style="color:var(--fg); word-break:break-all; margin-bottom:8px;"></div>
      <div id="qrRelayWrap" style="display:none; margin-bottom:8px;">
        <div style="color:var(--dim); font-size:10px; font-weight:700; text-transform:uppercase; margin-bottom:2px;">Cloudflare Relay Address</div>
        <div id="qrRelayUrl" class="mono" style="color:var(--live); word-break:break-all;"></div>
      </div>
      <div style="color:var(--dim); font-size:10px; font-weight:700; text-transform:uppercase; margin-bottom:2px;">Pairing Token</div>
      <div id="qrToken" class="mono" style="color:var(--accent); word-break:break-all;"></div>
    </div>
  </div>
</div>

<!-- In-App Input / Confirm / Notice Dialog (avoids native WebView prompt/alert crashes) -->
<div id="dialogBackdrop" class="modal-backdrop" onclick="if(event.target===this) closeStudioDialog(null)">
  <div class="modal-card" style="max-width:380px; gap:12px;">
    <h2 id="dialogTitle" style="margin:0; font-size:16px;"></h2>
    <p id="dialogMessage" style="margin:0; font-size:12.5px; color:var(--muted); display:none;"></p>
    <input id="dialogInput" class="clean-input" style="display:none;" onkeydown="if(event.key==='Enter'){event.preventDefault();confirmStudioDialog();}else if(event.key==='Escape'){closeStudioDialog(null);}" />
    <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:4px;">
      <button id="dialogCancelBtn" onclick="closeStudioDialog(null)">Cancel</button>
      <button id="dialogOkBtn" class="primary" onclick="confirmStudioDialog()">OK</button>
    </div>
  </div>
</div>

<script>
const SVG_ICONS = {
  apps: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  keyboard: '<rect x="2" y="5" width="20" height="14" rx="2"/><line x1="6" y1="10" x2="6" y2="10"/><line x1="10" y1="10" x2="10" y2="10"/><line x1="14" y1="10" x2="14" y2="10"/><line x1="18" y1="10" x2="18" y2="10"/><line x1="7" y1="15" x2="17" y2="15"/>',
  play_arrow: '<polygon points="6 3 20 12 6 21 6 3"/>',
  skip_next: '<polygon points="5 4 15 12 5 20 5 4"/><line x1="19" y1="5" x2="19" y2="19"/>',
  skip_previous: '<polygon points="19 20 9 12 19 4 19 20"/><line x1="5" y1="19" x2="5" y2="5"/>',
  volume_up: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>',
  volume_down: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/>',
  volume_off: '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="22" y1="9" x2="16" y2="15"/><line x1="16" y1="9" x2="22" y2="15"/>',
  tune: '<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/>',
  content_copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  content_paste: '<path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><rect x="8" y="2" width="8" height="4" rx="1"/>',
  undo: '<path d="M3 7v6h6"/><path d="M21 17a9 9 0 0 0-9-9 9 9 0 0 0-6 2.3L3 13"/>',
  screenshot_monitor: '<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z"/><circle cx="12" cy="13" r="3"/>',
  mic: '<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" y1="19" x2="12" y2="22"/>',
  mic_off: '<line x1="2" y1="2" x2="22" y2="22"/><path d="M18.89 13.23A7.12 7.12 0 0 0 19 12v-2"/><path d="M5 10v2a7 7 0 0 0 12 5"/><path d="M15 9.34V5a3 3 0 0 0-5.68-1.33"/><line x1="12" y1="19" x2="12" y2="22"/>',
  notifications: '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
  do_not_disturb_on: '<path d="M8.7 3A6 6 0 0 1 18 8a21.3 21.3 0 0 0 .6 5"/><path d="M17 17H3s3-2 3-9a4.67 4.67 0 0 1 .3-1.7"/><line x1="2" y1="2" x2="22" y2="22"/>',
  lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  light_mode: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
  dark_mode: '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
  bolt: '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
  folder: '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
  terminal: '<polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>',
  save: '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/>',
  code: '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
  search: '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
  home: '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  open_in_new: '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/>',
  chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  dashboard: '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
  music_note: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
  edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4L16.5 3.5z"/>',
  monitoring: '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
  schedule: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
  calendar_today: '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
  brush: '<path d="M9.06 11.9l8.07-8.06a2.85 2.85 0 1 1 4.03 4.03l-8.06 8.08"/><path d="M7.07 14.94c-1.66 0-3 1.35-3 3.02 0 1.33-2.5 1.52-2 2.02 1.08 1.1 2.49 2.02 4 2.02 2.2 0 4-1.8 4-4.04a3.01 3.01 0 0 0-3-3.02z"/>',
  auto_fix_high: '<path d="M15 4V2"/><path d="M15 16v-2"/><path d="M8 9h2"/><path d="M20 9h2"/><path d="M17.8 11.8L19 13"/><path d="M15 9h0"/><path d="M17.8 6.2L19 5"/><path d="M3 21l9-9"/><path d="M12.2 6.2L11 5"/>',
  movie: '<rect x="2" y="2" width="20" height="20" rx="2"/><line x1="7" y1="2" x2="7" y2="22"/><line x1="17" y1="2" x2="17" y2="22"/><line x1="2" y1="12" x2="22" y2="12"/><line x1="2" y1="7" x2="7" y2="7"/><line x1="2" y1="17" x2="7" y2="17"/><line x1="17" y1="17" x2="22" y2="17"/><line x1="17" y1="7" x2="22" y2="7"/>',
  theaters: '<rect x="3" y="3" width="18" height="18" rx="2"/><line x1="8" y1="3" x2="8" y2="21"/><line x1="16" y1="3" x2="16" y2="21"/><line x1="3" y1="9" x2="8" y2="9"/><line x1="3" y1="15" x2="8" y2="15"/><line x1="16" y1="9" x2="21" y2="9"/><line x1="16" y1="15" x2="21" y2="15"/>',
  view_in_ar: '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>',
  design_services: '<path d="M2 12l10 10 10-10-10-10z"/><circle cx="12" cy="12" r="3"/>',
  layers: '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
  content_cut: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><line x1="20" y1="4" x2="8.12" y2="15.88"/><line x1="14.47" y1="14.48" x2="20" y2="20"/><line x1="8.12" y1="8.12" x2="12" y2="12"/>',
  transform: '<polyline points="17 1 21 5 17 9"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><polyline points="7 23 3 19 7 15"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/>',
  palette: '<circle cx="13.5" cy="6.5" r=".5"/><circle cx="17.5" cy="10.5" r=".5"/><circle cx="8.5" cy="7.5" r=".5"/><circle cx="6.5" cy="12.5" r=".5"/><path d="M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554C21.965 6.012 17.461 2 12 2z"/>',
  crop: '<path d="M6.13 1L6 16a2 2 0 0 0 2 2h15"/><path d="M1 6.13L16 6a2 2 0 0 1 2 2v15"/>',
  text_fields: '<polyline points="4 7 4 4 20 4 20 7"/><line x1="9" y1="20" x2="15" y2="20"/><line x1="12" y1="4" x2="12" y2="20"/>',
  pause: '<rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/>',
  bookmark: '<path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
  loop: '<polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>',
  delete: '<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
  visibility: '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>',
  pan_tool: '<path d="M3 3l7.07 16.97 2.51-7.39 7.39-2.51L3 3z"/>',
  create: '<path d="M12 19l7-7 3 3-7 7-3-3z"/><path d="M18 13l-1.5-7.5L2 2l3.5 14.5L13 18l5-5z"/>',
  colorize: '<path d="M2 22l1-1h3l9-9"/><path d="M3 21v-3l9-9"/><path d="M15 6l3.4-3.4a2.1 2.1 0 1 1 3 3L18 9"/>',
  zoom_in: '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="11" y1="8" x2="11" y2="14"/><line x1="8" y1="11" x2="14" y2="11"/>',
  grid_on: '<rect x="3" y="3" width="18" height="18" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/><line x1="3" y1="15" x2="21" y2="15"/><line x1="9" y1="3" x2="9" y2="21"/><line x1="15" y1="3" x2="15" y2="21"/>',
  camera_alt: '<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/>',
  animation: '<circle cx="12" cy="12" r="9"/><path d="M8 12h8"/>',
  timeline: '<line x1="3" y1="12" x2="21" y2="12"/><circle cx="8" cy="12" r="2"/><circle cx="16" cy="12" r="2"/>',
  add: '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
  remove: '<line x1="5" y1="12" x2="19" y2="12"/>',
  public: '<circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
  timer: '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2.5"/><path d="M9 2h6"/><line x1="12" y1="2" x2="12" y2="5"/>',
  wifi: '<path d="M5 12.55a11 11 0 0 1 14.08 0"/><path d="M1.42 9a16 16 0 0 1 21.16 0"/><path d="M8.53 16.11a6 6 0 0 1 6.95 0"/><line x1="12" y1="20" x2="12.01" y2="20"/>',
  storage: '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/>',
  battery: '<rect x="2" y="7" width="18" height="10" rx="2"/><line x1="22" y1="11" x2="22" y2="13"/><rect x="5" y="10" width="10" height="4" rx="1"/>',
  memory: '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><line x1="9" y1="1" x2="9" y2="4"/><line x1="15" y1="1" x2="15" y2="4"/><line x1="9" y1="20" x2="9" y2="23"/><line x1="15" y1="20" x2="15" y2="23"/><line x1="20" y1="9" x2="23" y2="9"/><line x1="20" y1="14" x2="23" y2="14"/><line x1="1" y1="9" x2="4" y2="9"/><line x1="1" y1="14" x2="4" y2="14"/>',
  wb_sunny: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
  counter: '<rect x="3" y="3" width="18" height="18" rx="4"/><line x1="12" y1="8" x2="12" y2="16"/><line x1="8" y1="12" x2="16" y2="12"/>',
  tune: '<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/>',
  smart_button: '<circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="9"/>',
  default: '<circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="9"/>',
};

const ICON_GALLERY = [
  'smart_button','apps','keyboard','play_arrow','skip_next','skip_previous',
  'volume_up','volume_off','tune','content_copy','content_paste','undo',
  'screenshot_monitor','mic','mic_off','notifications','do_not_disturb_on',
  'lock','light_mode','dark_mode','wifi','bolt','folder','terminal',
  'open_in_new','chat','schedule','timer','monitoring','storage','search'
];

const SYSTEM_PRESETS = {
  lock_screen: { label: 'Lock Screen', icon: 'lock' },
  sleep: { label: 'Sleep', icon: 'dark_mode' },
  screenshot: { label: 'Screenshot', icon: 'screenshot_monitor' },
  show_desktop: { label: 'Show Desktop', icon: 'dashboard' },
  toggle_mic: { label: 'Toggle Mic', icon: 'mic' },
  toggle_wifi: { label: 'Wi-Fi', icon: 'wifi' },
};

const TOGGLE_PRESETS = {
  local: { label: 'Toggle', icon: 'bolt', onLabel: 'Active', onIcon: 'bolt' },
  mic_mute: { label: 'Mic Live', icon: 'mic', onLabel: 'Mic Muted', onIcon: 'mic_off' },
  speaker_mute: { label: 'Audio On', icon: 'volume_up', onLabel: 'Muted', onIcon: 'volume_off' },
  dnd: { label: 'Focus Off', icon: 'notifications', onLabel: 'Focus On', onIcon: 'do_not_disturb_on' },
  dark_mode: { label: 'Light Mode', icon: 'light_mode', onLabel: 'Dark Mode', onIcon: 'dark_mode' },
};

const MEDIA_PRESETS = {
  play_pause: { label: 'Play / Pause', icon: 'play_arrow' },
  next: { label: 'Next', icon: 'skip_next' },
  previous: { label: 'Previous', icon: 'skip_previous' },
  volume_up: { label: 'Vol +', icon: 'volume_up' },
  volume_down: { label: 'Vol −', icon: 'volume_down' },
  volume_mute: { label: 'Mute', icon: 'volume_off' },
  set_volume: { label: 'Volume', icon: 'tune' },
};

const LIVE_PRESETS = {
  clock: { label: 'Clock', icon: 'schedule' },
  world_clock: { label: 'World Clock', icon: 'public' },
  calendar: { label: 'Calendar', icon: 'calendar_today' },
  pomodoro: { label: 'Focus 25m', icon: 'timer' },
  stopwatch: { label: 'Stopwatch', icon: 'timer' },
  counter: { label: 'Counter', icon: 'counter' },
  now_playing: { label: 'Now Playing', icon: 'music_note' },
  audio_hud: { label: 'Audio HUD', icon: 'volume_up' },
  weather: { label: 'Weather', icon: 'wb_sunny' },
  system_vitals: { label: 'System Vitals', icon: 'monitoring' },
  network: { label: 'Network', icon: 'wifi' },
  storage: { label: 'Storage', icon: 'storage' },
  battery: { label: 'Battery', icon: 'battery' },
  uptime: { label: 'Uptime', icon: 'memory' },
  cpu: { label: 'CPU %', icon: 'monitoring' },
  ram: { label: 'RAM %', icon: 'memory' },
};

function inferActionMeta(type, params) {
  const p = params || {};
  if (type === 'switch_app') return { label: p.name || 'Switch App', icon: 'apps' };
  if (type === 'hotkey') return { label: Array.isArray(p.keys) && p.keys.length ? p.keys.join('+').toUpperCase() : 'Hotkey', icon: 'keyboard' };
  if (type === 'media') return MEDIA_PRESETS[p.command || 'play_pause'] || MEDIA_PRESETS.play_pause;
  if (type === 'system') return SYSTEM_PRESETS[p.command || 'lock_screen'] || SYSTEM_PRESETS.lock_screen;
  if (type === 'toggle_state') return TOGGLE_PRESETS[p.source || 'local'] || TOGGLE_PRESETS.local;
  if (type === 'live_info') return LIVE_PRESETS[p.metric || 'clock'] || LIVE_PRESETS.clock;
  if (type === 'type_text') return { label: 'Snippet', icon: 'chat' };
  if (type === 'open_target') return { label: 'Open URL', icon: 'open_in_new' };
  if (type === 'macro') return { label: 'Macro', icon: 'bolt' };
  if (type === 'folder') return { label: p.title || 'Folder', icon: 'folder' };
  if (type === 'page_switch') return { label: (p.direction === 'prev' ? 'Prev Page' : 'Next Page'), icon: 'dashboard' };
  if (type === 'run_script') return { label: p.scriptId || 'Script', icon: 'terminal' };
  return { label: 'Key', icon: 'smart_button' };
}

const ACTION_CARDS = [
  { id: 'switch_app', label: 'App', ic: 'apps' },
  { id: 'hotkey', label: 'Hotkey', ic: 'keyboard' },
  { id: 'media', label: 'Media', ic: 'music_note' },
  { id: 'system', label: 'System', ic: 'lock' },
  { id: 'toggle_state', label: 'Toggle', ic: 'dark_mode' },
  { id: 'live_info', label: 'Widget', ic: 'monitoring' },
  { id: 'open_target', label: 'URL/File', ic: 'open_in_new' },
  { id: 'type_text', label: 'Snippet', ic: 'chat' },
  { id: 'macro', label: 'Macro', ic: 'bolt' },
  { id: 'folder', label: 'Folder', ic: 'folder' },
  { id: 'page_switch', label: 'Page', ic: 'dashboard' },
  { id: 'run_script', label: 'Script', ic: 'terminal' },
];

const SWATCHES = ['#1b1e24','#1d283a','#281d38','#381d2a','#19312a','#342718','#0a84ff','#8b7cf6','#ef6fae','#30d158','#ff8a3d'];

const BROWSER_IDS = new Set([
  'com.apple.Safari', 'com.google.Chrome', 'company.thebrowser.Browser', 'company.thebrowser.dia',
  'com.brave.Browser', 'com.microsoft.edgemac', 'org.mozilla.firefox', 'com.operasoftware.Opera',
  'com.vivaldi.Vivaldi', 'app.zen-browser.zen', 'org.chromium.Chromium', 'ai.perplexity.comet',
  'chrome.exe', 'msedge.exe', 'firefox.exe', 'brave.exe', 'opera.exe', 'vivaldi.exe',
  'google-chrome', 'firefox', 'brave-browser', 'chromium'
]);

const CAT_COLORS = {
  hotkey: '#8b7cf6', media: '#ef6fae', type_text: '#2fc6b5',
  open_target: '#4c9dff', system: '#ff8a3d', run_script: '#e8c547',
  folder: '#c9a86a', page_switch: '#4c9dff'
};

let cfg = null;
let appIcons = {};
let appsCache = [];
let templatesCache = [];
let widgetsCache = [];
let activeProfileIdx = 0;
let activePageIdx = 0;
let folderStack = [];
let selectedCoord = null;
let dirty = false;
let dragCoord = null;
let recordingShortcut = false;
let editingButtonRef = null;
let currentUnitSize = 110;
let resizingState = null;

// Draft state for visual inspector
let draft = {
  actionType: 'switch_app',
  iconKind: 'material',
  iconValue: 'smart_button',
  bg: '#1b1e24',
  fg: '#eceef2',
  rowSpan: 1,
  colSpan: 1,
  params: {},
  toggle: null,
};

let runningAppIdSet = new Set();

async function fetchJsonWithRetry(url, attempts = 4) {
  let lastErr = null;
  for (let i = 0; i < attempts; i++) {
    try {
      const res = await fetch(url);
      if (res.ok) return await res.json();
      lastErr = new Error('HTTP ' + res.status);
    } catch (e) {
      lastErr = e;
    }
    if (i < attempts - 1) await new Promise(r => setTimeout(r, 250 * (i + 1)));
  }
  throw lastErr || new Error('Request failed');
}

async function init() {
  try {
    const cfgData = await fetchJsonWithRetry('/api/config', 6);
    cfg = cfgData.config;
    appIcons = cfgData.appIcons || {};
    runningAppIdSet = new Set((cfgData.runningAppIds || []).map(x => String(x).toLowerCase()));
    const c = cfgData.connectedClients || 0;
    updateConnLine(c);
    document.getElementById('statusNote').textContent = 'Ready';
    renderAll();
    try {
      if (window.__NATIVE_INITIAL_VIEW === 'qr' || new URLSearchParams(window.location.search).get('view') === 'qr') {
        openQrModal();
      }
    } catch (e) {}
  } catch (err) {
    document.getElementById('statusNote').textContent = 'Waiting for companion server (' + err + ') — retrying…';
    setTimeout(init, 1500);
    return;
  }

  window.addEventListener('focus', refreshRunningApps);
  setInterval(refreshRunningApps, 4500);

  // Load lightweight app list + autostart + relay status first, then hydrate icons in small 25-app batches (zero UI lag)
  fetch('/api/autostart').then(r => r.json()).then(d => updateAutostartBtn(d.enabled)).catch(() => {});
  refreshRelayStatus();
  fetch('/api/apps?lite=1')
    .then(r => r.json())
    .then(async d => {
      const liteList = Array.isArray(d.apps) ? d.apps : [];
      if (liteList.length) {
        appsCache = liteList;
        runningAppIdSet = new Set(liteList.filter(a => a.running).map(a => String(a.appId).toLowerCase()));
        if (draft.actionType === 'switch_app') renderAppPicker(document.getElementById('appSearchInp')?.value || '');
        renderGrid();
      }
      const total = Number(d.total || liteList.length || 0);
      for (let off = 0; off < total; off += 25) {
        try {
          const batchRes = await fetch(`/api/apps?offset=${off}&limit=25`);
          if (!batchRes.ok) break;
          const batch = (await batchRes.json()).apps || [];
          batch.forEach(item => {
            if (item.iconDataUri) appIcons[item.appId] = item.iconDataUri;
            const existing = appsCache.find(x => x.appId === item.appId);
            if (existing) Object.assign(existing, item);
            else appsCache.push(item);
          });
          if (draft.actionType === 'switch_app') renderAppPicker(document.getElementById('appSearchInp')?.value || '');
          if (document.getElementById('settingsBackdrop')?.classList.contains('open')) {
            renderSettingsAppLinks(document.getElementById('settingsAppSearch')?.value || '');
          }
          renderGrid();
        } catch (e) {
          break;
        }
      }
    })
    .catch(() => {});
}

async function openQrModal() {
  document.getElementById('qrBackdrop').classList.add('open');
  const wrap = document.getElementById('qrSvgWrap');
  wrap.innerHTML = '<span style="color:#111;font-size:12px;">Loading QR…</span>';
  try {
    const res = await fetch('/api/qr');
    const data = await res.json();
    wrap.innerHTML = data.svg || '';
    const svg = wrap.querySelector('svg');
    if (svg) { svg.style.width = '100%'; svg.style.height = '100%'; }
    document.getElementById('qrWsUrl').textContent = data.wsUrl || '';
    const relayWrap = document.getElementById('qrRelayWrap');
    const relayEl = document.getElementById('qrRelayUrl');
    if (relayWrap && relayEl) {
      if (data.relayUrl) {
        relayEl.textContent = data.relayUrl;
        relayWrap.style.display = 'block';
      } else {
        relayEl.textContent = '';
        relayWrap.style.display = 'none';
      }
    }
    document.getElementById('qrToken').textContent = data.token || '';
  } catch (e) {
    wrap.innerHTML = '<span style="color:#b91c1c;font-size:12px;">Could not load QR</span>';
  }
}

async function refreshRunningApps() {
  try {
    const res = await fetch('/api/apps?lite=1');
    if (!res.ok) return;
    const data = await res.json();
    if (typeof data.connectedClients === 'number') {
      updateConnLine(data.connectedClients);
    }
    const list = data.apps || [];
    const runMap = new Map();
    const nextRunSet = new Set();
    list.forEach(a => {
      const isRun = Boolean(a.running);
      if (a.appId) {
        const lid = String(a.appId).toLowerCase();
        runMap.set(lid, isRun);
        if (isRun) nextRunSet.add(lid);
      }
      if (a.name) {
        const lname = String(a.name).toLowerCase();
        runMap.set(lname, isRun);
        if (isRun) nextRunSet.add(lname);
      }
    });
    let changed = nextRunSet.size !== runningAppIdSet.size || [...nextRunSet].some(id => !runningAppIdSet.has(id));
    runningAppIdSet = nextRunSet;
    appsCache.forEach(a => {
      const next = runMap.get(String(a.appId || '').toLowerCase());
      if (next !== undefined && Boolean(a.running) !== next) {
        a.running = next;
        changed = true;
      }
    });
    if (!appsCache.length && list.length) {
      appsCache = list;
      changed = true;
    }
    if (changed) {
      document.querySelectorAll('[data-app-pick-id]').forEach(el => {
        const isOpen = runMap.get(String(el.dataset.appPickId || '').toLowerCase());
        const ico = el.querySelector('img, .app-pick-fallback');
        if (ico && isOpen !== undefined) ico.style.opacity = isOpen ? '1' : '0.5';
      });
      renderGrid();
    }
  } catch (e) {
    // Ignore transient poll errors
  }
}

function isAppOpenInCache(appId, appName) {
  const aid = String(appId || '').trim().toLowerCase();
  const aname = String(appName || '').trim().toLowerCase();
  if (runningAppIdSet.size > 0) {
    if ((aid && runningAppIdSet.has(aid)) || (aname && runningAppIdSet.has(aname))) return true;
    if (appsCache.length) {
      const found = appsCache.find(
        a => (aid && String(a.appId || '').toLowerCase() === aid) ||
             (aname && String(a.name || '').toLowerCase() === aname)
      );
      return found ? Boolean(found.running) : false;
    }
    return false;
  }
  if (!appsCache.length) return true;
  const found = appsCache.find(
    a => (aid && String(a.appId || '').toLowerCase() === aid) ||
         (aname && String(a.name || '').toLowerCase() === aname)
  );
  return found ? Boolean(found.running) : false;
}

function updateConnLine(c) {
  const n = Number(c || 0);
  const el = document.getElementById('connLine');
  if (el) {
    el.innerHTML = `<span class="dot" style="background:${n > 0 ? 'var(--live)' : 'var(--dim)'}"></span> ${n} ${n === 1 ? 'phone' : 'phones'} connected`;
  }
}

function markDirty(isDirty = true) {
  dirty = isDirty;
  document.getElementById('unsavedFlag').classList.toggle('show', dirty);
  if (dirty) document.getElementById('syncBtn').textContent = 'Save & Sync';
}

function updateAutostartBtn(enabled) {
  const btn = document.getElementById('autostartBtn');
  if (btn) btn.innerHTML = `Autostart: <span class="mono" style="color:${enabled ? 'var(--live)' : 'var(--dim)'}">${enabled ? 'ON' : 'OFF'}</span>`;
  if (btn) btn.dataset.enabled = enabled ? '1' : '0';
}

async function toggleAutostart() {
  const next = document.getElementById('autostartBtn').dataset.enabled !== '1';
  const res = await fetch('/api/autostart', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ enabled: next }) });
  updateAutostartBtn((await res.json()).enabled);
}

function renderRelayUi(d) {
  const inp = document.getElementById('relayUrlInput');
  const line = document.getElementById('relayStatusLine');
  const btn = document.getElementById('relayToggleBtn');
  if (inp && document.activeElement !== inp && d.url) inp.value = d.url;
  if (btn) btn.textContent = d.enabled ? 'Save & Reconnect' : 'Enable & Connect';
  if (line) {
    if (!d.enabled) {
      line.innerHTML = 'Relay: <span style="color:var(--dim)">Disabled (LAN only)</span>';
    } else if (d.connected) {
      line.innerHTML = 'Relay: <span style="color:var(--live)">Connected to Cloudflare Worker</span>';
    } else if (d.error) {
      line.innerHTML = `Relay: <span style="color:#f87171">${String(d.error)}</span>`;
    } else {
      line.innerHTML = 'Relay: <span style="color:#fbbf24">Connecting…</span>';
    }
  }
}

async function refreshRelayStatus() {
  try {
    const res = await fetch('/api/relay');
    if (res.ok) renderRelayUi(await res.json());
  } catch (e) {}
}

async function saveRelaySettings(enabled) {
  const inp = document.getElementById('relayUrlInput');
  const url = inp ? inp.value.trim() : '';
  const res = await fetch('/api/relay', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ enabled, url }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    document.getElementById('relayStatusLine').innerHTML =
      `<span style="color:#f87171">${err.detail || 'Failed to save relay URL'}</span>`;
    return;
  }
  renderRelayUi(await res.json());
  setTimeout(refreshRelayStatus, 1500);
}

function currentProfile() { return cfg.profiles[activeProfileIdx] || cfg.profiles[0]; }
function currentPage() { const p = currentProfile(); return p.pages[activePageIdx] || p.pages[0]; }
function currentSurface() {
  const pg = currentPage();
  let surface = pg, folderBtn = null;
  for (const fid of folderStack) {
    const found = (surface.buttons || []).find(b => b.id === fid && b.action && b.action.type === 'folder');
    if (!found) { folderStack = []; return { surface: pg, folderBtn: null }; }
    if (!found.action.params) found.action.params = {};
    if (!Array.isArray(found.action.params.buttons)) found.action.params.buttons = [];
    if (!found.action.params.rows) found.action.params.rows = pg.rows;
    if (!found.action.params.cols) found.action.params.cols = pg.cols;
    surface = { rows: found.action.params.rows, cols: found.action.params.cols, buttons: found.action.params.buttons, name: found.action.params.title || found.label };
    folderBtn = found;
  }
  return { surface, folderBtn };
}
function openFolderById(btnId) { folderStack.push(btnId); selectedCoord = null; renderAll(); }
function popFolder() { folderStack.pop(); selectedCoord = null; renderAll(); }

function renderAll() {
  renderProfiles();
  renderPages();
  renderGrid();
  renderInspectorVisibility();
}

function renderProfiles() {
  const el = document.getElementById('profileTabs');
  el.innerHTML = '';
  cfg.profiles.forEach((p, idx) => {
    const b = document.createElement('button');
    b.className = 'pill-tab' + (idx === activeProfileIdx ? ' active' : '');
    b.innerHTML = escapeHtml(p.name) + (cfg.profiles.length > 1 ? ` <span class="x-del" title="Delete profile">×</span>` : '');
    b.onclick = (evt) => {
      if (evt.target && evt.target.classList && evt.target.classList.contains('x-del')) { evt.stopPropagation(); deleteProfile(idx); return; }
      activeProfileIdx = idx; activePageIdx = 0; folderStack = []; selectedCoord = null; renderAll();
    };
    el.appendChild(b);
  });
}

function renderPages() {
  const p = currentProfile();
  const el = document.getElementById('pageTabs');
  el.innerHTML = '';
  p.pages.forEach((pgItem, idx) => {
    const b = document.createElement('button');
    b.className = 'pill-tab' + (idx === activePageIdx ? ' active' : '');
    b.innerHTML = escapeHtml(pgItem.name) + (p.pages.length > 1 ? ` <span class="x-del" title="Delete page">×</span>` : '');
    b.onclick = (evt) => {
      if (evt.target && evt.target.classList && evt.target.classList.contains('x-del')) { evt.stopPropagation(); deletePage(idx); return; }
      activePageIdx = idx; folderStack = []; selectedCoord = null; renderAll();
    };
    el.appendChild(b);
  });
  const surf = currentSurface().surface;
  const sel = document.getElementById('gridSizeSelect');
  const key = `${surf.rows}x${surf.cols}`;
  if (![...sel.options].some(o => o.value === key)) {
    const opt = document.createElement('option'); opt.value = key; opt.textContent = key; sel.appendChild(opt);
  }
  sel.value = key;
  const fb = currentSurface().folderBtn;
  document.getElementById('folderBar').classList.toggle('open', Boolean(fb));
  if (fb) document.getElementById('folderBarTitle').textContent = `Folder · ${fb.action.params.title || fb.label}`;
}

function hasCollision(buttons, ignoreId, row, col, rowSpan, colSpan, maxRows, maxCols) {
  if (row < 0 || col < 0 || row + rowSpan > maxRows || col + colSpan > maxCols) return true;
  for (const b of buttons) {
    if (ignoreId && b.id === ignoreId) continue;
    const br = b.position.row, bc = b.position.col;
    const brs = b.position.rowSpan || 1, bcs = b.position.colSpan || 1;
    if (col < bc + bcs && col + colSpan > bc && row < br + brs && row + rowSpan > br) return true;
  }
  return false;
}

window.addEventListener('resize', () => { if (cfg) renderGrid(); });

function renderTileInnerHtml(btn, rs, cs) {
  const type = btn.action.type;
  const iconUri = type === 'switch_app'
    ? (appIcons[btn.action.params.appId] || appIcons[(btn.action.params.appId || '').toLowerCase()])
    : (btn.icon && btn.icon.kind === 'image' ? btn.icon.value : null);
  const catCol = CAT_COLORS[type] || btn.colors.text || '#8f95a1';

  if (type === 'switch_app' && iconUri) {
    const op = isAppOpenInCache(btn.action.params.appId, btn.action.params.name) ? '1' : '0.5';
    return { appFull: true, html: `<img src="${iconUri}" class="app-img" style="opacity:${op};transition:opacity .18s ease;" alt="${escapeHtml(btn.label)}" />` };
  }
  if (type === 'switch_app') {
    const op = isAppOpenInCache(btn.action.params.appId, btn.action.params.name) ? '1' : '0.5';
    const icName = (btn.icon.value || '').replace(/-/g, '_').toLowerCase();
    const glyph = btn.icon.kind === 'emoji' ? escapeHtml(btn.icon.value) : `<svg viewBox="0 0 24 24">${SVG_ICONS[icName] || SVG_ICONS.apps}</svg>`;
    return { html: `<span class="icon-badge app-fallback" style="opacity:${op};transition:opacity .18s ease;color:${catCol}; background:color-mix(in oklab, ${catCol} 16%, transparent)">${glyph}</span>` };
  }
  if (iconUri) {
    return { html: `<img src="${iconUri}" style="width:36px;height:36px;border-radius:10px;object-fit:cover;" /><span class="keycap-label">${escapeHtml(btn.label)}</span>` };
  }
  if (type === 'live_info') {
    const metric = btn.action.params.metric || 'clock';
    const wStyle = btn.action.params.widgetStyle || '';
    if (metric === 'calendar') {
      const week = (rs >= 2 && cs >= 2) ? `<div style="display:flex;justify-content:space-between;width:100%;font-size:9px;color:rgba(255,255,255,0.5);padding-top:4px;border-top:1px solid rgba(255,255,255,0.08);"><span>M</span><span>T</span><span>W</span><span>T</span><span style="color:#fff;background:#ff453a;border-radius:999px;padding:0 4px;font-weight:800;">F</span><span>S</span><span>S</span></div>` : '';
      return {
        bg: '#171923',
        html: `<div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:space-between;align-items:flex-start;padding:2px 4px;background:radial-gradient(circle at 100% 0%, rgba(255,69,58,0.16), transparent 60%);">
          <div style="display:flex;width:100%;justify-content:space-between;align-items:center;">
            <span style="font-size:9.5px;font-weight:800;color:#ff453a;letter-spacing:0.8px;">FRI</span>
            ${(rs>=2||cs>=2)?'<span style="font-size:9px;color:rgba(255,255,255,0.45);font-weight:700;">DEC</span>':''}
          </div>
          <div style="font-size:${rs>=2?'42px':'28px'};font-weight:800;letter-spacing:-1.5px;line-height:1;">11</div>
          ${week}
        </div>`
      };
    }
    if (metric === 'world_clock') {
      const zones = Array.isArray(btn.action.params.zones) && btn.action.params.zones.length ? btn.action.params.zones : [{label:'NYC'},{label:'LON'},{label:'TYO'}];
      const sample = ['09:42', '14:42', '23:42'];
      return {
        bg: '#131624',
        html: `<div style="width:100%;height:100%;display:flex;gap:6px;align-items:stretch;padding:2px;background:radial-gradient(circle at 100% 0%, rgba(94,92,230,0.2), transparent 60%);">
          ${zones.slice(0,3).map((z,i) => `
            <div style="flex:1;border-radius:10px;background:rgba(255,255,255,0.05);border:1px solid rgba(255,255,255,0.08);padding:5px 6px;display:flex;flex-direction:column;justify-content:space-between;text-align:left;">
              <div style="font-size:9px;font-weight:800;color:#a5b4fc;letter-spacing:0.6px;">${escapeHtml(z.label||'UTC')}</div>
              <div class="mono" style="font-size:${rs>=2?'17px':'14px'};font-weight:700;color:#fff;">${sample[i%3]}</div>
            </div>`).join('')}
        </div>`
      };
    }
    if (metric === 'pomodoro') {
      const mins = Number(btn.action.params.durationMinutes || 25);
      return {
        bg: '#1c1510',
        html: `<div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:4px 6px;text-align:left;background:radial-gradient(circle at 100% 0%, rgba(255,159,10,0.2), transparent 60%);">
          <div style="display:flex;justify-content:space-between;align-items:center;font-size:9px;font-weight:800;color:#ff9f0a;letter-spacing:0.8px;">
            <span>FOCUS</span><span style="color:rgba(255,255,255,0.45);">TAP ▶</span>
          </div>
          <div class="mono" style="font-size:${rs>=2?'34px':'24px'};font-weight:800;letter-spacing:-1px;color:#fff;">${String(mins).padStart(2,'0')}:00</div>
          <div class="w-vtrack" style="height:5px;"><div class="w-vfill" style="width:35%;background:#ff9f0a;"></div></div>
        </div>`
      };
    }
    if (metric === 'stopwatch') {
      return {
        bg: '#0f1a22',
        html: `<div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:4px 6px;text-align:left;background:radial-gradient(circle at 100% 0%, rgba(50,173,230,0.2), transparent 60%);">
          <div style="display:flex;justify-content:space-between;align-items:center;font-size:9px;font-weight:800;color:#32ade6;letter-spacing:0.8px;">
            <span>STOPWATCH</span><span style="color:rgba(255,255,255,0.45);">TAP ▶</span>
          </div>
          <div class="mono" style="font-size:${rs>=2?'34px':'24px'};font-weight:800;letter-spacing:-1px;color:#fff;">00:00</div>
          <div style="font-size:9.5px;color:rgba(255,255,255,0.5);">Hold to reset</div>
        </div>`
      };
    }
    if (metric === 'counter') {
      return {
        bg: '#1b1910',
        html: `<div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:space-between;align-items:center;padding:4px;background:radial-gradient(circle at 100% 0%, rgba(255,214,10,0.16), transparent 60%);">
          <span style="font-size:9px;font-weight:800;color:#ffd60a;letter-spacing:0.7px;">COUNT</span>
          <span class="mono" style="font-size:${rs>=2?'38px':'26px'};font-weight:800;color:#fff;line-height:1;">0</span>
          <span style="font-size:9px;color:rgba(255,255,255,0.45);">+1 TAP</span>
        </div>`
      };
    }
    if (metric === 'network') {
      return {
        bg: '#101822',
        html: `<div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:4px 6px;text-align:left;background:radial-gradient(circle at 100% 0%, rgba(100,210,255,0.18), transparent 60%);">
          <div style="display:flex;justify-content:space-between;font-size:9px;font-weight:800;color:#64d2ff;letter-spacing:0.7px;"><span>NETWORK</span><span style="color:rgba(255,255,255,0.45);">LAN</span></div>
          <div style="display:flex;gap:10px;align-items:baseline;">
            <div><div style="font-size:9px;color:#30d158;font-weight:700;">↓ DOWN</div><div class="mono" style="font-size:13px;font-weight:800;">4.2 MB/s</div></div>
            <div><div style="font-size:9px;color:#64d2ff;font-weight:700;">↑ UP</div><div class="mono" style="font-size:13px;font-weight:800;">680 KB/s</div></div>
          </div>
        </div>`
      };
    }
    if (metric === 'storage') {
      return {
        bg: '#111622',
        html: `<div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:4px 6px;text-align:left;background:radial-gradient(circle at 100% 0%, rgba(10,132,255,0.18), transparent 60%);">
          <div style="display:flex;justify-content:space-between;font-size:9px;font-weight:800;color:#60a5fa;"><span>STORAGE</span><span style="color:#d1d5db;">54%</span></div>
          <div style="font-size:16px;font-weight:800;color:#fff;">248 GB <span style="font-size:10px;font-weight:600;color:rgba(255,255,255,0.5);">free</span></div>
          <div class="w-vtrack" style="height:6px;"><div class="w-vfill" style="width:54%;background:linear-gradient(90deg,#0a84ff,#5e5ce6);"></div></div>
        </div>`
      };
    }
    if (metric === 'battery') {
      return {
        bg: '#111b15',
        html: `<div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:4px 6px;text-align:left;background:radial-gradient(circle at 100% 0%, rgba(48,209,88,0.2), transparent 60%);">
          <div style="display:flex;justify-content:space-between;font-size:9px;font-weight:800;color:#30d158;"><span>⚡ POWER</span><span style="color:rgba(255,255,255,0.5);">OK</span></div>
          <div style="font-size:20px;font-weight:800;color:#fff;">94%</div>
          <div class="w-vtrack" style="height:5px;"><div class="w-vfill" style="width:94%;background:#30d158;"></div></div>
        </div>`
      };
    }
    if (metric === 'uptime') {
      return {
        bg: '#171322',
        html: `<div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:4px 6px;text-align:left;background:radial-gradient(circle at 100% 0%, rgba(191,90,242,0.18), transparent 60%);">
          <span style="font-size:9px;font-weight:800;color:#bf5af2;letter-spacing:0.7px;">UPTIME</span>
          <div style="font-size:18px;font-weight:800;color:#fff;">3d 14h</div>
          <div style="font-size:9.5px;color:rgba(255,255,255,0.55);">Load 1.42</div>
        </div>`
      };
    }
    if (metric === 'audio_hud') {
      return {
        bg: '#1d1610',
        html: `<div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:4px 6px;text-align:left;background:radial-gradient(circle at 100% 0%, rgba(255,159,10,0.18), transparent 60%);">
          <div style="display:flex;justify-content:space-between;font-size:9px;font-weight:800;color:#ff9f0a;"><span>AUDIO HUD</span><span style="color:#30d158;">MIC ON</span></div>
          <div style="font-size:18px;font-weight:800;color:#fff;">68% <span style="font-size:10px;color:rgba(255,255,255,0.5);font-weight:600;">vol</span></div>
          <div class="w-vtrack" style="height:6px;"><div class="w-vfill" style="width:68%;background:#ff9f0a;"></div></div>
        </div>`
      };
    }
    if (metric === 'weather') {
      return {
        bg: '#102038',
        html: `<div style="width:100%;height:100%;display:flex;flex-direction:column;justify-content:space-between;padding:4px 6px;text-align:left;background:radial-gradient(circle at 100% 0%, rgba(56,189,248,0.28), transparent 62%);">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span style="font-size:10px;font-weight:700;color:#bae6fd;">${escapeHtml(btn.action.params.city || 'Local')}</span>
            <span style="font-size:14px;">☀️</span>
          </div>
          <div style="display:flex;align-items:baseline;justify-content:space-between;">
            <span style="font-size:${rs>=2?'34px':'22px'};font-weight:700;color:#fff;letter-spacing:-1px;">24°</span>
            <span style="font-size:9.5px;color:rgba(255,255,255,0.7);">Clear</span>
          </div>
        </div>`
      };
    }
    if (metric === 'clock' && wStyle === 'flip_clock') {
      return {
        bg: '#0e1118',
        html: `<div style="width:100%;height:100%;display:flex;gap:6px;align-items:center;justify-content:center;padding:4px;">
          <div style="flex:1;height:82%;border-radius:10px;background:#1d222f;border:1px solid rgba(255,255,255,0.08);display:flex;align-items:center;justify-content:center;position:relative;font-size:${rs>=2?'34px':'24px'};font-weight:800;">22<span style="position:absolute;left:0;right:0;top:50%;height:1px;background:rgba(0,0,0,0.45);"></span></div>
          <div style="flex:1;height:82%;border-radius:10px;background:#1d222f;border:1px solid rgba(255,255,255,0.08);display:flex;align-items:center;justify-content:center;position:relative;font-size:${rs>=2?'34px':'24px'};font-weight:800;">18<span style="position:absolute;left:0;right:0;top:50%;height:1px;background:rgba(0,0,0,0.45);"></span></div>
        </div>`
      };
    }
    if (metric === 'system_vitals') {
      const vitals = [
        ['CPU', 28, '#30d158', 'rgba(48,209,88,0.12)', 'rgba(48,209,88,0.28)'],
        ['RAM', 64, '#ffd60a', 'rgba(255,214,10,0.12)', 'rgba(255,214,10,0.28)'],
        ['DISK', 52, '#0a84ff', 'rgba(10,132,255,0.12)', 'rgba(10,132,255,0.28)'],
      ];
      return {
        bg: '#11161d',
        html: `<div style="width:100%;height:100%;display:flex;flex-direction:${rs>=2?'column':'row'};gap:6px;">
          ${vitals.map(([lbl, pct, col, bg, bdr]) => `
            <div style="flex:1;border-radius:11px;background:${bg};border:1px solid ${bdr};padding:6px 8px;display:flex;flex-direction:column;justify-content:space-between;">
              <div style="display:flex;justify-content:space-between;align-items:baseline;font-size:10px;font-weight:700;">
                <span style="color:#d1d5db;">${lbl}</span><span style="color:${col};font-size:12px;font-weight:800;">${pct}%</span>
              </div>
              <div class="w-vtrack" style="height:6px;"><div class="w-vfill" style="width:${pct}%;background:${col};"></div></div>
            </div>`).join('')}
        </div>`
      };
    }
    if (metric === 'now_playing') {
      return {
        bg: '#1a1118',
        html: `<div style="display:flex;align-items:center;gap:10px;width:100%;height:100%;padding:0 6px;background:radial-gradient(circle at 0% 0%, rgba(255,55,95,0.22), transparent 62%);">
          <span style="width:36px;height:36px;border-radius:10px;background:#ff2d55;border:1px solid rgba(255,255,255,0.2);display:flex;align-items:center;justify-content:center;flex-shrink:0;font-size:16px;">♫</span>
          <div style="text-align:left;min-width:0;flex:1;">
            <div style="font-size:9px;color:#ff6482;font-weight:800;letter-spacing:0.6px;">NOW PLAYING</div>
            <div style="font-size:12px;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(btn.label)}</div>
            <div style="font-size:10px;color:rgba(255,255,255,0.55);">Tap to Play / Pause</div>
          </div>
        </div>`
      };
    }
    if (metric === 'clock' && (rs >= 2 || cs >= 2)) {
      return {
        bg: '#111520',
        html: `<div style="text-align:left;width:100%;height:100%;padding:4px 6px;display:flex;flex-direction:column;justify-content:space-between;background:radial-gradient(circle at 100% 0%, rgba(10,132,255,0.18), transparent 60%);">
          <div>
            <div style="display:flex;align-items:center;gap:5px;font-size:9px;color:#9ca3af;font-weight:700;letter-spacing:0.8px;">
              <span style="width:5px;height:5px;border-radius:999px;background:#0a84ff;"></span>LOCAL TIME
            </div>
            <div style="font-size:${rs>=2?'36px':'24px'};font-weight:700;letter-spacing:-1.4px;line-height:1.1;margin-top:2px;">12:41</div>
          </div>
          <div style="display:inline-block;width:fit-content;padding:3px 9px;border-radius:999px;background:rgba(255,255,255,0.08);border:1px solid rgba(255,255,255,0.1);color:#f3f4f6;font-size:10px;font-weight:700;">Fri, Dec 11</div>
        </div>`
      };
    }
    const preview = metric === 'clock' ? '14:32' : metric === 'cpu' ? '28%' : metric === 'ram' ? '64%' : '▶';
    const mCol = metric === 'cpu' ? '#30d158' : metric === 'ram' ? '#ffd60a' : '#eceef2';
    const gauge = (metric === 'cpu' || metric === 'ram') ? `<div class="w-vtrack" style="width:72%;height:4px;margin-top:5px;"><div class="w-vfill" style="width:${metric==='cpu'?28:64}%;background:${mCol};"></div></div>` : '';
    return { html: `<span class="live-val mono" style="color:${mCol}">${preview}</span>${gauge}<span class="keycap-label" style="color:var(--muted)">${escapeHtml(btn.label)}</span>` };
  }
  if (type === 'media' && btn.action && btn.action.params && btn.action.params.command === 'set_volume') {
    const lvl = Math.max(0, Math.min(100, Number(btn.action.params.level ?? 50)));
    const isVert = rs > cs;
    if (isVert) {
      return {
        appFull: true,
        bg: '#161822',
        html: `<div style="position:relative;width:100%;height:100%;display:flex;flex-direction:column;justify-content:space-between;align-items:center;padding:10px 6px;overflow:hidden;">
          <div style="position:absolute;left:0;right:0;bottom:0;height:${lvl}%;background:linear-gradient(180deg, rgba(255,159,10,0.42), rgba(255,159,10,0.22));border-top:2px solid #ff9f0a;"></div>
          <span class="mono" style="position:relative;font-size:11px;font-weight:800;color:#fff;">${lvl}%</span>
          <span style="position:relative;color:#fff;"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2">${SVG_ICONS.volume_up}</svg></span>
        </div>`
      };
    }
    return {
      appFull: true,
      bg: '#161822',
      html: `<div style="position:relative;width:100%;height:100%;display:flex;align-items:center;justify-content:space-between;padding:0 12px;overflow:hidden;">
        <div style="position:absolute;left:0;top:0;bottom:0;width:${lvl}%;background:linear-gradient(90deg, rgba(255,159,10,0.2), rgba(255,159,10,0.42));border-right:2px solid #ff9f0a;"></div>
        <span style="position:relative;display:flex;align-items:center;gap:7px;color:#fff;">
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="#ff9f0a" stroke-width="2">${SVG_ICONS.volume_up}</svg>
          <span style="font-size:11px;font-weight:700;">${escapeHtml(btn.label || 'Volume')}</span>
        </span>
        <span class="mono" style="position:relative;font-size:12px;font-weight:800;color:#fff;">${lvl}%</span>
      </div>`
    };
  }
  const icName = (btn.icon.value || '').replace(/-/g, '_').toLowerCase();
  const glyph = btn.icon.kind === 'emoji' ? escapeHtml(btn.icon.value) : `<svg viewBox="0 0 24 24">${SVG_ICONS[icName] || SVG_ICONS.default}</svg>`;
  const corner = btn.toggle ? `<span class="toggle-dot"></span>` : (type === 'folder' ? `<span class="corner-mark">›</span>` : '');
  return { html: `${corner}<span class="icon-badge" style="color:${catCol}; background:color-mix(in oklab, ${catCol} 16%, transparent)">${glyph}</span><span class="keycap-label">${escapeHtml(btn.label)}</span>` };
}

function renderGrid() {
  const pg = currentSurface().surface;
  const el = document.getElementById('deckGrid');
  const boxW = (el.parentElement && el.parentElement.clientWidth) || 760;
  const gap = 12;
  currentUnitSize = Math.max(56, Math.min(126, Math.floor((boxW - gap * (pg.cols - 1)) / pg.cols)));
  el.style.gridTemplateColumns = `repeat(${pg.cols}, ${currentUnitSize}px)`;
  el.style.gridTemplateRows = `repeat(${pg.rows}, ${currentUnitSize}px)`;
  el.style.gridAutoRows = `${currentUnitSize}px`;
  el.innerHTML = '';
  const banner = document.getElementById('emptyBanner');
  if (banner) banner.style.display = (pg.buttons && pg.buttons.length === 0 && folderStack.length === 0) ? 'flex' : 'none';

  const map = new Map(), occupied = new Set();
  pg.buttons.forEach(b => {
    const r = b.position.row, c = b.position.col;
    const rs = Math.min(pg.rows - r, Math.max(1, b.position.rowSpan || 1));
    const cs = Math.min(pg.cols - c, Math.max(1, b.position.colSpan || 1));
    map.set(`${r}:${c}`, b);
    for (let rr = r; rr < r + rs; rr++) for (let cc = c; cc < c + cs; cc++) occupied.add(`${rr}:${cc}`);
  });

  for (let r = 0; r < pg.rows; r++) {
    for (let c = 0; c < pg.cols; c++) {
      const btn = map.get(`${r}:${c}`);
      if (!btn && occupied.has(`${r}:${c}`)) continue;
      const rs = btn ? Math.min(pg.rows - r, Math.max(1, btn.position.rowSpan || 1)) : 1;
      const cs = btn ? Math.min(pg.cols - c, Math.max(1, btn.position.colSpan || 1)) : 1;

      const cell = document.createElement('div');
      cell.className = 'slot-cell';
      cell.style.gridColumn = `${c + 1} / span ${cs}`;
      cell.style.gridRow = `${r + 1} / span ${rs}`;

      const tile = document.createElement('button');
      const isSelected = selectedCoord && selectedCoord.row === r && selectedCoord.col === c;
      tile.className = 'keycap-tile ' + (btn ? '' : 'empty') + (isSelected ? ' selected' : '');
      tile.draggable = Boolean(btn);
      tile.ondragstart = (e) => { if (resizingState) { e.preventDefault(); return; } dragCoord = { row: r, col: c }; };
      tile.ondragover = (e) => { e.preventDefault(); tile.classList.add('drop-over'); };
      tile.ondragleave = () => { tile.classList.remove('drop-over'); };
      tile.ondrop = (e) => {
        e.preventDefault(); tile.classList.remove('drop-over');
        if (!dragCoord || (dragCoord.row === r && dragCoord.col === c)) return;
        const surf = currentSurface().surface;
        const src = surf.buttons.find(b => b.position.row === dragCoord.row && b.position.col === dragCoord.col);
        const dst = surf.buttons.find(b => b.position.row === r && b.position.col === c);
        if (!src) return;
        const sRs = src.position.rowSpan || 1, sCs = src.position.colSpan || 1;
        if (dst) {
          const dRs = dst.position.rowSpan || 1, dCs = dst.position.colSpan || 1;
          if (!hasCollision(surf.buttons.filter(b => b.id !== dst.id), src.id, r, c, sRs, sCs, surf.rows, surf.cols) &&
              !hasCollision(surf.buttons.filter(b => b.id !== src.id), dst.id, dragCoord.row, dragCoord.col, dRs, dCs, surf.rows, surf.cols)) {
            src.position.row = r; src.position.col = c;
            dst.position.row = dragCoord.row; dst.position.col = dragCoord.col;
          }
        } else if (!hasCollision(surf.buttons, src.id, r, c, sRs, sCs, surf.rows, surf.cols)) {
          src.position.row = r; src.position.col = c;
        }
        dragCoord = null; selectedCoord = { row: r, col: c }; markDirty(); renderGrid();
      };

      if (btn) {
        const type = btn.action.type;
        const catCol = CAT_COLORS[type] || btn.colors.text || '#8f95a1';
        const rendered = renderTileInnerHtml(btn, rs, cs);
        tile.title = `${btn.label || ''} (${rs}×${cs})`;
        tile.style.background = rendered.bg || (btn.colors.background && btn.colors.background !== '#1b1e24'
          ? btn.colors.background
          : (type === 'switch_app' || type === 'live_info' ? '#1b1e24' : `color-mix(in oklab, ${catCol} 13%, #1b1e24)`));
        if (rendered.appFull) tile.classList.add('app-tile');
        if (rendered.cal) { tile.style.padding = '0'; tile.style.justifyContent = 'flex-start'; }
        tile.innerHTML = rendered.html;

        const handle = document.createElement('span');
        handle.className = 'resize-handle';
        handle.title = 'Drag corner to resize';
        handle.onmousedown = (evt) => startResizeTile(evt, btn, cell, tile);
        tile.appendChild(handle);
      } else {
        tile.innerHTML = `<span style="font-size:20px; font-weight:500;">+</span>`;
      }
      tile.onclick = () => selectSlot(r, c, btn || null);
      cell.appendChild(tile);
      el.appendChild(cell);
    }
  }
}

function startResizeTile(evt, btn, cell, tile) {
  evt.preventDefault(); evt.stopPropagation();
  const surf = currentSurface().surface;
  const rect = cell.getBoundingClientRect();
  const stride = currentUnitSize + 12;
  const r = btn.position.row, c = btn.position.col;
  let liveRs = btn.position.rowSpan || 1, liveCs = btn.position.colSpan || 1;
  const badge = document.createElement('span');
  badge.className = 'resize-badge mono';
  badge.textContent = `${liveRs}×${liveCs}`;
  tile.appendChild(badge);
  resizingState = { id: btn.id };

  const onMove = (me) => {
    const wantCs = Math.max(1, Math.min(surf.cols - c, Math.round((Math.max(currentUnitSize, me.clientX - rect.left + 8) + 12) / stride)));
    const wantRs = Math.max(1, Math.min(surf.rows - r, Math.round((Math.max(currentUnitSize, me.clientY - rect.top + 8) + 12) / stride)));
    if (!hasCollision(surf.buttons, btn.id, r, c, wantRs, wantCs, surf.rows, surf.cols)) {
      if (wantRs !== liveRs || wantCs !== liveCs) {
        liveRs = wantRs; liveCs = wantCs;
        cell.style.gridColumn = `${c + 1} / span ${liveCs}`;
        cell.style.gridRow = `${r + 1} / span ${liveRs}`;
        badge.textContent = `${liveRs}×${liveCs}`;
      }
    }
  };
  const onUp = () => {
    window.removeEventListener('mousemove', onMove);
    window.removeEventListener('mouseup', onUp);
    resizingState = null;
    if (liveRs !== (btn.position.rowSpan || 1) || liveCs !== (btn.position.colSpan || 1)) {
      btn.position.rowSpan = liveRs; btn.position.colSpan = liveCs; markDirty();
    }
    selectSlot(r, c, btn);
  };
  window.addEventListener('mousemove', onMove);
  window.addEventListener('mouseup', onUp);
}

function renderInspectorVisibility() {
  const has = Boolean(selectedCoord);
  document.getElementById('emptyInspector').style.display = has ? 'none' : 'flex';
  document.getElementById('inspectorBody').style.display = has ? 'flex' : 'none';
}

function selectSlot(r, c, btn) {
  selectedCoord = { row: r, col: c };
  editingButtonRef = btn || null;
  recordingShortcut = false;
  const pg = currentSurface().surface;
  document.getElementById('inspectorTitle').textContent = `Slot ${r * pg.cols + c + 1} · Row ${r + 1} Col ${c + 1}`;
  renderInspectorVisibility();
  renderGrid();

  const btnLbl = btn ? String(btn.label || '').trim() : '';
  const btnIcon = btn && btn.icon ? String(btn.icon.value || '').trim() : '';
  draft = {
    actionType: btn ? btn.action.type : 'switch_app',
    iconKind: btn ? btn.icon.kind : 'material',
    iconValue: btn ? btn.icon.value : 'apps',
    bg: btn ? btn.colors.background : '#1b1e24',
    fg: btn ? btn.colors.text : '#eceef2',
    rowSpan: (btn && btn.position && btn.position.rowSpan) || 1,
    colSpan: (btn && btn.position && btn.position.colSpan) || 1,
    params: JSON.parse(JSON.stringify((btn && btn.action && btn.action.params) || {})),
    toggle: btn && btn.toggle ? JSON.parse(JSON.stringify(btn.toggle)) : null,
    autoFavicon: false,
    customLabel: Boolean(btnLbl && btnLbl !== 'Key'),
    customIcon: Boolean(btnIcon && btnIcon !== 'smart_button'),
    customToggleOn: Boolean(btn && btn.toggle && btn.toggle.onState && btn.toggle.onState.label && !['On', 'Active'].includes(btn.toggle.onState.label)),
  };

  if (btn && !draft.customLabel && !draft.customIcon) {
    const inferred = inferActionMeta(draft.actionType, draft.params);
    document.getElementById('btnLabel').value = inferred.label;
    draft.iconKind = 'material';
    draft.iconValue = inferred.icon;
  } else {
    document.getElementById('btnLabel').value = btn ? btn.label : '';
  }
  document.getElementById('btnIconVal').value = draft.iconValue;

  const lp = btn && btn.longPressAction ? btn.longPressAction : null;
  document.getElementById('lpActionType').value = lp ? lp.type : '';
  document.getElementById('lpActionVal').value = lp ? longPressParamSummary(lp) : '';
  document.getElementById('lpFieldsBox').style.display = lp ? 'flex' : 'none';
  document.getElementById('lpToggleBtn').textContent = lp ? '− Long-press action' : '+ Long-press action';

  renderActionTypeGrid();
  renderActionFields();
  renderIconGallery();
  renderColorSwatches();
  renderSpanButtons();
  updateLivePreview();
}

function applyMetaDefaults(forceSync = false) {
  const meta = inferActionMeta(draft.actionType, draft.params);
  if (forceSync || !draft.customLabel) {
    const lblEl = document.getElementById('btnLabel');
    if (lblEl) lblEl.value = meta.label;
  }
  if (forceSync || !draft.customIcon) {
    draft.iconKind = 'material';
    draft.iconValue = meta.icon;
    const iv = document.getElementById('btnIconVal');
    if (iv) iv.value = meta.icon;
    renderIconGallery();
  }
  if (draft.actionType === 'toggle_state') {
    const tMeta = TOGGLE_PRESETS[draft.params.source || 'local'] || TOGGLE_PRESETS.local;
    if (!draft.toggle) {
      draft.toggle = {
        stateSource: draft.params.source || 'local',
        offState: { label: tMeta.label, icon: { kind: 'material', value: tMeta.icon }, colors: { background: draft.bg, text: draft.fg } },
        onState: { label: tMeta.onLabel, icon: { kind: 'material', value: tMeta.onIcon }, colors: { background: draft.bg, text: '#34d27b' } },
      };
    } else if (forceSync || !draft.customToggleOn) {
      draft.toggle.stateSource = draft.params.source || 'local';
      draft.toggle.onState = {
        ...(draft.toggle.onState || {}),
        label: tMeta.onLabel,
        icon: { kind: 'material', value: tMeta.onIcon },
      };
    }
  }
}

function renderActionTypeGrid() {
  const el = document.getElementById('actionTypeGrid');
  el.innerHTML = '';
  ACTION_CARDS.forEach(c => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'act-card' + (draft.actionType === c.id ? ' active' : '');
    b.innerHTML = `<svg viewBox="0 0 24 24">${SVG_ICONS[c.ic] || SVG_ICONS.default}</svg><span>${c.label}</span>`;
    b.onclick = () => {
      draft.actionType = c.id;
      if (c.id === 'switch_app') { draft.iconKind = 'material'; draft.iconValue = 'apps'; }
      if (c.id === 'system' && !draft.params.command) draft.params.command = 'lock_screen';
      if (c.id === 'media' && !draft.params.command) draft.params.command = 'play_pause';
      if (c.id === 'toggle_state' && !draft.params.source) draft.params.source = 'local';
      if (c.id === 'live_info' && !draft.params.metric) draft.params.metric = 'clock';
      renderActionTypeGrid();
      renderActionFields();
      applyMetaDefaults(false);
      updateLivePreview();
      markDirty();
    };
    el.appendChild(b);
  });
}

function renderIconGallery() {
  const el = document.getElementById('iconGallery');
  el.innerHTML = '';
  ICON_GALLERY.forEach(ic => {
    const b = document.createElement('button');
    b.type = 'button';
    b.title = ic;
    b.className = 'ic-btn' + (draft.iconKind === 'material' && draft.iconValue === ic ? ' active' : '');
    b.innerHTML = `<svg viewBox="0 0 24 24">${SVG_ICONS[ic] || SVG_ICONS.default}</svg>`;
    b.onclick = () => {
      draft.iconKind = 'material';
      draft.iconValue = ic;
      draft.customIcon = true;
      document.getElementById('btnIconVal').value = ic;
      renderIconGallery();
      updateLivePreview();
      markDirty();
    };
    el.appendChild(b);
  });
}

function onManualIconInput() {
  const val = document.getElementById('btnIconVal').value.trim();
  draft.iconValue = val || 'smart_button';
  draft.customIcon = Boolean(val && val !== 'smart_button');
  if (val.startsWith('data:image/')) draft.iconKind = 'image';
  else if (SVG_ICONS[val.replace(/-/g, '_').toLowerCase()]) draft.iconKind = 'material';
  else if (/^\P{ASCII}/u.test(val)) draft.iconKind = 'emoji';
  else draft.iconKind = 'material';
  renderIconGallery();
  updateLivePreview();
  markDirty();
}

function handleIconImageUpload(evt) {
  const file = evt.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    draft.iconKind = 'image';
    draft.iconValue = String(reader.result || '');
    draft.autoFavicon = false;
    document.getElementById('btnIconVal').value = '(Custom image)';
    renderIconGallery();
    updateLivePreview();
    markDirty();
  };
  reader.readAsDataURL(file);
}

function renderColorSwatches() {
  const el = document.getElementById('colorSwatches');
  el.innerHTML = '';
  SWATCHES.forEach(hex => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'swatch' + (draft.bg.toLowerCase() === hex.toLowerCase() ? ' active' : '');
    b.style.background = hex;
    b.onclick = () => {
      draft.bg = hex;
      renderColorSwatches();
      updateLivePreview();
      markDirty();
    };
    el.appendChild(b);
  });
  const wrap = document.createElement('label');
  wrap.className = 'custom-color-wrap';
  wrap.title = 'Custom color';
  wrap.innerHTML = `<input type="color" value="${draft.bg}" />`;
  wrap.querySelector('input').oninput = (e) => {
    draft.bg = e.target.value;
    renderColorSwatches();
    updateLivePreview();
    markDirty();
  };
  el.appendChild(wrap);
}

function renderSpanButtons() {
  const cur = `${draft.rowSpan}x${draft.colSpan}`;
  document.querySelectorAll('#spanRow .span-btn').forEach(b => {
    b.classList.toggle('active', b.textContent.replace('×','x') === cur);
  });
}

function setSpanPreset(rs, cs) {
  draft.rowSpan = rs; draft.colSpan = cs;
  renderSpanButtons();
  markDirty();
}

function updateLivePreview() {
  const cap = document.getElementById('livePreviewCap');
  const inferred = inferActionMeta(draft.actionType, draft.params);
  const typed = document.getElementById('btnLabel').value.trim();
  const label = typed || inferred.label || 'Key';
  const iconVal = (draft.iconValue && draft.iconValue !== 'smart_button') ? draft.iconValue : inferred.icon;
  const tempBtn = {
    id: 'preview',
    position: { row: 0, col: 0, rowSpan: draft.rowSpan, colSpan: draft.colSpan },
    label,
    icon: { kind: draft.iconKind, value: iconVal },
    colors: { background: draft.bg, text: draft.fg },
    action: { type: draft.actionType, params: draft.params },
    toggle: draft.toggle,
  };
  const r = renderTileInnerHtml(tempBtn, draft.rowSpan, draft.colSpan);
  const catCol = CAT_COLORS[draft.actionType] || '#8f95a1';
  cap.style.background = r.bg || (draft.bg !== '#1b1e24' ? draft.bg : (draft.actionType === 'switch_app' || draft.actionType === 'live_info' ? '#1b1e24' : `color-mix(in oklab, ${catCol} 13%, #1b1e24)`));
  cap.style.padding = (r.appFull || r.cal) ? '0' : '6px';
  cap.innerHTML = r.html;
  const appSec = document.getElementById('appearanceSection');
  appSec.style.display = (draft.actionType === 'switch_app' && (appIcons[draft.params.appId] || appIcons[(draft.params.appId||'').toLowerCase()])) ? 'none' : 'block';
}

function renderAppPicker(filter = '') {
  const list = document.getElementById('appPickerList');
  if (!list) return;
  list.innerHTML = '';
  const q = filter.toLowerCase();
  const filtered = appsCache.filter(a => !q || `${a.name} ${a.appId}`.toLowerCase().includes(q));
  filtered.forEach(a => {
    const b = document.createElement('button');
    b.type = 'button';
    b.dataset.appPickId = a.appId;
    b.className = 'app-pick-item' + (draft.params.appId === a.appId ? ' active' : '');
    const op = a.running ? '1' : '0.5';
    const img = a.iconDataUri
      ? `<img src="${a.iconDataUri}" style="opacity:${op};" />`
      : `<span class="app-pick-fallback" style="width:22px;height:22px;border-radius:6px;background:var(--cap-hi);display:inline-flex;align-items:center;justify-content:center;font-size:11px;opacity:${op};">▤</span>`;
    b.innerHTML = `${img}<span>${escapeHtml(a.name)}</span>`;
    b.onclick = () => {
      draft.params.appId = a.appId;
      draft.params.name = a.name;
      if (a.iconDataUri) appIcons[a.appId] = a.iconDataUri;
      document.getElementById('btnLabel').value = a.name;
      const inp = document.getElementById('actAppId');
      if (inp) inp.value = a.appId;
      renderAppPicker(filter);
      updateLivePreview();
      markDirty();
    };
    list.appendChild(b);
  });
}

function renderActionFields() {
  const type = draft.actionType;
  const p = draft.params || {};
  const host = document.getElementById('actionFields');

  if (type === 'switch_app') {
    host.innerHTML = `
      <span class="sec-title">Choose App (${appsCache.length})</span>
      <input id="appSearchInp" class="clean-input" placeholder="Search ${appsCache.length} installed apps…" oninput="renderAppPicker(this.value)" />
      <div id="appPickerList" class="app-picker-list"></div>
      <input id="actAppId" class="clean-input mono" style="margin-top:8px; font-size:11px;" placeholder="Bundle ID / Executable" value="${escapeHtml(p.appId || '')}" oninput="draft.params.appId=this.value.trim(); updateLivePreview(); markDirty()" />`;
    renderAppPicker('');
  } else if (type === 'hotkey') {
    const keys = Array.isArray(p.keys) ? p.keys : ['cmd', 'c'];
    draft.params.keys = keys;
    const modSet = new Set(keys.map(k => String(k).toLowerCase()));
    const mainKey = keys.filter(k => !['cmd','command','ctrl','control','alt','option','shift'].includes(String(k).toLowerCase())).join('+') || 'c';
    const modDefs = [['cmd','⌘ Cmd'],['ctrl','⌃ Ctrl'],['alt','⌥ Alt'],['shift','⇧ Shift']];
    const quickKeys = ['space','tab','enter','backspace','f9','f12','[',']','\\'];
    host.innerHTML = `
      <span class="sec-title">Record or Build Manual Shortcut</span>
      <div class="rec-box">
        <input id="actKeys" class="clean-input mono" style="border:0; background:transparent; padding:4px;" value="${escapeHtml(keys.join('+'))}" oninput="draft.params.keys=this.value.split('+').map(s=>s.trim()).filter(Boolean); markDirty()" />
        <button id="recShortcutBtn" type="button" class="rec-btn" onclick="toggleShortcutRecord()">Record Keys</button>
      </div>
      <div style="display:flex; gap:5px; margin-top:8px;">
        ${modDefs.map(([m, lbl]) => `<button type="button" class="span-btn ${modSet.has(m)?'active':''}" onclick="toggleHotkeyMod('${m}')">${lbl}</button>`).join('')}
      </div>
      <div style="display:flex; gap:6px; margin-top:6px; align-items:center;">
        <input id="hkManualKey" class="clean-input mono" style="width:90px; padding:6px 8px; font-size:11px;" placeholder="Key" value="${escapeHtml(mainKey)}" oninput="setHotkeyMainKey(this.value)" />
        <div style="display:flex; gap:4px; flex-wrap:wrap; flex:1;">
          ${quickKeys.map(qk => `<button type="button" class="span-btn" style="flex:0; padding:0 7px; height:26px; font-size:10px;" onclick="setHotkeyMainKey('${qk === '\\' ? '\\\\' : qk}')">${escapeHtml(qk)}</button>`).join('')}
        </div>
      </div>`;
  } else if (type === 'media') {
    const cur = p.command || 'play_pause';
    draft.params.command = cur;
    const opts = [
      ['play_pause','Play / Pause'],['next','Next Track'],['previous','Previous'],
      ['volume_up','Volume +'],['volume_down','Volume −'],['volume_mute','Mute'],['set_volume','Volume Slider']
    ];
    host.innerHTML = `<span class="sec-title">Media Command</span><div class="choice-grid">${opts.map(([v,lbl]) =>
      `<button type="button" class="choice-pill ${cur===v?'active':''}" onclick="draft.params.command='${v}'; if('${v}'==='set_volume') draft.params.level=50; applyMetaDefaults(false); renderActionFields(); updateLivePreview(); markDirty()">${lbl}</button>`
    ).join('')}</div>`;
  } else if (type === 'system') {
    const cur = p.command || 'lock_screen';
    draft.params.command = cur;
    const opts = [
      ['lock_screen','Lock Screen'],['sleep','Sleep Mac/PC'],['screenshot','Screenshot'],
      ['show_desktop','Show Desktop'],['toggle_mic','Toggle Mic'],['toggle_wifi','Toggle Wi-Fi']
    ];
    host.innerHTML = `<span class="sec-title">System Control</span><div class="choice-grid">${opts.map(([v,lbl]) =>
      `<button type="button" class="choice-pill ${cur===v?'active':''}" onclick="draft.params.command='${v}'; applyMetaDefaults(false); renderActionFields(); updateLivePreview(); markDirty()">${lbl}</button>`
    ).join('')}</div>`;
  } else if (type === 'live_info') {
    const cur = p.metric || 'clock';
    draft.params.metric = cur;
    const opts = [
      ['clock','Clock'],['world_clock','World Clock'],['calendar','Calendar'],
      ['pomodoro','Pomodoro'],['stopwatch','Stopwatch'],['counter','Counter'],
      ['now_playing','Now Playing'],['audio_hud','Audio HUD'],['weather','Weather'],
      ['system_vitals','Vitals'],['network','Network'],['storage','Storage'],
      ['battery','Battery'],['uptime','Uptime'],['cpu','CPU %'],['ram','RAM %']
    ];
    let extra = '';
    if (cur === 'clock') {
      const ws = p.widgetStyle || 'apple_clock';
      extra = `<span class="sec-title" style="margin-top:8px;">Clock Style</span><div class="choice-grid">
        <button type="button" class="choice-pill ${ws!=='flip_clock'?'active':''}" onclick="draft.params.widgetStyle='apple_clock'; renderActionFields(); updateLivePreview(); markDirty()">StandBy</button>
        <button type="button" class="choice-pill ${ws==='flip_clock'?'active':''}" onclick="draft.params.widgetStyle='flip_clock'; renderActionFields(); updateLivePreview(); markDirty()">Flip Clock</button>
      </div>`;
    } else if (cur === 'pomodoro') {
      const mins = Number(p.durationMinutes || 25);
      extra = `<span class="sec-title" style="margin-top:8px;">Focus Minutes (Tap = Start/Pause · Hold = Reset)</span><div class="choice-grid">${[15,25,45,60].map(m =>
        `<button type="button" class="choice-pill ${mins===m?'active':''}" onclick="draft.params.durationMinutes=${m}; renderActionFields(); updateLivePreview(); markDirty()">${m} min</button>`
      ).join('')}</div>`;
    } else if (cur === 'weather') {
      extra = `<span class="sec-title" style="margin-top:8px;">City (blank = Auto-detect)</span>
        <input class="clean-input" placeholder="e.g. Mumbai, Tokyo, London" value="${escapeHtml(p.city || '')}" oninput="draft.params.city=this.value; updateLivePreview(); markDirty()" />`;
    }
    host.innerHTML = `<span class="sec-title">Apple Widget / Live Data</span><div class="choice-grid">${opts.map(([v,lbl]) =>
      `<button type="button" class="choice-pill ${cur===v?'active':''}" onclick="draft.params.metric='${v}'; draft.params.tapTogglePlay=('${v}'==='now_playing'); applyMetaDefaults(false); renderActionFields(); updateLivePreview(); markDirty()">${lbl}</button>`
    ).join('')}</div>${extra}`;
  } else if (type === 'toggle_state') {
    const cur = p.source || 'local';
    draft.params.source = cur;
    const tMeta = TOGGLE_PRESETS[cur] || TOGGLE_PRESETS.local;
    const onSt = (draft.toggle && draft.toggle.onState) || {};
    const onLblVal = onSt.label && !['Active','On'].includes(onSt.label) ? onSt.label : tMeta.onLabel;
    const onIconVal = (onSt.icon && onSt.icon.value && onSt.icon.value !== 'smart_button') ? onSt.icon.value : tMeta.onIcon;
    const opts = [['local','Local Toggle'],['mic_mute','Mic Mute'],['speaker_mute','Speakers'],['dnd','Focus / DND'],['dark_mode','Dark Mode']];
    host.innerHTML = `
      <span class="sec-title">Synced OS State</span>
      <div class="choice-grid" style="margin-bottom:8px;">${opts.map(([v,lbl]) =>
        `<button type="button" class="choice-pill ${cur===v?'active':''}" onclick="draft.params.source='${v}'; draft.customToggleOn=false; applyMetaDefaults(false); renderActionFields(); updateLivePreview(); markDirty()">${lbl}</button>`
      ).join('')}</div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:6px;">
        <input id="togOnLabel" class="clean-input" placeholder="ON label" value="${escapeHtml(onLblVal)}" oninput="draft.customToggleOn=true; markDirty()" />
        <input id="togOnIcon" class="clean-input mono" placeholder="ON icon" value="${escapeHtml(onIconVal)}" oninput="draft.customToggleOn=true; markDirty()" />
      </div>`;
  } else if (type === 'type_text') {
    host.innerHTML = `<span class="sec-title">Text / Snippet</span><textarea id="actText" rows="3" class="clean-textarea" placeholder="Text to type or paste…" oninput="draft.params.text=this.value; draft.params.paste=true; markDirty()">${escapeHtml(p.text || '')}</textarea>`;
  } else if (type === 'open_target') {
    const curBrowser = p.browser || '';
    const reuseTab = p.reuseTab !== false;
    draft.params.reuseTab = reuseTab;
    const browsers = appsCache.filter(a => BROWSER_IDS.has(a.appId));
    const browserPills = [
      `<button type="button" class="app-pick-item ${curBrowser===''?'active':''}" onclick="draft.params.browser=''; renderActionFields(); markDirty()"><span style="width:22px;height:22px;border-radius:6px;background:var(--cap-hi);display:inline-flex;align-items:center;justify-content:center;font-size:11px;">🌐</span><span>Default Browser</span></button>`,
      ...browsers.map(a => {
        const img = a.iconDataUri ? `<img src="${a.iconDataUri}" />` : `<span style="width:22px;height:22px;border-radius:6px;background:var(--cap-hi);display:inline-flex;align-items:center;justify-content:center;font-size:11px;">🌐</span>`;
        const shortName = a.name.replace(' Browser', '').replace('Google ', '');
        return `<button type="button" class="app-pick-item ${curBrowser===a.appId?'active':''}" onclick="draft.params.browser='${escapeHtml(a.appId)}'; renderActionFields(); markDirty()">${img}<span>${escapeHtml(shortName)}</span></button>`;
      })
    ].join('');
    host.innerHTML = `
      <span class="sec-title">URL or File Path</span>
      <div class="rec-box">
        <input id="actTarget" class="clean-input mono" style="border:0; background:transparent; padding:4px;" placeholder="https://github.com" value="${escapeHtml(p.target || 'https://')}" oninput="onUrlTargetInput(this.value)" onblur="fetchFaviconForUrl(this.value, false)" />
        <button id="favFetchBtn" type="button" class="rec-btn" onclick="fetchFaviconForUrl(document.getElementById('actTarget').value, true)">Favicon</button>
      </div>
      <span class="sec-title" style="margin-top:10px;">Open In Which Browser?</span>
      <div class="choice-grid">${browserPills}</div>
      <button type="button" class="choice-pill ${reuseTab?'active':''}" style="width:100%; margin-top:8px; justify-content:space-between;" onclick="draft.params.reuseTab=!draft.params.reuseTab; renderActionFields(); markDirty()">
        <span>Focus open tab if already open</span>
        <span style="font-size:11px; font-weight:700;">${reuseTab ? 'ON' : 'OFF'}</span>
      </button>`;
  } else if (type === 'macro') {
    const stepsJson = JSON.stringify(Array.isArray(p.steps) ? p.steps : [{ action: { type: 'hotkey', params: { keys: ['cmd', 'c'] } }, delayMs: 250 }], null, 2);
    host.innerHTML = `<span class="sec-title">Macro Sequence (JSON)</span><textarea id="actMacroSteps" rows="4" class="clean-textarea mono" style="font-size:11px;" oninput="markDirty()">${escapeHtml(stepsJson)}</textarea>`;
  } else if (type === 'folder') {
    const openBtn = editingButtonRef && editingButtonRef.id
      ? `<button type="button" class="primary" style="width:100%; margin-bottom:8px;" onclick="openFolderById('${escapeHtml(editingButtonRef.id)}')">Open Folder Sub-Grid →</button>`
      : `<div style="font-size:11px; color:var(--muted); margin-bottom:6px;">Apply tile first to edit buttons inside this folder.</div>`;
    host.innerHTML = `${openBtn}<span class="sec-title">Folder Name</span><input id="actFolderTitle" class="clean-input" value="${escapeHtml(p.title || 'Folder')}" oninput="draft.params.title=this.value; markDirty()" />`;
  } else if (type === 'page_switch') {
    const dir = p.direction || 'next';
    draft.params.direction = dir;
    host.innerHTML = `<span class="sec-title">Switch Page Direction</span><div class="choice-grid">
      <button type="button" class="choice-pill ${dir==='next'?'active':''}" onclick="draft.params.direction='next'; renderActionFields(); markDirty()">Next Page →</button>
      <button type="button" class="choice-pill ${dir==='prev'?'active':''}" onclick="draft.params.direction='prev'; renderActionFields(); markDirty()">← Prev Page</button>
    </div>`;
  } else if (type === 'run_script') {
    host.innerHTML = `<span class="sec-title">Allowlisted Script ID</span><input id="actScriptId" class="clean-input mono" value="${escapeHtml(p.scriptId || '')}" oninput="draft.params.scriptId=this.value.trim(); markDirty()" />`;
  } else {
    host.innerHTML = '';
  }
}

let favDebounce = null;
function onUrlTargetInput(val) {
  draft.params.target = val.trim();
  markDirty();
  if (favDebounce) clearTimeout(favDebounce);
  favDebounce = setTimeout(() => fetchFaviconForUrl(val, false), 550);
}

async function fetchFaviconForUrl(rawUrl, forceOverride) {
  const url = (rawUrl || '').trim();
  if (!url || (!url.includes('.') && !url.startsWith('http'))) return false;
  const btn = document.getElementById('favFetchBtn');
  if (btn) btn.textContent = '…';
  try {
    const res = await fetch('/api/favicon?url=' + encodeURIComponent(url));
    const data = await res.json();
    if (data && data.iconDataUri) {
      if (forceOverride || draft.iconKind !== 'image' || draft.autoFavicon) {
        draft.iconKind = 'image';
        draft.iconValue = data.iconDataUri;
        draft.autoFavicon = true;
        document.getElementById('btnIconVal').value = `(Favicon: ${data.domain})`;
        renderIconGallery();
        updateLivePreview();
      }
      const lblEl = document.getElementById('btnLabel');
      if (lblEl && (!lblEl.value.trim() || lblEl.value === 'Key' || lblEl.value === 'New Key') && data.domain) {
        const hostRoot = data.domain.replace(/^www\./, '').split('.')[0] || data.domain;
        lblEl.value = hostRoot.charAt(0).toUpperCase() + hostRoot.slice(1);
        updateLivePreview();
      }
      markDirty();
      return true;
    }
  } catch (e) {
    // Ignore transient network errors
  } finally {
    if (btn) btn.textContent = 'Favicon';
  }
  return false;
}

function toggleLongPressSection() {
  const box = document.getElementById('lpFieldsBox');
  const open = box.style.display === 'none';
  box.style.display = open ? 'flex' : 'none';
  document.getElementById('lpToggleBtn').textContent = open ? '− Long-press action' : '+ Long-press action';
}

function longPressParamSummary(lp) {
  const p = lp.params || {};
  if (lp.type === 'hotkey') return Array.isArray(p.keys) ? p.keys.join('+') : '';
  if (lp.type === 'media' || lp.type === 'system') return p.command || '';
  if (lp.type === 'open_target') return p.target || '';
  if (lp.type === 'type_text') return p.text || '';
  if (lp.type === 'switch_app') return p.appId || '';
  if (lp.type === 'run_script') return p.scriptId || '';
  return '';
}

function toggleHotkeyMod(mod) {
  const cur = Array.isArray(draft.params.keys) ? draft.params.keys.map(k => String(k).toLowerCase()) : [];
  const mods = ['cmd', 'ctrl', 'alt', 'shift'];
  const activeMods = new Set(cur.filter(k => mods.includes(k)));
  if (activeMods.has(mod)) activeMods.delete(mod); else activeMods.add(mod);
  const rest = cur.filter(k => !mods.includes(k));
  const next = [...mods.filter(m => activeMods.has(m)), ...(rest.length ? rest : ['c'])];
  draft.params.keys = next;
  renderActionFields();
  markDirty();
}

function setHotkeyMainKey(val) {
  const clean = String(val || '').trim().toLowerCase();
  const cur = Array.isArray(draft.params.keys) ? draft.params.keys.map(k => String(k).toLowerCase()) : [];
  const mods = ['cmd', 'ctrl', 'alt', 'shift'].filter(m => cur.includes(m));
  draft.params.keys = clean ? [...mods, clean] : mods;
  const inp = document.getElementById('actKeys');
  if (inp) inp.value = draft.params.keys.join('+');
  const mk = document.getElementById('hkManualKey');
  if (mk && mk.value !== val) mk.value = clean;
  markDirty();
}

let recordingTargetMode = 'inspector';
function toggleShortcutRecord() {
  recordingShortcut = !recordingShortcut;
  recordingTargetMode = 'inspector';
  const btn = document.getElementById('recShortcutBtn');
  if (!btn) return;
  btn.classList.toggle('recording', recordingShortcut);
  btn.textContent = recordingShortcut ? 'Press keys…' : 'Record Keys';
}

function toggleManualRecord() {
  recordingShortcut = !recordingShortcut;
  recordingTargetMode = 'manual';
  const btn = document.getElementById('manRecBtn');
  if (!btn) return;
  btn.classList.toggle('recording', recordingShortcut);
  btn.textContent = recordingShortcut ? 'Press…' : 'Record';
}

window.addEventListener('keydown', (e) => {
  if (!recordingShortcut) return;
  e.preventDefault(); e.stopPropagation();
  const keys = [];
  if (e.metaKey) keys.push('cmd');
  if (e.ctrlKey) keys.push('ctrl');
  if (e.altKey) keys.push('alt');
  if (e.shiftKey) keys.push('shift');
  const k = e.key.toLowerCase();
  if (!['meta', 'control', 'alt', 'shift'].includes(k)) {
    const mapped = k === ' ' ? 'space' : (k === 'escape' ? 'esc' : k);
    if (recordingTargetMode === 'manual') {
      document.querySelectorAll('#manMods .span-btn').forEach(b => {
        b.classList.toggle('active', keys.includes(b.dataset.mod));
      });
      const mk = document.getElementById('manKey');
      if (mk) mk.value = mapped;
      recordingShortcut = false;
      const mb = document.getElementById('manRecBtn');
      if (mb) { mb.classList.remove('recording'); mb.textContent = 'Record'; }
      return;
    }
    keys.push(mapped);
    const inp = document.getElementById('actKeys');
    if (inp) inp.value = keys.join('+');
    draft.params.keys = keys;
    recordingShortcut = false;
    const rec = document.getElementById('recShortcutBtn');
    if (rec) { rec.classList.remove('recording'); rec.textContent = 'Record Keys'; }
    markDirty();
  }
}, true);

async function applyButtonEdit() {
  if (!selectedCoord) return;
  const pg = currentSurface().surface;
  const existingIdx = pg.buttons.findIndex(b => b.position.row === selectedCoord.row && b.position.col === selectedCoord.col);
  const existing = existingIdx >= 0 ? pg.buttons[existingIdx] : null;
  const type = draft.actionType;
  let params = JSON.parse(JSON.stringify(draft.params || {}));

  if (type === 'open_target') {
    const rawTarget = ((document.getElementById('actTarget') && document.getElementById('actTarget').value) || params.target || '').trim();
    params.target = rawTarget;
    if (rawTarget && draft.iconKind !== 'image') {
      await fetchFaviconForUrl(rawTarget, false);
    }
  } else if (type === 'hotkey') {
    const raw = (document.getElementById('actKeys') && document.getElementById('actKeys').value) || 'cmd+c';
    params = { keys: raw.split('+').map(s => s.trim()).filter(Boolean) };
  } else if (type === 'macro') {
    try { params = { steps: JSON.parse(document.getElementById('actMacroSteps').value) }; }
    catch { notifyStudio('Macro steps must be valid JSON array'); return; }
  } else if (type === 'folder') {
    const prevFolder = editingButtonRef && editingButtonRef.action && editingButtonRef.action.type === 'folder' ? editingButtonRef.action.params : {};
    params = {
      title: (document.getElementById('actFolderTitle') && document.getElementById('actFolderTitle').value.trim()) || document.getElementById('btnLabel').value.trim() || 'Folder',
      rows: prevFolder.rows || pg.rows || 3,
      cols: prevFolder.cols || pg.cols || 6,
      buttons: Array.isArray(prevFolder.buttons) ? prevFolder.buttons : [],
    };
  } else if (type === 'live_info') {
    const m = params.metric || 'clock';
    params.metric = m;
    if (m === 'now_playing') { params.widgetStyle = 'apple_music'; params.tapTogglePlay = true; }
    else if (m === 'calendar') params.widgetStyle = 'apple_calendar';
    else if (m === 'system_vitals') params.widgetStyle = 'apple_vitals';
    else if (m === 'clock' && !params.widgetStyle) params.widgetStyle = 'apple_clock';
  }

  const reqRs = Math.max(1, Math.min(pg.rows - selectedCoord.row, draft.rowSpan || 1));
  const reqCs = Math.max(1, Math.min(pg.cols - selectedCoord.col, draft.colSpan || 1));
  if (hasCollision(pg.buttons, existing ? existing.id : null, selectedCoord.row, selectedCoord.col, reqRs, reqCs, pg.rows, pg.cols)) {
    notifyStudio(`Size ${reqRs}×${reqCs} overlaps another tile or exceeds the grid.`);
    return;
  }

  const inferred = inferActionMeta(type, params);
  const rawLbl = document.getElementById('btnLabel').value.trim();
  const label = (rawLbl && rawLbl !== 'Key') ? rawLbl : (params.name || inferred.label || 'Key');
  const rawIconVal = draft.iconValue || 'smart_button';
  const resolvedIconVal = (rawIconVal === 'smart_button' && inferred.icon !== 'smart_button') ? inferred.icon : rawIconVal;
  const icon = { kind: draft.iconKind, value: resolvedIconVal };
  const colors = { background: draft.bg, text: draft.fg };

  let toggleSpec = null;
  if (type === 'toggle_state') {
    const src = params.source || 'local';
    const tMeta = TOGGLE_PRESETS[src] || TOGGLE_PRESETS.local;
    const onLbl = (document.getElementById('togOnLabel') && document.getElementById('togOnLabel').value.trim()) || tMeta.onLabel;
    const onIco = (document.getElementById('togOnIcon') && document.getElementById('togOnIcon').value.trim()) || tMeta.onIcon || icon.value;
    toggleSpec = {
      stateSource: src,
      offState: { label, icon, colors, action: { type: 'toggle_state', params: { source: src, active: false } } },
      onState: { label: onLbl, icon: { kind: 'material', value: onIco }, colors: { background: colors.background, text: '#34d27b' }, action: { type: 'toggle_state', params: { source: src, active: true } } },
    };
  }

  let longPressAction = null;
  const lpType = document.getElementById('lpActionType').value;
  const lpVal = document.getElementById('lpActionVal').value.trim();
  if (lpType) {
    let lpParams = {};
    if (lpType === 'hotkey') lpParams = { keys: lpVal.split('+').map(s => s.trim()).filter(Boolean) };
    else if (lpType === 'media' || lpType === 'system') lpParams = { command: lpVal || (lpType === 'media' ? 'play_pause' : 'lock_screen') };
    else if (lpType === 'open_target') lpParams = { target: lpVal };
    else if (lpType === 'type_text') lpParams = { text: lpVal, paste: true };
    else if (lpType === 'switch_app') lpParams = { appId: lpVal };
    else if (lpType === 'run_script') lpParams = { scriptId: lpVal };
    longPressAction = { type: lpType, params: lpParams };
  }

  const btn = {
    id: existing ? existing.id : `btn-${Date.now().toString(36)}`,
    position: { row: selectedCoord.row, col: selectedCoord.col, rowSpan: reqRs, colSpan: reqCs },
    label, icon, colors,
    action: { type, params },
    longPressAction,
    toggle: toggleSpec,
  };
  editingButtonRef = btn;
  if (existingIdx >= 0) pg.buttons[existingIdx] = btn; else pg.buttons.push(btn);
  markDirty();
  renderGrid();
}

function deleteSelectedButton() {
  if (!selectedCoord) return;
  const pg = currentSurface().surface;
  pg.buttons = pg.buttons.filter(b => !(b.position.row === selectedCoord.row && b.position.col === selectedCoord.col));
  selectedCoord = null; editingButtonRef = null;
  markDirty();
  renderAll();
}

function changeGridSize() {
  const [r, c] = document.getElementById('gridSizeSelect').value.split('x').map(Number);
  const { surface, folderBtn } = currentSurface();
  surface.rows = r; surface.cols = c;
  if (folderBtn) { folderBtn.action.params.rows = r; folderBtn.action.params.cols = c; }
  else { currentPage().rows = r; currentPage().cols = c; }
  markDirty();
  renderGrid();
}

function notifyStudio(message) {
  const el = document.getElementById('statusNote');
  if (el) el.textContent = message;
  openStudioDialog({ mode: 'alert', title: 'Notice', message });
}

let studioDialogResolver = null;
let studioDialogMode = 'prompt';

function openStudioDialog({ mode = 'prompt', title = '', message = '', defaultValue = '', okLabel = 'OK' }) {
  return new Promise(resolve => {
    studioDialogResolver = resolve;
    studioDialogMode = mode;
    document.getElementById('dialogTitle').textContent = title;
    const msgEl = document.getElementById('dialogMessage');
    if (message) { msgEl.textContent = message; msgEl.style.display = 'block'; }
    else { msgEl.textContent = ''; msgEl.style.display = 'none'; }
    const inp = document.getElementById('dialogInput');
    if (mode === 'prompt') {
      inp.style.display = 'block';
      inp.value = defaultValue || '';
    } else {
      inp.style.display = 'none';
    }
    const cancelBtn = document.getElementById('dialogCancelBtn');
    cancelBtn.style.display = mode === 'alert' ? 'none' : 'inline-flex';
    document.getElementById('dialogOkBtn').textContent = okLabel;
    document.getElementById('dialogBackdrop').classList.add('open');
    if (mode === 'prompt') {
      setTimeout(() => { inp.focus(); inp.select(); }, 30);
    }
  });
}

function closeStudioDialog(result) {
  document.getElementById('dialogBackdrop').classList.remove('open');
  const fn = studioDialogResolver;
  studioDialogResolver = null;
  if (fn) fn(result);
}

function confirmStudioDialog() {
  if (studioDialogMode === 'prompt') {
    const val = (document.getElementById('dialogInput').value || '').trim();
    closeStudioDialog(val || null);
  } else {
    closeStudioDialog(true);
  }
}

async function addPage() {
  const name = await openStudioDialog({
    mode: 'prompt',
    title: 'New Page',
    defaultValue: `Page ${currentProfile().pages.length + 1}`,
    okLabel: 'Create Page',
  });
  if (!name) return;
  currentProfile().pages.push({ id: `page-${Date.now().toString(36)}`, name, rows: 3, cols: 6, buttons: [] });
  activePageIdx = currentProfile().pages.length - 1; folderStack = []; selectedCoord = null;
  markDirty(); renderAll();
}

async function addProfile() {
  const name = await openStudioDialog({
    mode: 'prompt',
    title: 'New Profile',
    defaultValue: `Profile ${cfg.profiles.length + 1}`,
    okLabel: 'Create Profile',
  });
  if (!name) return;
  cfg.profiles.push({ id: `profile-${Date.now().toString(36)}`, name, linkedAppIds: [], pages: [{ id: `page-${Date.now().toString(36)}`, name: 'Main', rows: 3, cols: 6, buttons: [] }] });
  activeProfileIdx = cfg.profiles.length - 1; activePageIdx = 0; folderStack = []; selectedCoord = null;
  markDirty(); renderAll();
}

function deletePage(idx) {
  const p = currentProfile();
  if (p.pages.length <= 1) return;
  p.pages.splice(idx, 1);
  activePageIdx = Math.max(0, Math.min(activePageIdx, p.pages.length - 1));
  folderStack = []; selectedCoord = null; markDirty(); renderAll();
}

function deleteProfile(idx) {
  if (cfg.profiles.length <= 1) return;
  cfg.profiles.splice(idx, 1);
  activeProfileIdx = Math.max(0, Math.min(activeProfileIdx, cfg.profiles.length - 1));
  activePageIdx = 0; folderStack = []; selectedCoord = null; markDirty(); renderAll();
}

async function clearCurrentPage() {
  const pg = currentSurface().surface;
  if (!pg.buttons.length) return;
  const confirmed = await openStudioDialog({
    mode: 'confirm',
    title: 'Clear Page',
    message: 'Clear all tiles on this page?',
    okLabel: 'Clear Tiles',
  });
  if (!confirmed) return;
  pg.buttons = []; selectedCoord = null; markDirty(); renderAll();
}

function closeModal(id) { document.getElementById(id).classList.remove('open'); }

let tplFilterMode = 'all';

function setTplFilter(mode, btn) {
  tplFilterMode = mode;
  document.querySelectorAll('#tplFilterRow .pill-tab').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  renderTemplatesModalBody();
}

function renderTemplatesModalBody() {
  const grid = document.getElementById('tplGrid');
  const manual = document.getElementById('manualShortcutPanel');
  if (tplFilterMode === 'manual') {
    grid.style.display = 'none';
    manual.style.display = 'flex';
    return;
  }
  manual.style.display = 'none';
  grid.style.display = 'grid';
  grid.innerHTML = '';
  const items = templatesCache.filter(t => tplFilterMode === 'all' || (t.category || 'general') === tplFilterMode);
  items.forEach(t => {
    const card = document.createElement('div');
    card.className = 'tpl-card';
    card.innerHTML = `
      <div class="tpl-head">
        <span class="tpl-icon" style="color:${t.accent}; background:color-mix(in oklab, ${t.accent} 18%, transparent)"><svg viewBox="0 0 24 24">${SVG_ICONS[t.icon] || SVG_ICONS.default}</svg></span>
        <div><div style="font-size:14px; font-weight:600;">${escapeHtml(t.name)}</div><div style="font-size:11px; color:var(--dim);">${t.rows}×${t.cols} · ${t.buttons.length} tiles</div></div>
      </div>
      <div style="font-size:12px; color:var(--muted); line-height:1.45;">${escapeHtml(t.description)}</div>
      <div class="tpl-actions">
        <button class="primary" onclick="applyTemplate('${t.id}', 'fill')">Fill Page</button>
        <button onclick="applyTemplate('${t.id}', 'page')">+ Page</button>
        <button onclick="applyTemplate('${t.id}', 'profile')">+ Profile</button>
      </div>`;
    grid.appendChild(card);
  });
}

function addManualShortcutTile() {
  const label = (document.getElementById('manLabel').value || '').trim();
  const key = (document.getElementById('manKey').value || '').trim().toLowerCase();
  const mods = [...document.querySelectorAll('#manMods .span-btn.active')].map(b => b.dataset.mod);
  if (!key) { notifyStudio('Enter or record a target key first.'); return; }
  const keys = [...mods, key];
  const surf = currentSurface().surface;
  let placed = null;
  for (let r = 0; r < surf.rows && !placed; r++)
    for (let c = 0; c < surf.cols && !placed; c++)
      if (!hasCollision(surf.buttons, null, r, c, 1, 1, surf.rows, surf.cols)) placed = { row: r, col: c };
  if (!placed) { notifyStudio('No empty slots remaining on this page.'); return; }
  const btn = {
    id: `hk-${Date.now().toString(36)}-${Math.random().toString(36).slice(2,5)}`,
    position: { row: placed.row, col: placed.col, rowSpan: 1, colSpan: 1 },
    label: label || keys.join('+').toUpperCase(),
    icon: { kind: 'material', value: 'keyboard' },
    colors: { background: '#1b1e24', text: '#8b7cf6' },
    action: { type: 'hotkey', params: { keys } },
    longPressAction: null,
    toggle: null,
  };
  surf.buttons.push(btn);
  markDirty();
  renderAll();
  document.getElementById('manLabel').value = '';
  document.getElementById('manKey').value = '';
  document.getElementById('manStatus').textContent = `Added "${btn.label}" (${keys.join('+')}) at Row ${placed.row + 1}, Col ${placed.col + 1}`;
}

async function openTemplatesModal() {
  document.getElementById('tplBackdrop').classList.add('open');
  const data = await (await fetch('/api/templates')).json();
  templatesCache = data.templates || [];
  widgetsCache = data.widgets || widgetsCache;
  renderTemplatesModalBody();
}

function applyTemplate(tplId, mode) {
  const tpl = templatesCache.find(t => t.id === tplId);
  if (!tpl) return;
  const freshButtons = JSON.parse(JSON.stringify(tpl.buttons));
  if (mode === 'fill') { const pg = currentPage(); pg.rows = tpl.rows; pg.cols = tpl.cols; pg.buttons = freshButtons; }
  else if (mode === 'page') { const p = currentProfile(); p.pages.push({ id: `page-${Date.now().toString(36)}`, name: tpl.name, rows: tpl.rows, cols: tpl.cols, buttons: freshButtons }); activePageIdx = p.pages.length - 1; }
  else if (mode === 'profile') { cfg.profiles.push({ id: `profile-${Date.now().toString(36)}`, name: tpl.name, linkedAppIds: tpl.linkedAppIds || [], pages: [{ id: `page-${Date.now().toString(36)}`, name: 'Main', rows: tpl.rows, cols: tpl.cols, buttons: freshButtons }] }); activeProfileIdx = cfg.profiles.length - 1; activePageIdx = 0; }
  folderStack = []; selectedCoord = null; closeModal('tplBackdrop'); markDirty(); renderAll();
}

let widgetCatFilter = 'All';
async function openWidgetsModal() {
  document.getElementById('widgetBackdrop').classList.add('open');
  const data = await (await fetch('/api/templates')).json();
  widgetsCache = data.widgets || [];
  renderWidgetsModalBody();
}

function renderWidgetsModalBody() {
  const cats = ['All', ...Array.from(new Set(widgetsCache.map(w => w.category || 'Widgets')))];
  const pills = document.getElementById('widgetCatPills');
  if (pills) {
    pills.innerHTML = cats.map(c => `<button type="button" class="choice-pill ${widgetCatFilter===c?'active':''}" onclick="widgetCatFilter='${escapeHtml(c)}'; renderWidgetsModalBody()">${escapeHtml(c)}</button>`).join('');
  }
  const grid = document.getElementById('widgetGrid');
  grid.innerHTML = '';
  widgetsCache.filter(w => widgetCatFilter === 'All' || (w.category || 'Widgets') === widgetCatFilter).forEach(w => {
    const card = document.createElement('div');
    card.className = 'tpl-card';
    card.innerHTML = `
      <div class="tpl-head">
        <span class="tpl-icon" style="color:${w.accent}; background:color-mix(in oklab, ${w.accent} 18%, transparent)"><svg viewBox="0 0 24 24">${SVG_ICONS[w.icon] || SVG_ICONS.default}</svg></span>
        <div><div style="font-size:14px; font-weight:600;">${escapeHtml(w.name)}</div><div style="font-size:11px; color:var(--dim);">${escapeHtml(w.sizeLabel)} · ${escapeHtml(w.category || 'Widget')}</div></div>
      </div>
      <div style="font-size:12px; color:var(--muted); line-height:1.45;">${escapeHtml(w.description)}</div>
      <div class="tpl-actions"><button class="primary" onclick="insertWidget('${w.id}')">+ Add to Page</button></div>`;
    grid.appendChild(card);
  });
}

function insertWidget(widgetId) {
  const w = widgetsCache.find(x => x.id === widgetId);
  if (!w) return;
  const surf = currentSurface().surface;
  const rs = Math.min(surf.rows, w.rowSpan || 1), cs = Math.min(surf.cols, w.colSpan || 1);
  let placed = null;
  if (selectedCoord && !hasCollision(surf.buttons, null, selectedCoord.row, selectedCoord.col, rs, cs, surf.rows, surf.cols)) {
    placed = { row: selectedCoord.row, col: selectedCoord.col };
  } else {
    for (let r = 0; r <= surf.rows - rs && !placed; r++)
      for (let c = 0; c <= surf.cols - cs && !placed; c++)
        if (!hasCollision(surf.buttons, null, r, c, rs, cs, surf.rows, surf.cols)) placed = { row: r, col: c };
  }
  if (!placed) { notifyStudio(`No ${rs}×${cs} space free on this page.`); return; }
  const btn = JSON.parse(JSON.stringify(w.button));
  btn.id = `w-${Date.now().toString(36)}-${Math.random().toString(36).slice(2,6)}`;
  btn.position = { row: placed.row, col: placed.col, rowSpan: rs, colSpan: cs };
  surf.buttons.push(btn);
  closeModal('widgetBackdrop'); markDirty(); selectSlot(placed.row, placed.col, btn);
}

function openSettingsModal() {
  document.getElementById('settingsBackdrop').classList.add('open');
  const inp = document.getElementById('settingsAppSearch');
  if (inp) inp.value = '';
  renderSettingsAppLinks('');
  renderDevices();
}

function renderSettingsAppLinks(filter = '') {
  const p = currentProfile();
  document.getElementById('autoSwitchTitle').textContent = `Auto-Switch "${p.name}" on Active App`;
  const list = document.getElementById('settingsAppLinks');
  list.innerHTML = '';
  const linked = new Set(p.linkedAppIds || []);
  const q = filter.toLowerCase();
  appsCache.filter(a => !q || `${a.name} ${a.appId}`.toLowerCase().includes(q)).forEach(a => {
    const b = document.createElement('button');
    b.type = 'button';
    b.dataset.appPickId = a.appId;
    b.className = 'app-pick-item' + (linked.has(a.appId) ? ' active' : '');
    const op = a.running ? '1' : '0.5';
    const img = a.iconDataUri
      ? `<img src="${a.iconDataUri}" style="opacity:${op};" />`
      : `<span class="app-pick-fallback" style="width:22px;height:22px;border-radius:6px;background:var(--cap-hi);display:inline-flex;align-items:center;justify-content:center;font-size:11px;opacity:${op};">▤</span>`;
    b.innerHTML = `${img}<span>${escapeHtml(a.name)}</span>`;
    b.onclick = () => {
      if (linked.has(a.appId)) p.linkedAppIds = (p.linkedAppIds || []).filter(x => x !== a.appId);
      else p.linkedAppIds = [...(p.linkedAppIds || []), a.appId];
      markDirty();
      renderSettingsAppLinks(filter);
    };
    list.appendChild(b);
  });
}

function renderDevices() {
  const el = document.getElementById('devicesList');
  const devs = (cfg.security && cfg.security.pairedDevices) || [];
  if (!devs.length) { el.innerHTML = '<div style="font-size:12px;color:var(--muted)">No paired phones yet.</div>'; return; }
  el.innerHTML = '';
  devs.forEach(d => {
    const row = document.createElement('div');
    row.className = 'dev-item';
    row.innerHTML = `<span style="font-size:16px;">📱</span><div style="flex:1;min-width:0;"><div style="font-size:13px;font-weight:600;${d.revoked?'text-decoration:line-through;color:var(--dim)':''}">${escapeHtml(d.deviceName || d.deviceId)}</div><div style="font-size:11px;color:var(--muted);">${d.revoked ? 'Revoked' : 'Active'}</div></div>`;
    if (!d.revoked) {
      const btn = document.createElement('button');
      btn.className = 'danger-outline';
      btn.style.height = '28px'; btn.textContent = 'Revoke';
      btn.onclick = async () => { await fetch(`/api/devices/${encodeURIComponent(d.deviceId)}/revoke`, { method: 'POST' }); await init(); renderDevices(); };
      row.appendChild(btn);
    }
    el.appendChild(row);
  });
}

async function saveAndSync() {
  const syncBtn = document.getElementById('syncBtn');
  syncBtn.textContent = 'Syncing…';
  const res = await fetch('/api/config', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cfg) });
  if (!res.ok) { document.getElementById('statusNote').textContent = 'Save failed: ' + await res.text(); syncBtn.textContent = 'Save & Sync'; return; }
  const data = await res.json();
  cfg = data.config; appIcons = data.appIcons || appIcons;
  if (typeof data.connectedClients === 'number') updateConnLine(data.connectedClients);
  markDirty(false);
  syncBtn.textContent = '✓ Synced';
  const liveCount = Number(data.connectedClients || 0);
  document.getElementById('statusNote').textContent = liveCount > 0
    ? `Saved and synced live to ${liveCount} connected ${liveCount === 1 ? 'phone' : 'phones'}.`
    : 'Saved locally (0 phones currently connected).';
}

async function exportConfig() {
  try {
    const res = await fetch('/api/config/export');
    const txt = await res.text();
    if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.nativeSaveFile) {
      window.webkit.messageHandlers.nativeSaveFile.postMessage({ filename: 'mobile-deck-config.json', content: txt });
      return;
    }
    const blob = new Blob([txt], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'mobile-deck-config.json';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
  } catch (e) {
    window.location.href = '/api/config/export';
  }
}

async function importConfig(evt) {
  const file = evt.target.files[0];
  if (!file) return;
  const res = await fetch('/api/config/import', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: await file.text() });
  if (!res.ok) { document.getElementById('statusNote').textContent = 'Import failed: ' + await res.text(); return; }
  const data = await res.json();
  cfg = data.config; appIcons = data.appIcons || appIcons;
  activeProfileIdx = 0; activePageIdx = 0; folderStack = []; selectedCoord = null;
  markDirty(false); renderAll(); closeModal('settingsBackdrop');
  document.getElementById('statusNote').textContent = 'Imported config and synced to phone.';
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

init();
</script>
</body>
</html>
"""
