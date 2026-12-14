/* ==========================================================================
   Olist Store Unified 3D Interactive Engine — Retail Lakehouse Portal
   - Dark-First persistence (olist_portal_theme)
   - Portal Navigation Strip + Presentation Mode (ArrowLeft / ArrowRight / Esc)
   - Bespoke Three.js r128 3D Scenes with Projected Floating Labels, Edge Tags,
     Raycaster Click Inspection, and Jump-to-Section Links (plus 2D fallback)
   ========================================================================== */
(function () {
  "use strict";

  var THEME_KEY = "olist_portal_theme";

  var PORTAL_PAGES = [
    { hrefEn: "index.html", hrefAr: "index_AR.html", en: "Portal 3D", ar: "البوابة 3D" },
    { hrefEn: "Chapter_01_Sources_SQL_Mongo_EN.html", hrefAr: "Chapter_01_Sources_SQL_Mongo_AR.html", en: "Ch.1 Sources", ar: "الفصل 1: المصادر" },
    { hrefEn: "Chapter_02_Azure_Fabric_Bronze_EN.html", hrefAr: "Chapter_02_Azure_Fabric_Bronze_AR.html", en: "Ch.2 Azure & Bronze", ar: "الفصل 2: Azure وBronze" },
    { hrefEn: "Chapter_03_Silver_Solution_Story_EN.html", hrefAr: "Chapter_03_Silver_Solution_Story_AR.html", en: "Ch.3 Silver Story", ar: "الفصل 3: قصة Silver" },
    { hrefEn: "Chapter_04_Streaming_Simulator_EN.html", hrefAr: "Chapter_04_Streaming_Simulator_AR.html", en: "Ch.4 Streaming & Sim", ar: "الفصل 4: الـ Simulator والبث" },
    { hrefEn: "Chapter_05_Governance_Observability_EN.html", hrefAr: "Chapter_05_Governance_Observability_AR.html", en: "Ch.5 Governance & BI", ar: "الفصل 5: الحوكمة و BI" },
    { hrefEn: "Business_and_Gold_Blueprint_EN.html", hrefAr: "Business_and_Gold_Blueprint_AR.html", en: "Blueprint", ar: "مخطط Gold" },
    { hrefEn: "Project_Journey_Status_EN.html", hrefAr: "Project_Journey_Status_AR.html", en: "Journey", ar: "رحلة المشروع" },
    { hrefEn: "Gold_SCD2_Master_Guide_EN.html", hrefAr: "Gold_SCD2_Master_Guide_AR.html", en: "SCD2 Guide", ar: "دليل SCD2" },
    { hrefEn: "Team_End_to_End_Setup_Guide_EN.html", hrefAr: "Team_End_to_End_Setup_Guide_AR.html", en: "Team Setup", ar: "دليل الإعداد" }
  ];

  function currentFileName() {
    var path = (window.location && window.location.pathname) || "";
    var seg = path.split("/").pop();
    return seg || "index.html";
  }

  function applyStoredTheme() {
    var saved = null;
    try {
      saved = window.localStorage.getItem(THEME_KEY);
    } catch (e) {
      saved = null;
    }
    var target = saved === "light" || saved === "dark" ? saved : "dark";
    document.documentElement.setAttribute("data-theme", target);
    syncThemeLabels(target);
  }

  function syncThemeLabels(theme) {
    var isAr = (document.documentElement.lang || "").toLowerCase().indexOf("ar") === 0;
    var btns = document.querySelectorAll("[data-olist-theme-btn]");
    for (var i = 0; i < btns.length; i++) {
      btns[i].textContent = theme === "dark"
        ? (isAr ? "☀️ Light Mode" : "☀️ Light Mode")
        : (isAr ? "🌙 Dark Mode" : "🌙 Dark Mode");
    }
    var legacyLbl = document.getElementById("themeLabel");
    if (legacyLbl) {
      legacyLbl.textContent = theme === "dark"
        ? (isAr ? "Light Mode" : "Light Mode")
        : (isAr ? "Dark Mode" : "Dark Mode");
    }
    var legacyBtn = document.getElementById("themeBtn");
    if (legacyBtn) {
      legacyBtn.textContent = theme === "dark"
        ? (isAr ? "Light Mode" : "Light Mode")
        : (isAr ? "Dark Mode" : "Dark Mode");
    }
  }

  function wrapLegacyThemeToggle() {
    var orig = typeof window.toggleTheme === "function" ? window.toggleTheme : null;
    window.toggleTheme = function () {
      if (orig) {
        orig();
      } else {
        var cur = document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
        document.documentElement.setAttribute("data-theme", cur === "dark" ? "light" : "dark");
      }
      var next = document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
      try {
        window.localStorage.setItem(THEME_KEY, next);
      } catch (e) {}
      syncThemeLabels(next);
    };
  }

  function injectPortalStrip() {
    var topbar = document.querySelector(".topbar");
    if (!topbar || document.getElementById("olistPortalStrip")) return;
    var isAr = (document.documentElement.lang || "").toLowerCase().indexOf("ar") === 0;
    var activeFile = currentFileName();

    var strip = document.createElement("div");
    strip.id = "olistPortalStrip";
    strip.className = "olist-portal-strip";

    var linksWrap = document.createElement("div");
    linksWrap.className = "olist-strip-links";

    for (var i = 0; i < PORTAL_PAGES.length; i++) {
      var item = PORTAL_PAGES[i];
      var isActive = (activeFile === item.hrefEn || activeFile === item.hrefAr);
      var a = document.createElement("a");
      a.className = "olist-strip-pill" + (isActive ? " active" : "");
      a.href = isAr ? item.hrefAr : item.hrefEn;
      a.textContent = isAr ? item.ar : item.en;
      linksWrap.appendChild(a);
    }

    var actions = document.createElement("div");
    actions.className = "olist-strip-actions";

    // Only inject a theme button in the strip if the topbar does NOT already have one
    var hasTopbarTheme = !!topbar.querySelector('[onclick*="toggleTheme"], #themeBtn, #themeLabel');
    if (!hasTopbarTheme) {
      var themeBtn = document.createElement("button");
      themeBtn.type = "button";
      themeBtn.className = "olist-mini-btn";
      themeBtn.setAttribute("data-olist-theme-btn", "1");
      themeBtn.addEventListener("click", function () {
        window.toggleTheme();
      });
      actions.appendChild(themeBtn);
    }

    var presBtn = document.createElement("button");
    presBtn.type = "button";
    presBtn.className = "olist-mini-btn";
    presBtn.id = "olistPresToggleBtn";
    presBtn.textContent = isAr ? "📽️ وضع العرض" : "📽️ Present";
    presBtn.addEventListener("click", togglePresentationMode);

    actions.appendChild(presBtn);
    strip.appendChild(linksWrap);
    strip.appendChild(actions);
    topbar.appendChild(strip);

    syncThemeLabels(document.documentElement.getAttribute("data-theme") || "dark");
  }

  /* ========================================================================
     Presentation Mode (<- / -> keyboard & floating bar)
     ======================================================================== */
  var presSections = [];
  var presIdx = 0;

  function ensurePresBar(isAr) {
    if (document.getElementById("olistPresBar")) return;
    var bar = document.createElement("div");
    bar.id = "olistPresBar";
    bar.className = "olist-pres-bar";

    var prevBtn = document.createElement("button");
    prevBtn.type = "button";
    prevBtn.className = "olist-mini-btn";
    prevBtn.textContent = isAr ? "▶ السابق" : "◀ Prev";
    prevBtn.addEventListener("click", function () { stepPresentation(-1); });

    var label = document.createElement("span");
    label.id = "olistPresCounter";
    label.textContent = "1 / 1";

    var nextBtn = document.createElement("button");
    nextBtn.type = "button";
    nextBtn.className = "olist-mini-btn";
    nextBtn.textContent = isAr ? "التالي ◀" : "Next ▶";
    nextBtn.addEventListener("click", function () { stepPresentation(1); });

    var closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "olist-mini-btn";
    closeBtn.textContent = isAr ? "✕ إنهاء" : "✕ Exit";
    closeBtn.addEventListener("click", togglePresentationMode);

    bar.appendChild(prevBtn);
    bar.appendChild(label);
    bar.appendChild(nextBtn);
    bar.appendChild(closeBtn);
    document.body.appendChild(bar);
  }

  function highlightPresSection() {
    for (var i = 0; i < presSections.length; i++) {
      presSections[i].classList.remove("olist-pres-highlight");
    }
    var target = presSections[presIdx];
    if (!target) return;
    target.classList.add("olist-pres-highlight");
    target.scrollIntoView({ behavior: "smooth", block: "start" });
    var counter = document.getElementById("olistPresCounter");
    if (counter) {
      counter.textContent = (presIdx + 1) + " / " + presSections.length;
    }
  }

  function stepPresentation(delta) {
    if (!presSections.length) return;
    presIdx = (presIdx + delta + presSections.length) % presSections.length;
    highlightPresSection();
  }

  function togglePresentationMode() {
    var isAr = (document.documentElement.lang || "").toLowerCase().indexOf("ar") === 0;
    ensurePresBar(isAr);
    var active = document.body.classList.toggle("olist-pres-mode");
    if (active) {
      presSections = Array.prototype.slice.call(document.querySelectorAll("main > section, main > .olist-3d-shell, main > article"));
      if (!presSections.length) {
        presSections = Array.prototype.slice.call(document.querySelectorAll("section"));
      }
      presIdx = 0;
      highlightPresSection();
    } else {
      for (var i = 0; i < presSections.length; i++) {
        presSections[i].classList.remove("olist-pres-highlight");
      }
    }
  }

  document.addEventListener("keydown", function (ev) {
    if (!document.body.classList.contains("olist-pres-mode")) return;
    if (ev.key === "Escape") {
      togglePresentationMode();
    } else if (ev.key === "ArrowRight") {
      stepPresentation(1);
    } else if (ev.key === "ArrowLeft") {
      stepPresentation(-1);
    }
  });

  /* ========================================================================
     Section Jump Helper (connects 3D nodes directly to page content)
     ======================================================================== */
  function jumpToMatchingSection(hints) {
    if (!hints || !hints.length) return;
    var candidates = document.querySelectorAll("main section, main article, main h2, main h3, main .card");
    var found = null;

    // Pass 1: exact id or href match
    for (var h = 0; h < hints.length && !found; h++) {
      var byId = document.getElementById(hints[h]);
      if (byId) { found = byId; break; }
    }

    // Pass 2: keyword text match in headings / sections
    for (var h2 = 0; h2 < hints.length && !found; h2++) {
      var kw = hints[h2].toLowerCase();
      for (var c = 0; c < candidates.length; c++) {
        var el = candidates[c];
        if (el.closest && el.closest(".olist-3d-shell")) continue;
        var txt = (el.textContent || "").toLowerCase();
        if (txt.indexOf(kw) !== -1) {
          found = (el.closest && el.closest("section, .card")) || el;
          break;
        }
      }
    }

    // Fallback: first section below 3D stage
    if (!found) {
      var secs = document.querySelectorAll("main > section");
      found = secs.length > 1 ? secs[1] : secs[0];
    }
    if (!found) return;

    found.scrollIntoView({ behavior: "smooth", block: "start" });
    found.classList.add("olist-pres-highlight");
    window.setTimeout(function () {
      found.classList.remove("olist-pres-highlight");
    }, 1800);
  }

  /* ========================================================================
     Scene Copy & Interactive Buttons
     ======================================================================== */
  var SCENE_CONFIG = {
    "portal-hub": {
      ar: {
        badge1: "Olist Brand · Three.js 3D",
        badge2: "تغطية كاملة 2016–2026",
        title: "مركز القيادة 3D — منصة Retail Lakehouse",
        desc: "دوس على أي عنصر أو Label طاير جوه المشهد الـ 3D (<span class='mono'>OneLake، SQL Server، MongoDB، Silver Delta، Power BI</span>) عشان تشوف تفاصيله وتروح لصفحته علطول.",
        kpis: [
          { v: "103,446", l: "إجمالي الـ Orders (2016–2026)" },
          { v: "14.18M", l: "R$ إجمالي الـ GMV (100%)" },
          { v: "102,971", l: "BSON Docs في MongoDB TLS" },
          { v: "95 / 100", l: "Platform Health Score" }
        ],
        hudLeft: "دوس على أي كارت جوه المشهد أو اسحب عشان تلف •",
        hudRight: "نواة OneLake + 5 مكونات حية",
        inspectDefault: "<strong>جرّب المشهد الـ 3D:</strong> اختار أي Node (<span class='mono'>SQL Server / MongoDB / OneLake / Silver / Power BI</span>) عشان تعرف دوره وتنط علطول على صفحته."
      },
      en: {
        badge1: "Olist Brand · Three.js 3D",
        badge2: "Full Span 2016–2026",
        title: "3D Architecture Command Center — Retail Lakehouse Platform",
        desc: "Click any floating 3D component (OneLake, SQL Server, MongoDB, Silver Delta, Power BI) or orbit the constellation to inspect counts and jump straight to its guide.",
        kpis: [
          { v: "103,446", l: "Orders (2016–2026)" },
          { v: "14.18M", l: "R$ GMV (100% Parity)" },
          { v: "102,971", l: "MongoDB TLS Reviews" },
          { v: "95 / 100", l: "Platform Health Score" }
        ],
        hudLeft: "Click any 3D node chip or drag to orbit •",
        hudRight: "OneLake Core + 5 Labeled Nodes",
        inspectDefault: "<strong>Interactive 3D Topology:</strong> Click any labeled component inside the 3D viewport to inspect its exact metrics and jump to its documentation."
      }
    },
    "gold-star-schema": {
      ar: {
        badge1: "Gold Star Schema 3D",
        badge2: "100% Financial Parity",
        title: "نموذج الـ Star Schema 3D (3 Facts · 4 Dimensions)",
        desc: "كل جدول في الـ Gold Layer ظاهر باسمه وعدد صفوفه والـ FK Joins (<span class='mono'>customer_sk, product_sk, seller_sk, date_key</span>). دوس على أي جدول عشان تركز عليه وتروح لشرحه.",
        kpis: [
          { v: "103,446", l: "gold.fact_orders" },
          { v: "117,386", l: "gold.fact_order_items" },
          { v: "100,360", l: "gold.dim_customer (SCD2)" },
          { v: "14,184,501", l: "R$ تطابق GMV 100%" }
        ],
        hudLeft: "دوس على أي جدول (Order / Customer / Product...) •",
        hudRight: "FK Beams: customer_sk / product_sk / date_key",
        inspectDefault: "<strong>Star Schema حي:</strong> دوس على <span class='mono'>🛒 fact_orders</span> أو <span class='mono'>👤 dim_customer</span> جوه المجسم عشان تعرف الـ Grain بتاعه وتنط لشرحه في الصفحة."
      },
      en: {
        badge1: "Gold Star Schema 3D",
        badge2: "100% Financial Parity",
        title: "Interactive 3D Star Schema (3 Facts · 4 Dimensions)",
        desc: "Every Gold fact & dimension node is labeled with live 2016–2026 row counts and FK join paths (<span class='mono'>customer_sk, product_sk, seller_sk, date_key</span>). Click any node to inspect.",
        kpis: [
          { v: "103,446", l: "gold.fact_orders" },
          { v: "117,386", l: "gold.fact_order_items" },
          { v: "100,360", l: "gold.dim_customer (SCD2)" },
          { v: "14,184,501", l: "R$ Exact GMV Parity" }
        ],
        hudLeft: "Click any 3D table node or FK orbit •",
        hudRight: "Verified 2016–2026 Parity",
        inspectDefault: "<strong>Interactive Star Schema:</strong> Click <span class='mono'>🛒 fact_orders</span>, <span class='mono'>👤 dim_customer</span>, or any dimension to inspect keys and jump to its blueprint section."
      }
    },
    "medallion-pipeline": {
      ar: {
        badge1: "Medallion + Speed 3D",
        badge2: "Batch + Eventstream + DQ · Interactive Simulation",
        title: "محاكي الـ Medallion Architecture 3D — من المصادر لحد Power BI",
        desc: "كل Layer ظاهرة باسمها ودورها (<span class='mono'>Sources → Bronze → Silver → Gold → Power BI</span> + <span class='mono'>Quarantine</span>). دوس على أي طبقة أو جرّب الـ Simulator.",
        kpis: [
          { v: "33 / 9", l: "Delta Tables / Views" },
          { v: "116", l: "gold.fact_live_orders" },
          { v: "28", l: "Quarantined Events" },
          { v: "0", l: "Audit Error Objects" }
        ],
        hudLeft: "دوس على أي طبقة أو شغّل الـ Simulator •",
        hudRight: "5 Tiers + Quarantine Vault",
        inspectDefault: "<strong>خريطة تدفق حية:</strong> دوس على <span class='mono'>🥉 Bronze</span> أو <span class='mono'>🛡️ Quarantine</span> جوه المشهد أو ابعت موجة Batch 2019–2026 عشان تشوف الداتا بتمشي إزاي."
      },
      en: {
        badge1: "Medallion + Speed 3D",
        badge2: "Batch + Eventstream + DQ · Interactive Simulation",
        title: "Live 3D Medallion Simulator — Batch, Stream & Quarantine",
        desc: "Each 3D plate represents an active layer (<span class='mono'>Sources → Bronze → Silver → Gold → Power BI</span> + <span class='mono'>Quarantine</span>). Click a layer or launch a pulse.",
        kpis: [
          { v: "33 / 9", l: "Delta Tables / Views" },
          { v: "116", l: "gold.fact_live_orders" },
          { v: "28", l: "Quarantined Events" },
          { v: "0", l: "Audit Error Objects" }
        ],
        hudLeft: "Click any layer plate or launch simulation •",
        hudRight: "5 Tiers + Quarantine Vault",
        inspectDefault: "<strong>Live Medallion Flow:</strong> Click any labeled plate or trigger a Batch / Eventstream / Chaos DQ simulation to inspect routing."
      }
    },
    "scd2-timeline": {
      ar: {
        badge1: "SCD Type 2 Time-Travel 3D",
        badge2: "831 Historical Versions · Interactive Simulation",
        title: "محاكي الـ Time-Travel في SCD Type 2 بشكل 3D",
        desc: "كل كورة فوق بتمثل Version للعميل (<span class='mono'>v1: SP → v2: RJ → v3: MG</span>) ومربوطة تحتها بالـ Order التاريخي (<span class='mono'>fact_orders</span>) عن طريق الـ <span class='mono'>customer_sk</span>!",
        kpis: [
          { v: "100,360", l: "dim_customer (2016–2026 · 96,355 أساسي)" },
          { v: "99,529", l: "النسخ النشطة is_current=1" },
          { v: "831", l: "Closed Historical Versions" },
          { v: "PASSED", l: "Zero Overlap Integrity" }
        ],
        hudLeft: "دوس على أي Version للعميل أو Order تحت •",
        hudRight: "MERGE INTO SCD Type 2",
        inspectDefault: "<strong>الربط التاريخي في 3D:</strong> الكور اللي فوق هي Versions العميل (<span class='mono'>customer_sk</span>) والمكعبات الدهبية تحت هي الـ Orders في كل فترة — دوس على أي واحد أو جرّب تنقل العميل لولاية جديدة."
      },
      en: {
        badge1: "SCD Type 2 Time-Travel 3D",
        badge2: "831 Historical Versions · Interactive Simulation",
        title: "3D SCD Type 2 Time-Travel Simulator",
        desc: "Top spheres represent versioned customer rows (<span class='mono'>v1: SP → v2: RJ → v3: MG</span>); bottom amber cubes are historical orders pinned to their exact <span class='mono'>customer_sk</span>.",
        kpis: [
          { v: "100,360", l: "dim_customer Combined (2016–2026 · 96,355 Baseline)" },
          { v: "99,529", l: "Active (is_current=1)" },
          { v: "831", l: "Closed Historical Rows" },
          { v: "PASSED", l: "Zero Overlap Integrity" }
        ],
        hudLeft: "Click any customer version or order cube •",
        hudRight: "Zero Overlapping Windows",
        inspectDefault: "<strong>Historical Key Pinning:</strong> Click any version or order cube in 3D, or simulate a relocation to watch SCD2 close v3 and create v4."
      }
    },
    "infra-topology": {
      ar: {
        badge1: "Hybrid Cloud Topology 3D",
        badge2: "Gateway + TLS 1.3 + ADLS",
        title: "Hybrid Topology 3D (On-Premises ↔ Azure Fabric)",
        desc: "كل Node مرسوم وعليه اسمه ودوره: السيرفرات المحلية (<span class='mono'>SQL Server</span> + <span class='mono'>MongoDB TLS</span> + <span class='mono'>Gateway</span>) مربوطة بنفق مشفّر بالكلاود (<span class='mono'>ADLS Gen2 → Fabric → Power BI</span>).",
        kpis: [
          { v: "12", l: "SQL Server Tables محلية" },
          { v: "TLS 1.3", l: "تشفير اتصال MongoDB" },
          { v: "ABFSS", l: "ADLS Gen2 + OneLake Shortcut" },
          { v: "Cloud", l: "Power BI Scheduled Refresh" }
        ],
        hudLeft: "دوس على أي سيرفر أو نفق جوه المشهد •",
        hudRight: "On-Prem Gateway ↔ Azure Cloud",
        inspectDefault: "<strong>Hybrid Topology واضحة:</strong> دوس على <span class='mono'>🍃 MongoDB TLS</span> أو <span class='mono'>🔌 Data Gateway</span> أو <span class='mono'>☁️ ADLS Gen2</span> جوه الـ 3D عشان تنط لخطوات تجهيزه."
      },
      en: {
        badge1: "Hybrid Cloud Topology 3D",
        badge2: "Gateway + TLS 1.3 + ADLS",
        title: "3D Hybrid Cloud & Gateway Topology",
        desc: "Inspect every labeled infrastructure node from local <span class='mono'>SQL Server</span>, <span class='mono'>MongoDB TLS</span> &amp; <span class='mono'>Gateway</span> across the encrypted bridge to <span class='mono'>ADLS Gen2 → Fabric → Power BI</span>.",
        kpis: [
          { v: "12", l: "SQL Server Source Tables" },
          { v: "TLS 1.3", l: "MongoDB Wire Encryption" },
          { v: "ABFSS", l: "ADLS Gen2 + OneLake Shortcut" },
          { v: "Cloud", l: "Scheduled Power BI Refresh" }
        ],
        hudLeft: "Click any server or cloud node chip •",
        hudRight: "On-Prem Gateway ↔ Azure Cloud",
        inspectDefault: "<strong>Hybrid Bridge:</strong> Click any labeled infrastructure node inside the 3D scene to inspect specs and jump to its setup steps."
      }
    }
  };

  function getButtonsForScene(sceneId, isAr) {
    if (sceneId === "gold-star-schema") {
      return isAr
        ? [
            { act: "orders", cls: "primary", label: "🛒 ركّز على fact_orders" },
            { act: "items", cls: "", label: "📦 ركّز على fact_order_items" },
            { act: "funnel", cls: "", label: "📣 B2B Marketing Funnel" },
            { act: "parity", cls: "emerald", label: "✓ تشيك التطابق 100%" }
          ]
        : [
            { act: "orders", cls: "primary", label: "🛒 Focus fact_orders" },
            { act: "items", cls: "", label: "📦 Focus fact_order_items" },
            { act: "funnel", cls: "", label: "📣 Focus Funnel" },
            { act: "parity", cls: "emerald", label: "✓ Verify 100% Parity" }
          ];
    }
    if (sceneId === "medallion-pipeline") {
      return isAr
        ? [
            { act: "batch", cls: "primary", label: "⚡ محاكاة Batch 2019–2026" },
            { act: "stream", cls: "emerald", label: "🌊 بث حي Eventstream" },
            { act: "chaos", cls: "crimson", label: "🛡️ ابعت صف Chaos DQ" }
          ]
        : [
            { act: "batch", cls: "primary", label: "⚡ Simulate 2019–2026 Batch" },
            { act: "stream", cls: "emerald", label: "🌊 Live Eventstream Pulse" },
            { act: "chaos", cls: "crimson", label: "🛡️ Inject Chaos DQ Row" }
          ];
    }
    if (sceneId === "scd2-timeline") {
      return isAr
        ? [
            { act: "relocate", cls: "primary", label: "🔄 جرّب نقل العميل (SCD2 MERGE)" },
            { act: "reset", cls: "", label: "↺ رجّع الـ Timeline للأصل" }
          ]
        : [
            { act: "relocate", cls: "primary", label: "🔄 Simulate Customer Move (SCD2)" },
            { act: "reset", cls: "", label: "↺ Reset Timeline" }
          ];
    }
    if (sceneId === "infra-topology") {
      return isAr
        ? [
            { act: "pulse", cls: "primary", label: "🔐 نبضة Gateway + TLS 1.3" },
            { act: "shortcut", cls: "emerald", label: "☁️ فحص OneLake Shortcut" }
          ]
        : [
            { act: "pulse", cls: "primary", label: "🔐 Pulse Gateway + TLS 1.3" },
            { act: "shortcut", cls: "emerald", label: "☁️ Inspect OneLake Shortcut" }
          ];
    }
    return isAr
      ? [
          { act: "overview", cls: "primary", label: "🌌 المنصة بالكامل" },
          { act: "sources", cls: "", label: "🗄️ المصادر Polyglot" },
          { act: "medallion", cls: "", label: "💎 Medallion Delta" },
          { act: "bi", cls: "emerald", label: "📊 Power BI (6 صفحات)" }
        ]
      : [
          { act: "overview", cls: "primary", label: "🌌 Full Constellation" },
          { act: "sources", cls: "", label: "🗄️ Polyglot Sources" },
          { act: "medallion", cls: "", label: "💎 Medallion Delta" },
          { act: "bi", cls: "emerald", label: "📊 Power BI (6 Pages)" }
        ];
  }

  function build3DMountHTML(sceneId, isAr) {
    var cfg = (SCENE_CONFIG[sceneId] || SCENE_CONFIG["portal-hub"])[isAr ? "ar" : "en"];
    var buttons = getButtonsForScene(sceneId, isAr);

    var kpiHtml = cfg.kpis.map(function (k) {
      return '<div class="olist-3d-kpi"><span class="v">' + k.v + '</span><span class="l">' + k.l + '</span></div>';
    }).join("");

    var btnHtml = buttons.map(function (b) {
      return '<button type="button" class="olist-3d-btn ' + b.cls + '" data-3d-act="' + b.act + '">' + b.label + '</button>';
    }).join("");

    return (
      '<section class="olist-3d-shell" aria-label="Olist 3D Interactive Stage">' +
        '<div class="olist-3d-grid">' +
          '<div class="olist-3d-copy">' +
            '<div class="olist-3d-badge-row">' +
              '<span class="olist-3d-pill">' + cfg.badge1 + '</span>' +
              '<span class="olist-3d-pill emerald">' + cfg.badge2 + '</span>' +
            '</div>' +
            '<h2>' + cfg.title + '</h2>' +
            '<p>' + cfg.desc + '</p>' +
            '<div class="olist-3d-kpis">' + kpiHtml + '</div>' +
            '<div class="olist-3d-toolbar">' + btnHtml + '</div>' +
            '<div class="olist-3d-inspector" id="olist3dInspector">' + cfg.inspectDefault + '</div>' +
          '</div>' +
          '<div class="olist-3d-viewport">' +
            '<canvas class="olist-3d-canvas" id="olist3dCanvas"></canvas>' +
            '<svg class="olist-3d-pins" id="olist3dPins" aria-hidden="true"></svg>' +
            '<div class="olist-3d-labels" id="olist3dLabels"></div>' +
            '<div class="olist-3d-hud">' +
              '<span>' + cfg.hudLeft + ' <code id="olist3dCounter">Live 3D</code></span>' +
              '<span>' + cfg.hudRight + '</span>' +
            '</div>' +
          '</div>' +
        '</div>' +
      '</section>'
    );
  }

  /* ========================================================================
     Node Specifications per Scene (Meaningful Icons, Metrics & Explanations)
     ======================================================================== */
  function getNodeDefinitions(sceneId) {
    if (sceneId === "gold-star-schema") {
      return {
        nodes: [
          {
            id: "fact_orders", pos: [0, 0.75, 0], labelDy: -62, type: "octa", r: 0.60, color: 0xf59e0b, hex: "#F59E0B",
            icon: "🛒", title: "fact_orders", sub: "103,446 Orders", rotY: 0.1,
            hints: ["fact_orders", "Orders Grain", "الطلبات"],
            descAr: "<strong>gold.fact_orders (103,446 Order):</strong> الـ Fact Table المركزي على مستوى الـ Order (<span class='mono'>order_id</span>) بيربط العميل والتاريخ ومجموع GMV والشحن ومتوسط التقييم وحالة التأخير.",
            descEn: "<strong>gold.fact_orders (103,446 rows):</strong> Central order-grain fact linking customer, dates, GMV, freight, review score, and late SLA flag."
          },
          {
            id: "fact_items", pos: [-1.85, -0.55, 0.85], labelDy: 56, type: "box", r: 0.50, color: 0x1456f1, hex: "#1456F1",
            icon: "📦", title: "fact_order_items", sub: "117,386 · R$14.18M", rotY: -0.6,
            hints: ["fact_order_items", "Order Items", "بنود"],
            descAr: "<strong>gold.fact_order_items (117,386 Order Line Item):</strong> تفاصيل كل منتج وتاجر جوه الـ Order (<span class='mono'>order_id, order_item_id</span>) بتطابق مالي 100% مع Silver عند <strong>R$ 14,184,501.12</strong>.",
            descEn: "<strong>gold.fact_order_items (117,386 rows):</strong> Line-item grain joining products & sellers with 100.00% GMV parity (<strong>R$ 14,184,501.12</strong>)."
          },
          {
            id: "fact_funnel", pos: [1.85, -0.55, 0.85], labelDy: 56, type: "box", r: 0.46, color: 0x10b981, hex: "#10B981",
            icon: "📣", title: "fact_funnel", sub: "8,000 MQL · 842 Won", rotY: 0.6,
            hints: ["marketing", "Funnel", "التسويق"],
            descAr: "<strong>gold.fact_marketing_funnel (8,000 MQL → 842 Won):</strong> بيقيس الـ B2B Funnel ومعدل تحويل التجار وربطهم بجدول البائعين عبر <span class='mono'>seller_id</span>.",
            descEn: "<strong>gold.fact_marketing_funnel (8,000 MQLs / 842 closed):</strong> B2B seller acquisition funnel linked cleanly to active storefront sellers."
          },
          {
            id: "dim_customer", pos: [-3.5, 1.45, -0.65], labelDy: -54, type: "sphere", r: 0.46, color: 0x38bdf8, hex: "#38BDF8",
            icon: "👤", title: "dim_customer", sub: "100,360 · SCD2", rotY: -0.9,
            hints: ["dim_customer", "Customer", "العملاء", "SCD"],
            descAr: "<strong>gold.dim_customer (SCD Type 2 — 100,360 صف):</strong> شايل 831 Version تاريخية لعناوين العملاء بحيث كل Order يتثبت على مدينة العميل وقت الشراء عبر <span class='mono'>customer_sk</span>.",
            descEn: "<strong>gold.dim_customer (100,360 rows · SCD2):</strong> Tracks 831 historical address versions so each order pins to the exact <span class='mono'>customer_sk</span> at purchase time."
          },
          {
            id: "dim_product", pos: [3.5, 1.45, -0.65], labelDy: -54, type: "sphere", r: 0.43, color: 0x0ea5e9, hex: "#0EA5E9",
            icon: "🛍️", title: "dim_product", sub: "32,951 SKUs", rotY: 0.9,
            hints: ["dim_product", "Product", "المنتجات"],
            descAr: "<strong>gold.dim_product (32,951 SKU):</strong> أبعاد وأوزان وفئات المنتجات مترجمة إنجليزي (<span class='mono'>product_sk</span>).",
            descEn: "<strong>gold.dim_product (32,951 SKUs):</strong> Conformed product catalog with dimensions, weights, and English category translations."
          },
          {
            id: "dim_seller", pos: [-3.4, -1.75, -0.65], labelDy: 48, type: "sphere", r: 0.41, color: 0x8b5cf6, hex: "#A78BFA",
            icon: "🏪", title: "dim_seller", sub: "3,095 Sellers", rotY: -0.75,
            hints: ["dim_seller", "Seller", "البائعين"],
            descAr: "<strong>gold.dim_seller (3,095 تاجر):</strong> بيانات البائعين الجغرافية في البرازيل وتوزيعهم على الولايات (<span class='mono'>SP 59.7%</span>).",
            descEn: "<strong>gold.dim_seller (3,095 active sellers):</strong> Marketplace seller master dimension across Brazilian states."
          },
          {
            id: "dim_date", pos: [3.4, -1.75, -0.65], labelDy: 48, type: "sphere", r: 0.42, color: 0xfbbf24, hex: "#FBBF24",
            icon: "📅", title: "dim_date", sub: "2016–2030 (5.4K)", rotY: 0.75,
            hints: ["dim_date", "Date", "التاريخ"],
            descAr: "<strong>gold.dim_date (2016–2030):</strong> Calendar Dimension موحّد بيغطي داتا Olist التاريخية لحد الـ Backfill من 2019–2026 وما بعده.",
            descEn: "<strong>gold.dim_date (2016–2030 · 5,479 days):</strong> Unified calendar dimension covering both Olist 2016–2018 and 2019–2026 backfill."
          }
        ],
        edges: [
          { a: "dim_customer", b: "fact_orders", col: 0x38bdf8, label: "customer_sk" },
          { a: "dim_date", b: "fact_orders", col: 0xfbbf24, label: "date_key" },
          { a: "dim_product", b: "fact_items", col: 0x0ea5e9, label: "product_sk" },
          { a: "dim_seller", b: "fact_items", col: 0x8b5cf6, label: "seller_sk" },
          { a: "dim_seller", b: "fact_funnel", col: 0x10b981, label: "seller_id" }
        ]
      };
    }

    if (sceneId === "medallion-pipeline") {
      return {
        nodes: [
          {
            id: "sources", pos: [-4.4, 0.45, 0], labelDy: -78, type: "cyl", r: 0.48, color: 0x0ea5e9, hex: "#0EA5E9",
            icon: "🗄️", title: "Sources", sub: "SQL + Mongo + Sim", rotY: -0.5,
            hints: ["source", "SQL", "Mongo", "المصادر", "Simulator"],
            descAr: "<strong>طبقة المصادر (SQL Server + MongoDB + Simulator):</strong> 103,446 Order من SQL Server و102,971 تقييم من MongoDB وأحداث Eventstream الحية.",
            descEn: "<strong>Polyglot Sources:</strong> 103,446 SQL Server orders + 102,971 MongoDB review docs + live Python Eventstream simulator."
          },
          {
            id: "bronze", pos: [-2.2, 0.45, 0], labelDy: 78, type: "plate", r: 0.48, color: 0x1456f1, hex: "#1456F1",
            icon: "🥉", title: "Bronze ADLS", sub: "Parquet + JSONL", rotY: -0.25,
            hints: ["Bronze", "ADLS", "البرونز"],
            descAr: "<strong>Bronze ADLS Gen2:</strong> ملفات Raw Parquet وJSONL زي ما جات من المصدر عبر Data Gateway مع تتبع الـ Watermark بعمود <span class='mono'>loaded_at</span>.",
            descEn: "<strong>Bronze ADLS Gen2:</strong> Raw immutable Parquet & JSONL snapshots landed via Data Gateway using <span class='mono'>loaded_at</span> watermarks."
          },
          {
            id: "silver", pos: [0, 0.45, 0], labelDy: -84, type: "plate", r: 0.48, color: 0x38bdf8, hex: "#38BDF8",
            icon: "🥈", title: "Silver Delta", sub: "103.4K · MERGE", rotY: 0,
            hints: ["Silver", "Delta", "السيلفر", "سيلفر"],
            descAr: "<strong>Silver Delta Layer:</strong> تظبيط الـ Data Types وفحص الـ PK و<span class='mono'>Delta MERGE INTO</span> الـ Incremental وعزل الصفوف الشاذة في الـ Quarantine Layer.",
            descEn: "<strong>Silver Delta Layer:</strong> Strict typing, PK checks, incremental <span class='mono'>Delta MERGE INTO</span>, and automated anomaly quarantine."
          },
          {
            id: "gold", pos: [2.2, 0.45, 0], labelDy: 78, type: "plate", r: 0.48, color: 0xf59e0b, hex: "#F59E0B",
            icon: "🥇", title: "Gold Star", sub: "14.18M · Parity", rotY: 0.25,
            hints: ["Gold", "Star", "الجولد", "الذهبية"],
            descAr: "<strong>Gold Layer (3 Facts + 4 Dims + fact_live_orders):</strong> طبقة البيزنس النهائية بتطابق مالي 100% بين الطلبات والـ Items عبر 2016–2026.",
            descEn: "<strong>Gold Serving Layer:</strong> Conformed Star Schema + live streaming facts with 100.00% GMV parity across 2016–2026."
          },
          {
            id: "pbi", pos: [4.4, 0.45, 0], labelDy: -78, type: "octa", r: 0.52, color: 0x10b981, hex: "#10B981",
            icon: "📊", title: "Power BI", sub: "6 Pages · 48 DAX", rotY: 0.5,
            hints: ["Power BI", "Dashboard", "Semantic", "لوحة"],
            descAr: "<strong>Power BI &amp; Observability:</strong> 6 صفحات تفاعلية منها <em>Live Streaming Monitor</em>، بتتحدث سحابيًا على (<span class='mono'>Fabric-SQL-Retail-Lakehouse</span>).",
            descEn: "<strong>Power BI &amp; Observability:</strong> 6-page analytics & monitoring suite including <em>Live Streaming Monitor</em> refreshed in Fabric."
          },
          {
            id: "quarantine", pos: [0, -1.9, 0.4], labelDy: 44, type: "box", r: 0.52, color: 0xf43f5e, hex: "#F43F5E",
            icon: "🛡️", title: "Quarantine", sub: "28 Chaos Blocked", rotY: 0,
            hints: ["Quarantine", "Chaos", "الحجر"],
            descAr: "<strong>الـ Quarantine Layer (<span class='mono'>silver._quarantine_*</span>):</strong> بتعزل أوتوماتيك 28 صف شاذ (<span class='mono'>NON_POSITIVE_UNIT_PRICE</span>) للمراجعة من غير ما توقّف الـ Pipeline.",
            descEn: "<strong>Quarantine Vault (<span class='mono'>silver._quarantine_*</span>):</strong> Isolates 28 chaos/anomalous records with rejection reasons without halting production."
          }
        ],
        edges: [
          { a: "sources", b: "bronze", col: 0x38bdf8, label: "Watermark" },
          { a: "bronze", b: "silver", col: 0x38bdf8, label: "Delta MERGE" },
          { a: "silver", b: "gold", col: 0xf59e0b, label: "Star Join" },
          { a: "gold", b: "pbi", col: 0x10b981, label: "SQL Endpoint" },
          { a: "silver", b: "quarantine", col: 0xf43f5e, label: "Chaos →" }
        ]
      };
    }

    if (sceneId === "infra-topology") {
      return {
        nodes: [
          {
            id: "sql", pos: [-3.8, 1.35, 0.3], labelDy: -54, type: "cyl", r: 0.44, color: 0x0ea5e9, hex: "#0EA5E9",
            icon: "🗄️", title: "SQL Server", sub: "12 Tables · Local", rotY: -0.5,
            hints: ["SQL Server", "DDL", "BULK INSERT", "السيكوال"],
            descAr: "<strong>SQL Server المحلي (`Cloud_Retail_Data_Lakehouse_v2`):</strong> فيه 12 جدول Relational (103,446 طلب) بعمود <span class='mono'>loaded_at</span> وWatermark Procedure.",
            descEn: "<strong>Local SQL Server:</strong> 12 relational tables (103,446 orders) with <span class='mono'>loaded_at</span> watermarks and trusted/nocheck FKs."
          },
          {
            id: "mongo", pos: [-3.8, -1.25, 0.3], labelDy: 50, type: "icosa", r: 0.48, color: 0x10b981, hex: "#10B981",
            icon: "🍃", title: "MongoDB 8.3", sub: "TLS 1.3 · 102.9K", rotY: -0.5,
            hints: ["MongoDB", "TLS", "المونجو"],
            descAr: "<strong>MongoDB 8.3 + TLS 1.3:</strong> مخزن BSON Documents للـ Reviews (<span class='mono'>102,971</span> doc) متأمّن بشهادة <span class='mono'>X.509</span> و<span class='mono'>SCRAM-SHA-256</span> ويوزر القراءة <span class='mono'>fabric_reader</span>.",
            descEn: "<strong>MongoDB 8.3 + TLS 1.3:</strong> Document store (<span class='mono'>102,971</span> docs) secured with X.509 cert and dual-DB <span class='mono'>fabric_reader</span> auth."
          },
          {
            id: "gateway", pos: [-1.45, 0.05, 0], labelDy: -64, type: "box", r: 0.46, color: 0xf59e0b, hex: "#F59E0B",
            icon: "🔌", title: "Data Gateway", sub: "On-Prem Bridge", rotY: -0.2,
            hints: ["Gateway", "جيت واي", "ربط"],
            descAr: "<strong>On-Premises Data Gateway:</strong> الكوبري الآمن اللي بيربط السيرفرات المحلية بـ Microsoft Fabric عشان يسحب دلتا SQL Server وMongoDB أول بأول.",
            descEn: "<strong>On-Premises Data Gateway:</strong> Secure local-to-cloud bridge orchestrating scheduled incremental ingestion."
          },
          {
            id: "adls", pos: [1.45, 0.05, 0], labelDy: 60, type: "octa", r: 0.52, color: 0x1456f1, hex: "#1456F1",
            icon: "☁️", title: "ADLS Gen2", sub: "Canonical Bronze", rotY: 0.2,
            hints: ["ADLS", "Azure", "Storage", "ستوريدج"],
            descAr: "<strong>Azure ADLS Gen2 (`abfss://`):</strong> الـ Physical Storage الرسمي لملفات Bronze على الكلاود.",
            descEn: "<strong>Azure ADLS Gen2:</strong> Canonical cloud storage holding immutable Bronze data assets."
          },
          {
            id: "fabric", pos: [3.8, 1.35, -0.3], labelDy: -54, type: "icosa", r: 0.50, color: 0x38bdf8, hex: "#38BDF8",
            icon: "💎", title: "Fabric OneLake", sub: "33 Tables · Shortcuts", rotY: 0.5,
            hints: ["Fabric", "OneLake", "Shortcut", "فابريك"],
            descAr: "<strong>Microsoft Fabric Lakehouse:</strong> بيقرأ ملفات ADLS عبر OneLake Shortcuts (Zero-Copy) وبيبني Silver وGold Delta + Views.",
            descEn: "<strong>Microsoft Fabric Lakehouse:</strong> Zero-copy OneLake Shortcuts into ADLS Gen2 powering PySpark Silver & Gold Delta."
          },
          {
            id: "pbi_svc", pos: [3.8, -1.25, -0.3], labelDy: 50, type: "cyl", r: 0.44, color: 0x8b5cf6, hex: "#A78BFA",
            icon: "📊", title: "Power BI Cloud", sub: "OAuth2 · Refresh", rotY: 0.5,
            hints: ["Power BI", "Refresh", "باور بي اي"],
            descAr: "<strong>Power BI Service + Cloud Connection:</strong> اتصال مباشر بالـ SQL Endpoint عن طريق <span class='mono'>OAuth 2.0</span> وتحديث مجدول للداشبوردز.",
            descEn: "<strong>Power BI Service:</strong> Cloud OAuth 2.0 connection refreshing semantic models straight from Fabric SQL Endpoint."
          }
        ],
        edges: [
          { a: "sql", b: "gateway", col: 0x0ea5e9, label: "ODBC" },
          { a: "mongo", b: "gateway", col: 0x10b981, label: "TLS 1.3" },
          { a: "gateway", b: "adls", col: 0x38bdf8, label: "Encrypted" },
          { a: "adls", b: "fabric", col: 0x1456f1, label: "Shortcut" },
          { a: "fabric", b: "pbi_svc", col: 0x8b5cf6, label: "SQL Endpoint" }
        ]
      };
    }

    // portal-hub default
    return {
      nodes: [
        {
          id: "onelake", pos: [0, 0.25, 0], labelDy: -74, type: "icosa", r: 0.88, color: 0x1456f1, hex: "#1456F1",
          icon: "⭐", title: "OneLake Hub", sub: "33 Tables · 9 Views", rotY: 0,
          hints: ["verified", "portals"],
          descAr: "<strong>نواة Microsoft Fabric + OneLake:</strong> بتجمع 33 جدول Delta و9 Views بتطابق مالي 100% وصحة منصة <strong>95/100</strong>.",
          descEn: "<strong>Fabric OneLake Core:</strong> Unifies 33 Delta tables and 9 views with 100% financial parity and <strong>95/100</strong> health score."
        },
        {
          id: "sql_src", pos: [-3.4, 1.35, 0.45], labelDy: -52, type: "cyl", r: 0.43, color: 0x0ea5e9, hex: "#0EA5E9",
          icon: "🗄️", title: "SQL Server", sub: "12 Tables · 103.4K", rotY: 1.4,
          hints: ["الفصل 1", "Sources", "portals"],
          descAr: "<strong>مصدر SQL Server العلائقي:</strong> 12 جدول شايلين 103,446 Order (2016–2026) ومعاهم الـ B2B Marketing Funnel.",
          descEn: "<strong>Relational SQL Server:</strong> 12 tables holding 103,446 orders (2016–2026) plus the B2B acquisition funnel."
        },
        {
          id: "mongo_src", pos: [-3.3, -1.35, 0.45], labelDy: 48, type: "octa", r: 0.44, color: 0x10b981, hex: "#10B981",
          icon: "🍃", title: "MongoDB TLS", sub: "102,971 Docs", rotY: 1.4,
          hints: ["الفصل 1", "TLS", "تيم", "portals"],
          descAr: "<strong>MongoDB 8.3 (Semi-Structured):</strong> مخزّن 102,971 Review بصيغة Nested BSON Document ومتأمّنين بتشفير TLS 1.3.",
          descEn: "<strong>MongoDB 8.3 (Semi-Structured):</strong> Stores 102,971 nested BSON customer reviews protected with TLS 1.3."
        },
        {
          id: "silver_node", pos: [3.3, 1.35, -0.4], labelDy: -52, type: "box", r: 0.46, color: 0x38bdf8, hex: "#38BDF8",
          icon: "⚡", title: "Silver Delta", sub: "MERGE + Quarantine", rotY: -1.4,
          hints: ["خريطة الإنجاز", "Journey", "portals"],
          descAr: "<strong>Silver Delta + Eventstream:</strong> Incremental Delta MERGE على الـ Composite Key وبث لحظي مع عزل تلقائي للبيانات الشاذة في الـ Quarantine Layer.",
          descEn: "<strong>Silver Delta + Eventstream:</strong> True incremental Delta MERGE, live streaming, and automated DQ quarantine."
        },
        {
          id: "bi_node", pos: [3.3, -1.35, -0.4], labelDy: 48, type: "sphere", r: 0.44, color: 0xf59e0b, hex: "#F59E0B",
          icon: "📊", title: "Power BI", sub: "6 Pages · 48 DAX", rotY: -1.4,
          hints: ["دليل البيزنس", "Blueprint", "verified"],
          descAr: "<strong>داشبوردات Power BI التنفيذية:</strong> 6 صفحات (منهم Live Streaming Monitor) بـ 48 مقياس DAX وتحديث سحابي كامل.",
          descEn: "<strong>Executive Power BI:</strong> 6 interactive pages including Live Streaming Monitor backed by 48 DAX measures."
        }
      ],
      edges: [
        { a: "sql_src", b: "onelake", col: 0x0ea5e9, label: "Gateway" },
        { a: "mongo_src", b: "onelake", col: 0x10b981, label: "TLS 1.3" },
        { a: "onelake", b: "silver_node", col: 0x38bdf8, label: "Delta MERGE" },
        { a: "onelake", b: "bi_node", col: 0xf59e0b, label: "Gold + DAX" }
      ]
    };
  }

  /* ========================================================================
     2D Canvas Labeled Fallback (if WebGL / THREE is blocked or offline)
     ======================================================================== */
  function start2DFallback(sceneId, mountEl, isAr) {
    var canvas = mountEl.querySelector("#olist3dCanvas");
    var labelsEl = mountEl.querySelector("#olist3dLabels");
    var inspectorEl = mountEl.querySelector("#olist3dInspector");
    var counterEl = mountEl.querySelector("#olist3dCounter");
    if (!canvas) return;
    if (counterEl) counterEl.textContent = "Interactive 2D Mode";

    var def = getNodeDefinitions(sceneId);
    if (sceneId === "scd2-timeline") {
      def = {
        nodes: [
          { id: "v1", pos: [-3.0, 0.6, 0], hex: "#64748B", icon: "📍", title: "v1: SP", sub: "2017–2018 Closed", hints: ["SCD2", "MERG"], descAr: "<strong>الـ Version التاريخية v1 (SP):</strong> اتقفلت سنة 2018 لما العميل غيّر عنوانه.", descEn: "<strong>Historical v1 (SP):</strong> Closed in 2018." },
          { id: "v2", pos: [0.0, 0.6, 0], hex: "#94A3B8", icon: "📍", title: "v2: RJ", sub: "2019–2023 Closed", hints: ["SCD2", "fact_orders"], descAr: "<strong>الـ Version التاريخية v2 (RJ):</strong> اتقفلت سنة 2023 وفضل Order 2021 مربوط بيها.", descEn: "<strong>Historical v2 (RJ):</strong> Closed in 2023." },
          { id: "v3", pos: [3.0, 0.6, 0], hex: "#10B981", icon: "✅", title: "v3: MG", sub: "2024–2026 ACTIVE", hints: ["is_current", "Delta"], descAr: "<strong>الـ Version النشطة v3 (MG):</strong> <span class='mono'>is_current = 1</span> وبتستقبل الـ Orders الحالية.", descEn: "<strong>Active v3 (MG):</strong> <span class='mono'>is_current = 1</span>." }
        ],
        edges: []
      };
    }

    if (labelsEl) {
      labelsEl.innerHTML = "";
      def.nodes.forEach(function (n) {
        var chip = document.createElement("button");
        chip.type = "button";
        chip.className = "olist-3d-chip";
        chip.style.setProperty("--chip-col", n.hex);
        chip.style.left = (50 + n.pos[0] * 10) + "%";
        chip.style.top = (46 - n.pos[1] * 17) + "%";
        chip.innerHTML =
          '<span class="ch-ico">' + n.icon + '</span>' +
          '<span class="ch-txt"><span class="ch-title">' + n.title + '</span><span class="ch-sub">' + n.sub + '</span></span>';
        chip.addEventListener("click", function () {
          labelsEl.querySelectorAll(".olist-3d-chip").forEach(function (c) { c.classList.remove("active"); });
          chip.classList.add("active");
          if (inspectorEl) {
            var jumpTxt = isAr ? "اقرأ الشرح بالتفصيل تحت ↓" : "Jump to Detailed Explanation ↓";
            inspectorEl.innerHTML = (isAr ? n.descAr : n.descEn) + '<br><button type="button" class="olist-jump-btn">' + jumpTxt + "</button>";
            var jb = inspectorEl.querySelector(".olist-jump-btn");
            if (jb) jb.addEventListener("click", function () { jumpToMatchingSection(n.hints); });
          }
        });
        labelsEl.appendChild(chip);
      });
    }

    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    var pts = [];
    for (var i = 0; i < 48; i++) {
      pts.push({ x: Math.random(), y: Math.random(), vx: (Math.random() - 0.5) * 0.003, vy: (Math.random() - 0.5) * 0.003, r: 1.5 + Math.random() * 2, c: i % 2 ? "#38BDF8" : "#1456F1" });
    }
    function tick() {
      var w = canvas.clientWidth || 500;
      var h = canvas.clientHeight || 360;
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      ctx.clearRect(0, 0, w, h);
      for (var i = 0; i < pts.length; i++) {
        var p = pts[i];
        p.x = (p.x + p.vx + 1) % 1;
        p.y = (p.y + p.vy + 1) % 1;
        ctx.beginPath();
        ctx.arc(p.x * w, p.y * h, p.r, 0, Math.PI * 2);
        ctx.fillStyle = p.c;
        ctx.fill();
      }
      window.requestAnimationFrame(tick);
    }
    tick();
  }

  /* ========================================================================
     Three.js r128 Bespoke 3D Scene Builder + Screen-Space Label Projector
     ======================================================================== */
  function initThreeScene(sceneId, mountEl, isAr) {
    var canvas = mountEl.querySelector("#olist3dCanvas");
    var pinsEl = mountEl.querySelector("#olist3dPins");
    var labelsEl = mountEl.querySelector("#olist3dLabels");
    var inspectorEl = mountEl.querySelector("#olist3dInspector");
    var counterEl = mountEl.querySelector("#olist3dCounter");
    if (!canvas) return;

    if (typeof window.THREE === "undefined") {
      start2DFallback(sceneId, mountEl, isAr);
      return;
    }

    var THREE = window.THREE;
    var renderer;
    try {
      renderer = new THREE.WebGLRenderer({ canvas: canvas, antialias: true, alpha: true });
    } catch (e) {
      start2DFallback(sceneId, mountEl, isAr);
      return;
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    var scene = new THREE.Scene();
    var camera = new THREE.PerspectiveCamera(45, (canvas.clientWidth || 540) / (canvas.clientHeight || 430), 0.1, 100);
    camera.position.set(0, 1.5, 11.8);
    camera.lookAt(0, 0, 0);

    scene.add(new THREE.AmbientLight(0x93c5fd, 1.0));
    var pLight1 = new THREE.PointLight(0x38bdf8, 2.3, 35);
    pLight1.position.set(5, 6, 7);
    scene.add(pLight1);
    var pLight2 = new THREE.PointLight(0x1456f1, 2.0, 35);
    pLight2.position.set(-6, -3, 6);
    scene.add(pLight2);

    var root = new THREE.Group();
    scene.add(root);

    var starGeo = new THREE.BufferGeometry();
    var starCount = 140;
    var starPos = new Float32Array(starCount * 3);
    for (var s = 0; s < starCount; s++) {
      starPos[s * 3] = (Math.random() - 0.5) * 18;
      starPos[s * 3 + 1] = (Math.random() - 0.5) * 10;
      starPos[s * 3 + 2] = (Math.random() - 0.5) * 12;
    }
    starGeo.setAttribute("position", new THREE.BufferAttribute(starPos, 3));
    var stars = new THREE.Points(starGeo, new THREE.PointsMaterial({ color: 0x38bdf8, size: 0.06, transparent: true, opacity: 0.55 }));
    scene.add(stars);

    var state = {
      targetRotY: 0,
      targetRotX: 0.14,
      autoRotate: true,
      dragging: false,
      moved: false,
      lastX: 0,
      lastY: 0,
      pulses: [],
      animators: [],
      labeledNodes: [],
      edgeTags: [],
      scdVersionCount: 3,
      scdGroup: null
    };

    function createGeometry(type, r) {
      if (type === "octa") return new THREE.OctahedronGeometry(r, 0);
      if (type === "icosa") return new THREE.IcosahedronGeometry(r, 1);
      if (type === "cyl") return new THREE.CylinderGeometry(r * 0.85, r * 0.85, r * 1.65, 22);
      if (type === "plate") return new THREE.BoxGeometry(0.28, 2.2, 1.85);
      if (type === "box") return new THREE.BoxGeometry(r * 1.4, r * 1.4, r * 1.4);
      return new THREE.SphereGeometry(r, 22, 22);
    }

    function addBeam(p1, p2, color) {
      var pts = [new THREE.Vector3(p1[0], p1[1], p1[2]), new THREE.Vector3(p2[0], p2[1], p2[2])];
      var g = new THREE.BufferGeometry().setFromPoints(pts);
      var m = new THREE.LineBasicMaterial({ color: color, transparent: true, opacity: 0.65 });
      var line = new THREE.Line(g, m);
      root.add(line);
      return line;
    }

    function spawnTravelPulse(pathPts, color, speed) {
      var geo = new THREE.SphereGeometry(0.14, 12, 12);
      var mat = new THREE.MeshBasicMaterial({ color: color });
      var mesh = new THREE.Mesh(geo, mat);
      root.add(mesh);
      state.pulses.push({
        mesh: mesh,
        pts: pathPts.map(function (v) { return new THREE.Vector3(v[0], v[1], v[2]); }),
        t: 0,
        speed: speed || 0.02
      });
    }

    function selectNode(node) {
      state.autoRotate = false;
      if (typeof node.rotY === "number") {
        state.targetRotY = node.rotY;
      }
      state.labeledNodes.forEach(function (n) {
        if (n.chipEl) n.chipEl.classList.toggle("active", n.id === node.id);
        if (n.mesh && n.mesh.material) {
          n.mesh.material.emissiveIntensity = n.id === node.id ? 0.68 : 0.28;
        }
      });
      if (counterEl) counterEl.textContent = node.title + " · " + node.sub;
      if (inspectorEl) {
        var jumpTxt = isAr ? "اقرأ الشرح بالتفصيل تحت ↓" : "Jump to Detailed Explanation ↓";
        inspectorEl.innerHTML =
          (isAr ? node.descAr : node.descEn) +
          '<br><button type="button" class="olist-jump-btn">' + jumpTxt + "</button>";
        var jb = inspectorEl.querySelector(".olist-jump-btn");
        if (jb) {
          jb.addEventListener("click", function () {
            jumpToMatchingSection(node.hints);
          });
        }
      }
      if (node.pos) {
        spawnTravelPulse([[0, 0, 0], node.pos], node.color || 0x38bdf8, 0.03);
      }
    }

    function registerNodeAndChip(nodeDef, parentGroup) {
      var mesh = new THREE.Mesh(
        createGeometry(nodeDef.type, nodeDef.r),
        new THREE.MeshStandardMaterial({
          color: nodeDef.color,
          emissive: nodeDef.color,
          emissiveIntensity: 0.28,
          metalness: 0.35,
          roughness: 0.25,
          transparent: nodeDef.type === "plate",
          opacity: nodeDef.type === "plate" ? 0.80 : 1.0
        })
      );
      mesh.position.set(nodeDef.pos[0], nodeDef.pos[1], nodeDef.pos[2]);
      mesh.userData = { nodeId: nodeDef.id };
      (parentGroup || root).add(mesh);

      if (nodeDef.type === "octa" || nodeDef.type === "icosa") {
        state.animators.push(function (t) { mesh.rotation.y = t * 0.5; });
      }

      var chip = null;
      if (labelsEl) {
        chip = document.createElement("button");
        chip.type = "button";
        chip.className = "olist-3d-chip";
        chip.style.setProperty("--chip-col", nodeDef.hex);
        chip.innerHTML =
          '<span class="ch-ico">' + nodeDef.icon + '</span>' +
          '<span class="ch-txt">' +
            '<span class="ch-title">' + nodeDef.title + '</span>' +
            '<span class="ch-sub">' + nodeDef.sub + '</span>' +
          '</span>';
        chip.addEventListener("click", function (ev) {
          ev.stopPropagation();
          selectNode(nodeObj);
        });
        labelsEl.appendChild(chip);
      }

      var nodeObj = Object.assign({}, nodeDef, { mesh: mesh, chipEl: chip });
      state.labeledNodes.push(nodeObj);
      return nodeObj;
    }

    function registerEdge(edgeDef, nodeMap, parentGroup) {
      var nA = nodeMap[edgeDef.a];
      var nB = nodeMap[edgeDef.b];
      if (!nA || !nB) return;
      var line = addBeam(nA.pos, nB.pos, edgeDef.col);
      if (parentGroup && parentGroup !== root) {
        root.remove(line);
        parentGroup.add(line);
      }
      if (labelsEl && edgeDef.label) {
        var el = document.createElement("span");
        el.className = "olist-3d-edge-tag";
        el.textContent = edgeDef.label;
        labelsEl.appendChild(el);
        state.edgeTags.push({ meshA: nA.mesh, meshB: nB.mesh, el: el });
      }
    }

    function buildScdScene(versionCount) {
      if (state.scdGroup) {
        root.remove(state.scdGroup);
      }
      state.labeledNodes = [];
      state.edgeTags = [];
      if (labelsEl) labelsEl.innerHTML = "";

      var g = new THREE.Group();
      state.scdGroup = g;
      root.add(g);

      var cities = [
        { state: "SP", city: "Sao Paulo", yrs: "2017–2018", sk: 101, ordYr: "2018" },
        { state: "RJ", city: "Rio de Janeiro", yrs: "2019–2023", sk: 204, ordYr: "2021" },
        { state: "MG", city: "Belo Horizonte", yrs: "2024–2026", sk: 309, ordYr: "2025" },
        { state: "PR", city: "Curitiba", yrs: "2026+ Live", sk: 412, ordYr: "2026" },
        { state: "SC", city: "Florianopolis", yrs: "2026+ Next", sk: 518, ordYr: "2026" }
      ];

      var step = versionCount <= 3 ? 2.85 : 2.15;
      var startX = -((versionCount - 1) * step) / 2;
      var spinePts = [new THREE.Vector3(startX, 0.75, 0), new THREE.Vector3(-startX, 0.75, 0)];
      g.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(spinePts), new THREE.LineBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.7 })));

      var nodeMap = {};
      for (var i = 0; i < versionCount; i++) {
        var info = cities[i] || cities[cities.length - 1];
        var isCur = (i === versionCount - 1);
        var x = startX + i * step;

        var vNode = registerNodeAndChip({
          id: "v" + (i + 1),
          pos: [x, 0.75, 0],
          labelDy: -56,
          type: "sphere",
          r: isCur ? 0.50 : 0.38,
          color: isCur ? 0x10b981 : 0x64748b,
          hex: isCur ? "#10B981" : "#94A3B8",
          icon: isCur ? "✅" : "📍",
          title: "v" + (i + 1) + ": " + info.state + (isCur ? " (ACTIVE)" : " (Closed)"),
          sub: "sk=" + info.sk + " · " + info.yrs,
          rotY: 0,
          hints: ["SCD", "dim_customer", "is_current", "MERGE"],
          descAr: "<strong>الـ Version v" + (i + 1) + " (" + info.city + " - " + info.state + "):</strong> الـ Surrogate Key <span class='mono'>customer_sk = " + info.sk + "</span> للفترة " + info.yrs + (isCur ? " (<span class='mono'>is_current = 1</span> شغالة دلوقتي)." : " (<span class='mono'>is_current = 0</span> مقفولة)."),
          descEn: "<strong>Version v" + (i + 1) + " (" + info.city + ", " + info.state + "):</strong> Surrogate key <span class='mono'>customer_sk=" + info.sk + "</span> for " + info.yrs + "."
        }, g);
        nodeMap[vNode.id] = vNode;

        var fNode = registerNodeAndChip({
          id: "ord" + (i + 1),
          pos: [x, -1.4, 0.35],
          labelDy: 48,
          type: "box",
          r: 0.40,
          color: 0xf59e0b,
          hex: "#F59E0B",
          icon: "🛒",
          title: "Order " + info.ordYr,
          sub: "FK sk=" + info.sk + " (" + info.state + ")",
          rotY: 0,
          hints: ["fact_orders", "Point-in-Time", "As-Was", "الأعمال"],
          descAr: "<strong>Order سنة " + info.ordYr + " (`fact_orders`):</strong> مربوط للأبد بـ <span class='mono'>customer_sk = " + info.sk + "</span> عشان يتحسب ضمن مبيعات <strong>" + info.state + "</strong> مهما العميل سافر بعد كده.",
          descEn: "<strong>Order (" + info.ordYr + "):</strong> Pinned forever to <span class='mono'>customer_sk=" + info.sk + "</span> so historical sales in <strong>" + info.state + "</strong> never mutate."
        }, g);
        nodeMap[fNode.id] = fNode;

        registerEdge({ a: vNode.id, b: fNode.id, col: isCur ? 0x10b981 : 0xf59e0b, label: "sk=" + info.sk }, nodeMap, g);
      }
    }

    if (sceneId === "scd2-timeline") {
      state.rebuildScd = buildScdScene;
      buildScdScene(3);
    } else {
      var def = getNodeDefinitions(sceneId);
      var nodeMap = {};
      def.nodes.forEach(function (nd) {
        nodeMap[nd.id] = registerNodeAndChip(nd, root);
      });
      def.edges.forEach(function (ed) {
        registerEdge(ed, nodeMap, root);
      });
      if (sceneId === "portal-hub" || sceneId === "gold-star-schema") {
        var orbitRing = new THREE.Mesh(
          new THREE.TorusGeometry(3.25, 0.025, 10, 96),
          new THREE.MeshBasicMaterial({ color: 0x38bdf8, transparent: true, opacity: 0.32 })
        );
        orbitRing.rotation.x = Math.PI / 2.25;
        root.add(orbitRing);
      }
    }

    // Wire toolbar action buttons
    var actBtns = mountEl.querySelectorAll("[data-3d-act]");
    for (var b = 0; b < actBtns.length; b++) {
      actBtns[b].addEventListener("click", function (ev) {
        var act = ev.currentTarget.getAttribute("data-3d-act");
        handleSceneAction(act, sceneId, state, inspectorEl, counterEl, isAr, spawnTravelPulse, selectNode);
      });
    }

    // Raycaster for clicking 3D meshes directly in addition to clicking floating labels
    var raycaster = new THREE.Raycaster();
    var pointerNdc = new THREE.Vector2();

    canvas.addEventListener("pointerdown", function (e) {
      state.dragging = true;
      state.moved = false;
      state.autoRotate = false;
      state.lastX = e.clientX;
      state.lastY = e.clientY;
    });
    window.addEventListener("pointerup", function (e) {
      if (state.dragging && !state.moved) {
        var rect = canvas.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0) {
          pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
          pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
          raycaster.setFromCamera(pointerNdc, camera);
          var meshes = state.labeledNodes.map(function (n) { return n.mesh; });
          var hits = raycaster.intersectObjects(meshes, false);
          if (hits.length > 0 && hits[0].object.userData.nodeId) {
            var hitId = hits[0].object.userData.nodeId;
            for (var k = 0; k < state.labeledNodes.length; k++) {
              if (state.labeledNodes[k].id === hitId) {
                selectNode(state.labeledNodes[k]);
                break;
              }
            }
          }
        }
      }
      state.dragging = false;
    });
    window.addEventListener("pointermove", function (e) {
      if (!state.dragging) return;
      var dx = e.clientX - state.lastX;
      var dy = e.clientY - state.lastY;
      if (Math.abs(dx) + Math.abs(dy) > 3) state.moved = true;
      state.lastX = e.clientX;
      state.lastY = e.clientY;
      state.targetRotY += dx * 0.008;
      state.targetRotX = Math.max(-0.75, Math.min(0.75, state.targetRotX + dy * 0.006));
    });

    function resize() {
      var w = canvas.clientWidth || 520;
      var h = canvas.clientHeight || 400;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    }
    resize();
    if (window.ResizeObserver) {
      new window.ResizeObserver(resize).observe(canvas.parentElement);
    } else {
      window.addEventListener("resize", resize);
    }

    var startMs = performance.now();
    var tmpV = new THREE.Vector3();
    var tmpV2 = new THREE.Vector3();

    function projectOverlayLabels(w, h) {
      var placed = [];
      for (var i = 0; i < state.labeledNodes.length; i++) {
        var n = state.labeledNodes[i];
        if (!n.chipEl || !n.mesh) continue;
        n.mesh.getWorldPosition(tmpV);
        tmpV.project(camera);
        if (tmpV.z > 1) {
          n.chipEl.style.display = "none";
          continue;
        }
        n.chipEl.style.display = "inline-flex";
        var ax = (tmpV.x * 0.5 + 0.5) * w;
        var ay = (-tmpV.y * 0.5 + 0.5) * h;
        var dy = typeof n.labelDy === "number" ? n.labelDy : -56;
        var lx = Math.max(66, Math.min(w - 66, ax));
        var ly = Math.max(26, Math.min(h - 68, ay + dy));
        placed.push({ node: n, ax: ax, ay: ay, lx: lx, ly: ly, z: tmpV.z });
      }

      // 2-pass lightweight bounding-box collision repulsion so chips never stack
      var chipW = 122, chipH = 36;
      for (var pass = 0; pass < 2; pass++) {
        for (var a = 0; a < placed.length; a++) {
          for (var b = a + 1; b < placed.length; b++) {
            var pa = placed[a], pb = placed[b];
            var dx = pb.lx - pa.lx;
            var dy = pb.ly - pa.ly;
            var ox = chipW - Math.abs(dx);
            var oy = chipH - Math.abs(dy);
            if (ox > 0 && oy > 0) {
              if (oy <= ox) {
                var sy = dy >= 0 ? 1 : -1;
                pa.ly -= sy * (oy * 0.52);
                pb.ly += sy * (oy * 0.52);
              } else {
                var sx = dx >= 0 ? 1 : -1;
                pa.lx -= sx * (ox * 0.52);
                pb.lx += sx * (ox * 0.52);
              }
              pa.lx = Math.max(66, Math.min(w - 66, pa.lx));
              pb.lx = Math.max(66, Math.min(w - 66, pb.lx));
              pa.ly = Math.max(26, Math.min(h - 68, pa.ly));
              pb.ly = Math.max(26, Math.min(h - 68, pb.ly));
            }
          }
        }
      }

      var pinHtml = "";
      for (var p = 0; p < placed.length; p++) {
        var item = placed[p];
        item.node.chipEl.style.left = item.lx.toFixed(1) + "px";
        item.node.chipEl.style.top = item.ly.toFixed(1) + "px";
        item.node.chipEl.style.zIndex = String(Math.round((1 - item.z) * 20) + 5);
        pinHtml +=
          '<line x1="' + item.ax.toFixed(1) + '" y1="' + item.ay.toFixed(1) + '" ' +
          'x2="' + item.lx.toFixed(1) + '" y2="' + item.ly.toFixed(1) + '" ' +
          'stroke="' + item.node.hex + '" stroke-width="1.35" stroke-dasharray="3 3" stroke-opacity="0.72" />' +
          '<circle cx="' + item.ax.toFixed(1) + '" cy="' + item.ay.toFixed(1) + '" r="3.4" fill="' + item.node.hex + '" stroke="#020B26" stroke-width="1.2" />';
      }
      if (pinsEl) {
        pinsEl.setAttribute("viewBox", "0 0 " + w + " " + h);
        pinsEl.innerHTML = pinHtml;
      }

      // Project edge midpoint tags only when endpoints have ample room
      for (var e = 0; e < state.edgeTags.length; e++) {
        var et = state.edgeTags[e];
        et.meshA.getWorldPosition(tmpV);
        et.meshB.getWorldPosition(tmpV2);
        var pA = tmpV.clone().project(camera);
        var pB = tmpV2.clone().project(camera);
        if (pA.z > 1 || pB.z > 1) {
          et.el.style.display = "none";
          continue;
        }
        var x1 = (pA.x * 0.5 + 0.5) * w, y1 = (-pA.y * 0.5 + 0.5) * h;
        var x2 = (pB.x * 0.5 + 0.5) * w, y2 = (-pB.y * 0.5 + 0.5) * h;
        if (Math.hypot(x2 - x1, y2 - y1) < 115) {
          et.el.style.display = "none";
          continue;
        }
        et.el.style.display = "inline-block";
        et.el.style.left = ((x1 + x2) * 0.5).toFixed(1) + "px";
        et.el.style.top = ((y1 + y2) * 0.5).toFixed(1) + "px";
      }
    }

    function animate(now) {
      var t = (now - startMs) * 0.001;
      if (state.autoRotate && !state.dragging) {
        state.targetRotY = Math.sin(t * 0.35) * 0.22;
      }
      root.rotation.y += (state.targetRotY - root.rotation.y) * 0.08;
      root.rotation.x += (state.targetRotX - root.rotation.x) * 0.08;
      stars.rotation.y = t * 0.03;

      for (var i = 0; i < state.animators.length; i++) {
        state.animators[i](t);
      }
      for (var j = state.pulses.length - 1; j >= 0; j--) {
        var p = state.pulses[j];
        p.t += p.speed;
        if (p.t >= 1) {
          root.remove(p.mesh);
          state.pulses.splice(j, 1);
          continue;
        }
        var segTotal = p.pts.length - 1;
        var scaled = p.t * segTotal;
        var idx = Math.min(segTotal - 1, Math.floor(scaled));
        p.mesh.position.lerpVectors(p.pts[idx], p.pts[idx + 1], scaled - idx);
      }

      root.updateMatrixWorld();
      renderer.render(scene, camera);
      projectOverlayLabels(canvas.clientWidth || 540, canvas.clientHeight || 430);
      window.requestAnimationFrame(animate);
    }
    window.requestAnimationFrame(animate);
  }

  function handleSceneAction(act, sceneId, state, inspectorEl, counterEl, isAr, spawnTravelPulse, selectNode) {
    function pickById(id) {
      for (var i = 0; i < state.labeledNodes.length; i++) {
        if (state.labeledNodes[i].id === id) {
          selectNode(state.labeledNodes[i]);
          return;
        }
      }
    }

    if (sceneId === "gold-star-schema") {
      if (act === "orders") pickById("fact_orders");
      else if (act === "items") pickById("fact_items");
      else if (act === "funnel") pickById("fact_funnel");
      else if (act === "parity") {
        if (counterEl) counterEl.textContent = "Parity 100.00%";
        if (inspectorEl) {
          inspectorEl.innerHTML = isAr
            ? "<strong>Financial Parity متأكد 100%:</strong> <span class='mono'>silver.order_items (14,184,501.12) == gold.fact_order_items (14,184,501.12) == gold.fact_orders (14,184,501.12)</span> — الفرق = <strong>0.00</strong>!"
            : "<strong>100% Verified Parity:</strong> <span class='mono'>silver.order_items == gold.fact_order_items == gold.fact_orders = R$ 14,184,501.12</span> (diff = <strong>0.00</strong>).";
        }
        spawnTravelPulse([[-1.85, -0.55, 0.9], [0, 0.85, 0], [1.85, -0.55, 0.9]], 0x10b981, 0.02);
      }
      return;
    }

    if (sceneId === "medallion-pipeline") {
      if (act === "batch") {
        if (counterEl) counterEl.textContent = "Batch: +4,000 Orders";
        if (inspectorEl) {
          inspectorEl.innerHTML = isAr
            ? "<strong>Batch 2019–2026:</strong> الـ Data Gateway سحب الزيادات (<span class='mono'>loaded_at</span>) → ADLS Bronze → Incremental Delta MERGE في Silver → Gold Star Schema (تطابق 100%)."
            : "<strong>2019–2026 Batch Wave:</strong> Data Gateway pulls watermark deltas → ADLS Bronze → Silver Delta MERGE → Gold Star Schema (100% Parity).";
        }
        spawnTravelPulse([[-4.1, 0.35, 0], [-2.05, 0.35, 0], [0, 0.35, 0], [2.05, 0.35, 0], [4.1, 0.35, 0]], 0x1456f1, 0.015);
      } else if (act === "stream") {
        if (counterEl) counterEl.textContent = "Stream: Eventstream Live";
        if (inspectorEl) {
          inspectorEl.innerHTML = isAr
            ? "<strong>Eventstream الحي:</strong> أحداث <span class='mono'>order_created → order_delivered</span> بتوصل لحظيًا عبر Event Hubs لحد <span class='mono'>gold.fact_live_orders</span> (116 Live Order)."
            : "<strong>Live Eventstream Pulse:</strong> JSON lifecycle events stream via Event Hubs directly to <span class='mono'>gold.fact_live_orders</span> (116 live orders).";
        }
        spawnTravelPulse([[-4.1, 0.9, 0.4], [-2.05, 0.9, 0.4], [0, 0.9, 0.4], [2.05, 0.9, 0.4], [4.1, 0.9, 0.4]], 0x38bdf8, 0.026);
      } else if (act === "chaos") {
        pickById("quarantine");
        if (counterEl) counterEl.textContent = "Quarantined: +1 Chaos Row";
        spawnTravelPulse([[-4.1, -0.1, 0], [-2.05, -0.1, 0], [0, 0.35, 0], [0, -1.8, 0.4]], 0xf43f5e, 0.02);
      }
      return;
    }

    if (sceneId === "scd2-timeline") {
      if (act === "relocate") {
        state.scdVersionCount = Math.min(5, state.scdVersionCount + 1);
        if (state.rebuildScd) state.rebuildScd(state.scdVersionCount);
        if (counterEl) counterEl.textContent = "Active: v" + state.scdVersionCount + " (is_current=1)";
        if (inspectorEl) {
          inspectorEl.innerHTML = isAr
            ? "<strong>MERGE SCD Type 2:</strong> قفلنا الـ Version القديمة (<span class='mono'>is_current=0</span>) وفتحنا <strong>v" + state.scdVersionCount + "</strong> النشطة الجديدة، مع الحفاظ على ربط الـ Orders القديمة بمفاتيحها (<span class='mono'>customer_sk</span>)."
            : "<strong>SCD2 MERGE Executed:</strong> Closed prior row and inserted active <strong>v" + state.scdVersionCount + "</strong> while historical order cubes stay pinned to prior surrogate keys.";
        }
        spawnTravelPulse([[-2.5, 0.85, 0], [2.5, 0.85, 0]], 0x10b981, 0.025);
      } else {
        state.scdVersionCount = 3;
        if (state.rebuildScd) state.rebuildScd(3);
        if (counterEl) counterEl.textContent = "Reset: 3 Versions";
        if (inspectorEl) inspectorEl.innerHTML = SCENE_CONFIG["scd2-timeline"][isAr ? "ar" : "en"].inspectDefault;
      }
      return;
    }

    if (sceneId === "infra-topology") {
      if (act === "pulse") {
        if (counterEl) counterEl.textContent = "TLS 1.3 + Gateway Sync";
        if (inspectorEl) {
          inspectorEl.innerHTML = isAr
            ? "<strong>نبضة متأمّنة:</strong> اتصال MongoDB متشفّر بـ <span class='mono'>TLS 1.3 + X.509</span> مع SQL Server عبر On-Premises Data Gateway لـ Azure ADLS Gen2."
            : "<strong>Encrypted Bridge Active:</strong> MongoDB wire-encrypted via <span class='mono'>TLS 1.3</span> alongside SQL Server through On-Premises Data Gateway to Azure ADLS Gen2.";
        }
        spawnTravelPulse([[-3.5, 1.3, 0.3], [-1.4, 0.1, 0], [1.4, 0.1, 0], [3.5, 1.3, -0.3]], 0x38bdf8, 0.018);
        spawnTravelPulse([[-3.5, -1.15, 0.3], [-1.4, 0.1, 0], [1.4, 0.1, 0], [3.5, -1.15, -0.3]], 0x10b981, 0.018);
      } else {
        pickById("fabric");
      }
      return;
    }

    // portal-hub
    if (act === "overview") pickById("onelake");
    else if (act === "sources") pickById("sql_src");
    else if (act === "medallion") pickById("silver_node");
    else if (act === "bi") pickById("bi_node");
  }

  /* ========================================================================
     GSAP ScrollTrigger Animations (Progressive Enhancement — always visible!)
     ======================================================================== */
  function initGsapAnimations() {
    if (typeof window.gsap === "undefined") return;
    var gsap = window.gsap;
    if (typeof window.ScrollTrigger !== "undefined") {
      gsap.registerPlugin(window.ScrollTrigger);
    }
    var targets = document.querySelectorAll("main .card, main section:not(.olist-3d-shell), main .kpi");
    for (var i = 0; i < targets.length; i++) {
      var el = targets[i];
      if (el.getBoundingClientRect().top < window.innerHeight * 0.95) continue;
      if (typeof window.ScrollTrigger !== "undefined") {
        gsap.from(el, {
          y: 18,
          duration: 0.48,
          ease: "power2.out",
          clearProps: "transform",
          scrollTrigger: {
            trigger: el,
            start: "top 92%",
            once: true
          }
        });
      }
    }
  }

  /* ========================================================================
     Bootstrap on DOMContentLoaded
     ======================================================================== */
  document.addEventListener("DOMContentLoaded", function () {
    applyStoredTheme();
    wrapLegacyThemeToggle();
    injectPortalStrip();

    var sceneId = document.documentElement.getAttribute("data-olist-scene") || "portal-hub";
    var isAr = (document.documentElement.lang || "").toLowerCase().indexOf("ar") === 0;
    var mountEl = document.getElementById("olist3dMount");

    if (mountEl) {
      mountEl.innerHTML = build3DMountHTML(sceneId, isAr);
      initThreeScene(sceneId, mountEl, isAr);
    }

    initGsapAnimations();
  });
})();
