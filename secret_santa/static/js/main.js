/* Corporate Secret Santa — front-end behaviour and SVG animations */
(function () {
  "use strict";
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const SVG_NS = "http://www.w3.org/2000/svg";
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

  function getCookie(name) {
    const m = document.cookie.match("(^|;)\\s*" + name + "=([^;]+)");
    return m ? decodeURIComponent(m[2]) : "";
  }

  /* ---------- Falling SVG snowflakes ---------- */
  function flakeSVG(size) {
    const arm = '<line x1="0" y1="0" x2="0" y2="-10"/><line x1="0" y1="-6" x2="-3" y2="-9"/><line x1="0" y1="-6" x2="3" y2="-9"/>';
    let arms = "";
    for (let i = 0; i < 6; i++) arms += `<g transform="rotate(${i * 60})">${arm}</g>`;
    return `<svg viewBox="-12 -12 24 24" width="${size}" height="${size}"><g stroke="#fff" stroke-width="1.6" stroke-linecap="round">${arms}</g></svg>`;
  }
  function makeSnow() {
    const host = $("#snow");
    if (!host || reduceMotion) return;
    const count = window.innerWidth < 600 ? 22 : 45;
    for (let i = 0; i < count; i++) {
      const el = document.createElement("div");
      el.className = "flake";
      const fall = 9 + Math.random() * 14;
      el.style.left = Math.random() * 100 + "vw";
      el.style.opacity = (0.35 + Math.random() * 0.6).toFixed(2);
      el.style.animationDuration = fall + "s";
      el.style.animationDelay = -Math.random() * fall + "s";
      el.innerHTML = flakeSVG(8 + Math.random() * 16);
      el.firstChild.style.animationDuration = `${2 + Math.random() * 3}s, ${6 + Math.random() * 10}s`;
      host.appendChild(el);
    }
  }

  /* ---------- Mobile menu ---------- */
  function wireNav() {
    const btn = $(".nav-toggle");
    if (!btn) return;
    btn.addEventListener("click", () => {
      const open = document.body.classList.toggle("nav-open");
      btn.setAttribute("aria-expanded", open);
    });
  }

  /* ---------- Copy buttons ---------- */
  function wireCopy() {
    $$(".copy[data-copy]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try { await navigator.clipboard.writeText(btn.dataset.copy); }
        catch (_) {
          const t = document.createElement("textarea");
          t.value = btn.dataset.copy; document.body.appendChild(t); t.select();
          document.execCommand("copy"); t.remove();
        }
        const old = btn.textContent;
        btn.textContent = "Copied ✓";
        setTimeout(() => (btn.textContent = old), 1500);
      });
    });
  }

  /* ---------- Festive confirm dialog for destructive forms ---------- */
  function wireConfirm() {
    const box = $("#confirmBox");
    if (!box) return;
    let pending = null;
    $$("form[data-confirm]").forEach((form) => {
      form.addEventListener("submit", (e) => {
        if (form.dataset.ok) return;
        e.preventDefault();
        pending = form;
        $("#confirmText").textContent = form.dataset.confirm;
        box.hidden = false;
        $("#confirmYes").focus();
      });
    });
    const close = () => { box.hidden = true; pending = null; };
    $("#confirmNo").addEventListener("click", close);
    box.addEventListener("click", (e) => { if (e.target === box) close(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !box.hidden) close(); });
    $("#confirmYes").addEventListener("click", () => {
      if (!pending) return;
      pending.dataset.ok = "1";
      pending.submit();
    });
  }

  /* ---------- Event creation form ---------- */
  window.initEventForm = function () {
    const form = $("#eventForm");
    if (!form) return;
    const dirEl = $("#directory-data");
    const directory = dirEl ? JSON.parse(dirEl.textContent) : {};
    const companies = Object.keys(directory);
    const company = $("#company"), dept = $("#department"), box = $("#suggestions");
    const deptList = $("#deptList"), chips = $("#deptChips"), hint = $("#dirHint");
    let active = -1;

    function findCompany(name) {
      const n = name.trim().toLowerCase();
      return companies.find((c) => c.toLowerCase() === n);
    }
    function showDepartments() {
      const match = findCompany(company.value);
      const depts = match ? directory[match] : [];
      deptList.innerHTML = "";
      chips.innerHTML = "";
      depts.forEach((d) => {
        const o = document.createElement("option"); o.value = d; deptList.appendChild(o);
        const b = document.createElement("button");
        b.type = "button"; b.className = "chip chip-btn" + (d.toLowerCase() === dept.value.trim().toLowerCase() ? " hit" : "");
        b.textContent = d;
        b.addEventListener("click", () => { dept.value = d; showDepartments(); });
        chips.appendChild(b);
      });
      hint.textContent = match
        ? `${match} has ${depts.length} department${depts.length === 1 ? "" : "s"} in the directory. Pick one, type a new one, or leave it blank.`
        : "";
    }
    function closeBox() { box.hidden = true; active = -1; }
    function pick(name) { company.value = name; closeBox(); showDepartments(); dept.focus(); }
    function renderSuggestions() {
      const q = company.value.trim().toLowerCase();
      box.innerHTML = "";
      if (!q) return closeBox();
      const rank = (c) => {
        const n = c.toLowerCase();
        if (n.startsWith(q)) return 0;
        if (n.split(/\s+/).some((w) => w.startsWith(q))) return 1;
        if (n.includes(q)) return 2;
        return directory[c].some((d) => d.toLowerCase().includes(q)) ? 3 : 9;
      };
      const hits = companies.filter((c) => rank(c) < 9).sort((a, b) => rank(a) - rank(b)).slice(0, 8);
      if (!hits.length) return closeBox();
      hits.forEach((c, i) => {
        const li = document.createElement("li");
        li.setAttribute("role", "option");
        li.innerHTML = `<b></b><small></small>`;
        li.querySelector("b").textContent = c;
        li.querySelector("small").textContent = directory[c].join(" · ");
        li.addEventListener("mousedown", (e) => { e.preventDefault(); pick(c); });
        if (i === active) li.classList.add("active");
        box.appendChild(li);
      });
      box.hidden = false;
    }
    company.addEventListener("input", () => { active = -1; renderSuggestions(); showDepartments(); });
    company.addEventListener("keydown", (e) => {
      const items = $$("li", box);
      if (box.hidden || !items.length) return;
      if (e.key === "ArrowDown") { active = (active + 1) % items.length; e.preventDefault(); }
      else if (e.key === "ArrowUp") { active = (active - 1 + items.length) % items.length; e.preventDefault(); }
      else if (e.key === "Enter" && active >= 0) { e.preventDefault(); pick(items[active].querySelector("b").textContent); return; }
      else if (e.key === "Escape") return closeBox();
      else return;
      items.forEach((li, i) => li.classList.toggle("active", i === active));
    });
    company.addEventListener("blur", () => setTimeout(closeBox, 120));
    dept.addEventListener("input", showDepartments);
    showDepartments();

    /* The rest is for the old upload form; the organization form has no employee list. */
    if (!$("#count")) return;

    /* employee tally: file rows + manual rows vs. declared count */
    const count = $("#count"), listedEl = $("#listed"), expectedEl = $("#expected"), tally = $("#tally");
    let fileRows = 0;
    const manualCount = () => $$("#rows .mrow").filter((r) => r.querySelector('[name="m_email"]').value.trim()).length;
    function updateTally() {
      const listed = fileRows + manualCount();
      const expected = parseInt(count.value, 10);
      listedEl.textContent = listed;
      expectedEl.textContent = isNaN(expected) ? "?" : expected;
      tally.classList.toggle("ok", !isNaN(expected) && listed === expected && listed > 0);
      tally.classList.toggle("off", !isNaN(expected) && listed > 0 && listed !== expected);
    }
    count.addEventListener("input", updateTally);

    /* manual rows */
    const rows = $("#rows");
    rows.addEventListener("input", updateTally);
    rows.addEventListener("click", (e) => {
      if (!e.target.classList.contains("remove-row")) return;
      const r = e.target.closest(".mrow");
      if (rows.children.length > 1) r.remove(); else $$("input", r).forEach((i) => (i.value = ""));
      updateTally();
    });
    $("#addRow").addEventListener("click", () => {
      const r = rows.firstElementChild.cloneNode(true);
      $$("input", r).forEach((i) => (i.value = ""));
      rows.appendChild(r);
      r.querySelector("input").focus();
    });

    /* file drop zone + CSV preview */
    const zone = $("#dropzone"), file = $("#employeeFile"), title = $("#dzTitle"), preview = $("#filePreview");
    ["dragenter", "dragover"].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add("drag"); }));
    ["dragleave", "drop"].forEach((ev) => zone.addEventListener(ev, () => zone.classList.remove("drag")));
    zone.addEventListener("drop", (e) => {
      e.preventDefault();
      if (e.dataTransfer.files.length) { file.files = e.dataTransfer.files; file.dispatchEvent(new Event("change")); }
    });
    function parseCSVLine(line) {
      const out = []; let cur = "", q = false;
      for (let i = 0; i < line.length; i++) {
        const ch = line[i];
        if (q) { if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; } else if (ch === '"') q = false; else cur += ch; }
        else if (ch === '"') q = true; else if (ch === ",") { out.push(cur); cur = ""; } else cur += ch;
      }
      out.push(cur);
      return out.map((s) => s.trim());
    }
    file.addEventListener("change", () => {
      const f = file.files[0];
      preview.hidden = true; preview.innerHTML = ""; fileRows = 0;
      zone.classList.toggle("has-file", !!f);
      if (!f) { title.textContent = "Upload employee list (Excel/CSV)"; return updateTally(); }
      title.textContent = "📄 " + f.name;
      if (!/\.csv$/i.test(f.name)) {
        preview.hidden = false;
        preview.textContent = "Excel file ready. Rows are checked when you create the event.";
        fileRows = 0; tally.classList.remove("ok", "off"); listedEl.textContent = "✓"; return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        const lines = String(reader.result).replace(/^﻿/, "").split(/\r?\n/).filter((l) => l.trim());
        const head = lines.length ? parseCSVLine(lines[0]).map((h) => h.toLowerCase()) : [];
        const body = lines.slice(1).map(parseCSVLine);
        fileRows = body.length;
        const table = document.createElement("table");
        const show = body.slice(0, 5);
        table.innerHTML = "<thead><tr></tr></thead><tbody></tbody>";
        head.forEach((h) => { const th = document.createElement("th"); th.textContent = h; table.tHead.rows[0].appendChild(th); });
        show.forEach((r) => {
          const tr = table.tBodies[0].insertRow();
          head.forEach((_, i) => { tr.insertCell().textContent = r[i] || ""; });
        });
        const cap = document.createElement("p");
        cap.className = "small muted";
        cap.textContent = `${fileRows} employee${fileRows === 1 ? "" : "s"} found${fileRows > 5 ? " · showing the first 5" : ""}`;
        const wrap = document.createElement("div"); wrap.className = "scroll"; wrap.appendChild(table);
        preview.append(cap, wrap);
        preview.hidden = false;
        if (!count.value) count.value = fileRows;
        updateTally();
      };
      reader.readAsText(f);
    });
    updateTally();
  };

  /* ---------- Draw: shake-the-hat overlay before submitting ---------- */
  function wireDraw() {
    const form = $("#drawForm"), overlay = $("#drawOverlay");
    if (!form || !overlay) return;
    $$(".fly-name", overlay).forEach((t) => t.style.setProperty("--dx", 125 - parseFloat(t.getAttribute("x")) + "px"));
    form.addEventListener("submit", (e) => {
      if (form.dataset.go) return;
      e.preventDefault();
      overlay.hidden = false;
      const text = $(".overlay-text", overlay);
      setTimeout(() => (text.textContent = "Pairing up santas…"), 900);
      setTimeout(() => (text.textContent = "Wrapping the names… 🎁"), 1800);
      setTimeout(() => { form.dataset.go = "1"; form.submit(); }, reduceMotion ? 50 : 2600);
    });
  }

  /* ---------- Reveal: open the gift + SVG confetti burst ---------- */
  function confettiBurst(svg) {
    if (reduceMotion || !svg.animate) return;
    const colors = ["#c8102e", "#f5c542", "#2f8f5b", "#4cc9f0", "#ffffff", "#ff4d6d"];
    for (let i = 0; i < 70; i++) {
      const angle = Math.random() * Math.PI * 2, dist = 90 + Math.random() * 130;
      const tx = Math.cos(angle) * dist, ty = Math.sin(angle) * dist - 40;
      let el;
      if (i % 3 === 0) {
        el = document.createElementNS(SVG_NS, "rect");
        el.setAttribute("width", 8); el.setAttribute("height", 14); el.setAttribute("x", -4); el.setAttribute("y", -7);
      } else if (i % 3 === 1) {
        el = document.createElementNS(SVG_NS, "circle"); el.setAttribute("r", 4 + Math.random() * 3);
      } else {
        el = document.createElementNS(SVG_NS, "path");
        el.setAttribute("d", "M0 -8 L2.4 -2.4 L8 0 L2.4 2.4 L0 8 L-2.4 2.4 L-8 0 L-2.4 -2.4Z");
      }
      el.setAttribute("fill", colors[i % colors.length]);
      svg.appendChild(el);
      el.animate([
        { transform: "translate(0,0) rotate(0deg) scale(.4)", opacity: 1 },
        { transform: `translate(${tx}px, ${ty}px) rotate(${Math.random() * 540}deg) scale(1)`, opacity: 1, offset: 0.55 },
        { transform: `translate(${tx * 1.1}px, ${ty + 160}px) rotate(${Math.random() * 900}deg) scale(.8)`, opacity: 0 },
      ], { duration: 1800 + Math.random() * 900, easing: "cubic-bezier(.2,.7,.4,1)", fill: "forwards" }).onfinish = () => el.remove();
    }
  }

  function wireReveal() {
    const stage = $("#stage");
    if (!stage) return;
    const gift = $("#gift"), nameEl = $("#gifteeName"), wishBox = $("#gifteeWish");
    let busy = false;
    gift.addEventListener("click", async () => {
      if (busy || gift.classList.contains("open")) return;
      busy = true;
      gift.classList.add("opening");
      let data;
      try {
        const res = await fetch(stage.dataset.revealUrl, {
          method: "POST", credentials: "same-origin",
          headers: { "X-CSRFToken": getCookie("csrftoken") },
        });
        data = await res.json();
        if (!res.ok) throw new Error(data.error || "Something went wrong");
      } catch (err) {
        gift.classList.remove("opening"); busy = false;
        nameEl.textContent = err.message; stage.classList.add("revealed");
        return;
      }
      nameEl.textContent = data.name;
      if (data.wishlist) { wishBox.hidden = false; $("p", wishBox).textContent = data.wishlist; }
      const shopBox = $("#shopBox");
      if (shopBox && data.shop) {
        const list = $("#shopItems");
        list.innerHTML = "";
        data.shop.items.forEach((it) => {
          const li = document.createElement("li"), a = document.createElement("a");
          a.href = it.url; a.target = "_blank"; a.rel = "sponsored noopener noreferrer";
          a.textContent = "🛒 " + it.label;
          li.appendChild(a); list.appendChild(li);
        });
        $("#shopBrowse").href = data.shop.browse;
        $("#shopNote").textContent = data.shop.disclosure;
        shopBox.hidden = false;
      }
      setTimeout(() => {
        gift.classList.remove("opening");
        gift.classList.add("open");
        stage.classList.add("revealed");
        confettiBurst($("#confetti"));
        // Unlock the giftee chat now that the name is known.
        const tab = $('.tab[data-role="giftee"]');
        if (tab) { tab.disabled = false; tab.removeAttribute("title"); }
        const help = $('.chat-help[data-for="giftee"] b');
        if (help) help.textContent = data.name;
      }, reduceMotion ? 0 : 720);
    });
  }

  /* ---------- Anonymous chat (polls every few seconds) ---------- */
  function wireChat() {
    const card = $("#chatCard");
    if (!card) return;
    const log = $("#chatLog"), form = $("#chatForm"), input = $("#chatInput");
    const urls = { giftee: card.dataset.gifteeUrl, santa: card.dataset.santaUrl };
    const state = { giftee: { last: 0, msgs: [] }, santa: { last: 0, msgs: [] } };
    let role = null, timer = null;

    function bubble(m) {
      const div = document.createElement("div");
      div.className = "bubble " + (m.mine ? "mine" : "theirs");
      const who = document.createElement("small");
      who.textContent = m.mine ? "You" : role === "giftee" ? "Your giftee" : "Your Secret Santa 🎅";
      const p = document.createElement("p"); p.textContent = m.text;
      const t = document.createElement("time");
      t.textContent = new Date(m.time).toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
      div.append(who, p, t);
      return div;
    }
    function render() {
      const s = state[role];
      log.innerHTML = "";
      if (!s.msgs.length) {
        const empty = document.createElement("p");
        empty.className = "chat-empty";
        empty.textContent = role === "giftee"
          ? "Say hi! Ask about favourite colours, hobbies or sizes — they won't know it's you."
          : "No messages yet. Drop a hint about what you'd love this Christmas 🎄";
        log.appendChild(empty);
      }
      s.msgs.forEach((m) => log.appendChild(bubble(m)));
      log.scrollTop = log.scrollHeight;
    }
    async function poll(r = role) {
      if (!r) return;
      try {
        const res = await fetch(`${urls[r]}?after=${state[r].last}`, { credentials: "same-origin" });
        if (!res.ok) return;
        const data = await res.json();
        if (data.messages.length) {
          state[r].msgs.push(...data.messages);
          state[r].last = data.messages[data.messages.length - 1].id;
          if (r === role) render();
        }
      } catch (_) { /* offline for a moment; try again next tick */ }
    }
    function select(r) {
      role = r;
      $$(".tab", card).forEach((t) => t.setAttribute("aria-selected", t.dataset.role === r));
      $$(".chat-help", card).forEach((h) => (h.hidden = h.dataset.for !== r));
      form.hidden = false;
      render();
      poll();
      clearInterval(timer);
      timer = setInterval(() => { if (!document.hidden) poll(); }, 4000);
    }
    $$(".tab", card).forEach((t) => t.addEventListener("click", () => !t.disabled && select(t.dataset.role)));
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text || !role) return;
      input.value = "";
      const res = await fetch(`${urls[role]}?after=${state[role].last}`, {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCookie("csrftoken") },
        body: JSON.stringify({ text }),
      });
      if (res.ok) {
        const data = await res.json();
        state[role].msgs.push(...data.messages);
        if (data.messages.length) state[role].last = data.messages[data.messages.length - 1].id;
        render();
      } else {
        input.value = text;
      }
    });
    const first = $$(".tab", card).find((t) => !t.disabled);
    if (first) select(first.dataset.role);
    else {
      form.hidden = true;
      log.innerHTML = '<p class="chat-empty">Chat opens once names are drawn and you unwrap your gift.</p>';
    }
    // Re-check enabled tabs after a reveal unlocks the giftee chat.
    $("#gift") && $("#gift").addEventListener("click", () => setTimeout(() => { if (!role) { const t = $('.tab[data-role="giftee"]'); if (t && !t.disabled) select("giftee"); } }, 1500));
  }

  document.addEventListener("DOMContentLoaded", () => {
    makeSnow();
    wireNav();
    wireCopy();
    wireConfirm();
    wireDraw();
    wireReveal();
    wireChat();
  });
})();
