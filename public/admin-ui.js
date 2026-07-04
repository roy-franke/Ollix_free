/**
 * Ollix: fixed left dock — Workspace + Admin. Custom dropdowns for class/assistant
 * so styling is fully under our control (native <select> options ignore CSS in Chrome/Edge).
 */
(function () {
  "use strict";

  var ROLE_ATTR = "data-ollix-role";
  var STORAGE_KEY = "ollix_user_role";
  var STORAGE_STUDENT_COURSES = "ollix_student_courses_json";
  var STORAGE_CURRENT_COURSE_ID = "ollix_current_course_id";
  var STORAGE_CURRENT_COURSE_TITLE = "ollix_current_course_title";
  var STORAGE_CURRENT_ASSISTANT_ID = "ollix_current_assistant_id";
  var STORAGE_CURRENT_ASSISTANT_NAME = "ollix_current_assistant_name";
  var DOCK_ID = "ollix-app-dock";
  var RAIL_ID = "ollix-sidebar-rail";
  var COURSE_WRAP_ID = "ollix-student-course-wrap";
  var CHATS_SECTION_ID = "ollix-chats-section";
  var STORAGE_RECENT_CHATS = "ollix_recent_chats_json";

  var ICON_CHAT =
    '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="flex-shrink:0;opacity:0.65"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>';

  var ICON_WORKSPACE =
    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="ollix-sidebar-nav-icon"><rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/></svg>';
  var ICON_ADMIN =
    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="ollix-sidebar-nav-icon"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></svg>';

  // -------------------------------------------------------------------------
  // Shadow DOM helpers
  // -------------------------------------------------------------------------

  function queryShadowDeep(selector) {
    function walk(node) {
      if (!node) return null;
      try {
        if (node.querySelector) {
          var hit = node.querySelector(selector);
          if (hit) return hit;
        }
      } catch (e) {
        return null;
      }
      var all = node.querySelectorAll ? node.querySelectorAll("*") : [];
      for (var i = 0; i < all.length; i++) {
        var el = all[i];
        if (el.shadowRoot) {
          var found = walk(el.shadowRoot);
          if (found) return found;
        }
      }
      return null;
    }
    return walk(document);
  }

  function queryShadowDeepAll(selector) {
    var out = [];
    function walk(root) {
      if (!root || !root.querySelectorAll) return;
      try {
        var els = root.querySelectorAll(selector);
        for (var i = 0; i < els.length; i++) out.push(els[i]);
      } catch (e) {}
      var all = root.querySelectorAll("*");
      for (var j = 0; j < all.length; j++) {
        if (all[j].shadowRoot) walk(all[j].shadowRoot);
      }
    }
    walk(document);
    return out;
  }

  // -------------------------------------------------------------------------
  // Login / session helpers
  // -------------------------------------------------------------------------

  function isLoginPage() {
    if (window.location.pathname.indexOf("/login") >= 0) return true;
    var pwdInput = document.querySelector('input[type="password"]');
    return !!pwdInput;
  }

  function clearCachedSession() {
    sessionStorage.removeItem(STORAGE_KEY);
    sessionStorage.removeItem(STORAGE_STUDENT_COURSES);
    sessionStorage.removeItem(STORAGE_CURRENT_COURSE_ID);
    sessionStorage.removeItem(STORAGE_CURRENT_COURSE_TITLE);
    sessionStorage.removeItem(STORAGE_CURRENT_ASSISTANT_ID);
    sessionStorage.removeItem(STORAGE_CURRENT_ASSISTANT_NAME);
    sessionStorage.removeItem(STORAGE_RECENT_CHATS);
  }

  // -------------------------------------------------------------------------
  // Login page — scrub raw auth error toasts ("Unauthorized: credentialsSignin")
  // -------------------------------------------------------------------------

  var SCRUB_PATTERNS = ["credentialsSignin", "Unauthorized"];

  function scrubAuthErrorToasts() {
    if (!isLoginPage()) return;
    // Walk every leaf text node; if it matches a raw error pattern, find its
    // nearest toast container (role=alert or data-sonner-toast) and hide it.
    var all = document.querySelectorAll("*");
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      if (el.children.length > 0) continue; // leaf nodes only
      var text = (el.textContent || "").trim();
      var matched = false;
      for (var p = 0; p < SCRUB_PATTERNS.length; p++) {
        if (text.indexOf(SCRUB_PATTERNS[p]) >= 0) { matched = true; break; }
      }
      if (!matched) continue;
      // Walk up to find the toast wrapper and hide it
      var node = el;
      for (var d = 0; d < 10; d++) {
        node = node.parentElement;
        if (!node || node === document.body) break;
        var role = node.getAttribute("role") || "";
        var hasSonner = node.hasAttribute("data-sonner-toast");
        var hasAlert = role === "alert" || role === "status";
        if (hasSonner || hasAlert) {
          node.style.setProperty("display", "none", "important");
          break;
        }
      }
    }
  }

  // -------------------------------------------------------------------------
  // Student mode — hide file-attach button
  // -------------------------------------------------------------------------

  function applyStudentMode() {
    document.body.classList.add("ollix-student-mode");
    // CSS covers the normal DOM; this covers any elements inside shadow roots
    var selectors = [
      'button[aria-label="Attach files"]',
      '[data-testid="attach-button"]',
      'button[title*="ttach"]',
    ];
    for (var s = 0; s < selectors.length; s++) {
      var els = queryShadowDeepAll(selectors[s]);
      for (var i = 0; i < els.length; i++) {
        els[i].style.setProperty("display", "none", "important");
      }
    }
  }

  function clearStudentMode() {
    document.body.classList.remove("ollix-student-mode");
  }

  // -------------------------------------------------------------------------
  // Recent chats helpers
  // -------------------------------------------------------------------------

  function readRecentChats() {
    // Read from DOM marker if present (sent by backend after panel refresh)
    var markers = queryShadowDeepAll("[data-ollix-recent-chats]");
    var last = markers.length ? markers[markers.length - 1] : null;
    if (last) {
      var raw = last.getAttribute("data-ollix-recent-chats");
      if (raw) {
        try {
          JSON.parse(raw);
          sessionStorage.setItem(STORAGE_RECENT_CHATS, raw);
          return JSON.parse(raw);
        } catch (e) {}
      }
    }
    var stored = sessionStorage.getItem(STORAGE_RECENT_CHATS);
    if (stored) {
      try { return JSON.parse(stored); } catch (e) {}
    }
    return null; // null = no data yet; [] = empty list
  }

  function updateChatsSection(chats) {
    var section = document.getElementById(CHATS_SECTION_ID);
    if (!section) return;

    // Signature check: skip rebuild if the data hasn't changed.
    // This prevents the clear→rebuild loop triggered by MutationObserver.
    var sig = JSON.stringify(chats);
    if (section.getAttribute("data-ollix-chats-sig") === sig) return;
    section.setAttribute("data-ollix-chats-sig", sig);

    var list = section.querySelector(".ollix-chats-list");
    if (!list) return;

    list.innerHTML = "";

    if (!chats || chats.length === 0) {
      var empty = document.createElement("p");
      empty.className = "ollix-chats-empty";
      empty.textContent = "No recent chats.";
      list.appendChild(empty);
      return;
    }

    for (var i = 0; i < chats.length; i++) {
      (function (chat) {
        var item = document.createElement("button");
        item.type = "button";
        item.className = "ollix-chat-item";
        item.title = chat.title || chat.id;
        item.innerHTML = ICON_CHAT + '<span class="ollix-chat-item-label">' + escHtml(chat.title || chat.id) + "</span>";
        item.onclick = function (e) {
          e.preventDefault();
          e.stopPropagation();
          // Navigate to a fresh session so the chat history replaces (not appends to) the current view
          sessionStorage.setItem("ollix_resume_chat_id", chat.id);
          window.location.assign("/");
        };
        list.appendChild(item);
      })(chats[i]);
    }
  }

  function escHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function cleanupForLoginPage() {
    clearCachedSession();
    clearStudentMode();

    var dock = document.getElementById(DOCK_ID);
    if (dock) dock.remove();
    document.body.classList.remove("ollix-dock-padding");

    var wrap = document.getElementById(COURSE_WRAP_ID);
    if (wrap) wrap.remove();
    var deepWrap = queryShadowDeep("#" + COURSE_WRAP_ID);
    if (deepWrap) deepWrap.remove();

    var allOllixEls = document.querySelectorAll(
      "[data-ollix-student-header], [data-ollix-header-assistant], [data-ollix-dock]"
    );
    for (var i = 0; i < allOllixEls.length; i++) allOllixEls[i].remove();

    var comboboxes = queryShadowDeepAll('button[role="combobox"]');
    for (var j = 0; j < comboboxes.length; j++) {
      var cb = comboboxes[j];
      var r = cb.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && r.top >= 0 && r.top < 165) {
        cb.style.display = "none";
      }
    }
  }

  function getRole() {
    if (isLoginPage()) {
      clearCachedSession();
      return "";
    }
    var el = document.querySelector("[" + ROLE_ATTR + "]") || queryShadowDeep("[" + ROLE_ATTR + "]");
    if (el) {
      var r = el.getAttribute(ROLE_ATTR);
      if (r) {
        sessionStorage.setItem(STORAGE_KEY, r);
        return r;
      }
    }
    return sessionStorage.getItem(STORAGE_KEY) || "";
  }

  // -------------------------------------------------------------------------
  // Chat command helpers
  // -------------------------------------------------------------------------

  function tryHideSlashBubble(cmd) {
    var root = document.querySelector("main") || document.getElementById("root") || document.body;
    var leaves = root.getElementsByTagName("*");
    for (var i = leaves.length - 1; i >= 0; i--) {
      var el = leaves[i];
      if (el.closest && el.closest("#" + DOCK_ID)) continue;
      if (el.children.length !== 0) continue;
      var t = (el.textContent || "").trim();
      if (t !== cmd) continue;
      var stop = el;
      for (var d = 0; d < 12 && stop; d++) {
        stop = stop.parentElement;
        if (!stop || stop === document.body) break;
        var c = stop.className || "";
        var s = typeof c === "string" ? c : "";
        if (/step|message|Message|chat/i.test(s)) {
          stop.style.display = "none";
          stop.setAttribute("aria-hidden", "true");
          stop.setAttribute("data-ollix-suppressed-cmd", cmd);
          return true;
        }
      }
    }
    return false;
  }

  function tryHideSlashBubblePrefix(prefix) {
    var root = document.querySelector("main") || document.getElementById("root") || document.body;
    var leaves = root.getElementsByTagName("*");
    for (var i = leaves.length - 1; i >= 0; i--) {
      var el = leaves[i];
      if (el.closest && el.closest("#" + DOCK_ID)) continue;
      if (el.children.length !== 0) continue;
      var t = (el.textContent || "").trim();
      if (t.indexOf(prefix) !== 0) continue;
      var stop = el;
      for (var d = 0; d < 12 && stop; d++) {
        stop = stop.parentElement;
        if (!stop || stop === document.body) break;
        var c = stop.className || "";
        var s = typeof c === "string" ? c : "";
        if (/step|message|Message|chat/i.test(s)) {
          stop.style.display = "none";
          stop.setAttribute("aria-hidden", "true");
          stop.setAttribute("data-ollix-suppressed-cmd", prefix);
          return true;
        }
      }
    }
    return false;
  }

  function scheduleHideSlashBubble(cmd) {
    var n = 0;
    var id = setInterval(function () {
      n++;
      if (n > 30) clearInterval(id);
      if (tryHideSlashBubble(cmd)) clearInterval(id);
    }, 90);
  }

  function scheduleHideSlashBubblePrefix(prefix) {
    var n = 0;
    var id = setInterval(function () {
      n++;
      if (n > 30) clearInterval(id);
      if (tryHideSlashBubblePrefix(prefix)) clearInterval(id);
    }, 90);
  }

  function submitChatCommand(text) {
    var input = document.getElementById("chat-input") || document.querySelector("textarea");
    if (!input) return false;
    if (text.indexOf("/course ") === 0) scheduleHideSlashBubblePrefix("/course");
    else if (text.indexOf("/pick ") === 0) scheduleHideSlashBubblePrefix("/pick");
    else if (text.indexOf("/assistant ") === 0) scheduleHideSlashBubblePrefix("/assistant");
    else if (text.indexOf("/openchat ") === 0) scheduleHideSlashBubblePrefix("/openchat");
    else if (text === "/help") scheduleHideSlashBubble("/help");
    else scheduleHideSlashBubble(text);
    var nativeSet = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value").set;
    nativeSet.call(input, text);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    setTimeout(function () {
      var sendBtn = document.getElementById("chat-submit");
      if (sendBtn && !sendBtn.disabled) sendBtn.click();
    }, 200);
    return true;
  }

  // -------------------------------------------------------------------------
  // Dock (left sidebar)
  // -------------------------------------------------------------------------

  function removeDock() {
    var d = document.getElementById(DOCK_ID);
    if (d) d.remove();
    document.body.classList.remove("ollix-dock-padding");
  }

  function makeNavButton(idSuffix, label, iconHtml, cmd) {
    var btn = document.createElement("button");
    btn.type = "button";
    btn.id = "ollix-nav-" + idSuffix;
    btn.className = "ollix-sidebar-nav-item";
    btn.setAttribute("aria-label", label);
    btn.innerHTML = iconHtml + '<span class="ollix-sidebar-nav-label">' + label + "</span>";
    btn.onclick = function (e) {
      e.preventDefault();
      e.stopPropagation();
      if (!submitChatCommand(cmd)) console.warn("[Ollix] Could not send " + cmd);
    };
    return btn;
  }

  function buildRail(role) {
    var rail = document.createElement("div");
    rail.id = RAIL_ID;
    rail.className = "ollix-sidebar-rail";
    rail.setAttribute("data-ollix-sidebar-nav", "1");
    rail.setAttribute("data-ollix-rail-role", role);

    if (role !== "student") {
      var hint = document.createElement("div");
      hint.className = "ollix-sidebar-rail-hint";
      hint.textContent = "Course tools";
      rail.appendChild(hint);
    }

    if (role === "teacher" || role === "admin") {
      rail.appendChild(makeNavButton("workspace", "Workspace", ICON_WORKSPACE, "/workspace"));
    }
    if (role === "admin") {
      rail.appendChild(makeNavButton("admin", "Admin", ICON_ADMIN, "/admin"));
    }

    // Chats section
    var chatsSection = document.createElement("div");
    chatsSection.id = CHATS_SECTION_ID;
    chatsSection.className = "ollix-chats-section";

    var chatsHint = document.createElement("div");
    chatsHint.className = "ollix-sidebar-rail-hint ollix-chats-hint";
    chatsHint.textContent = "Recent Chats";
    chatsSection.appendChild(chatsHint);

    var chatsList = document.createElement("div");
    chatsList.className = "ollix-chats-list";
    var empty = document.createElement("p");
    empty.className = "ollix-chats-empty";
    empty.textContent = "No recent chats.";
    chatsList.appendChild(empty);
    chatsSection.appendChild(chatsList);

    rail.appendChild(chatsSection);
    return rail;
  }

  function injectOllixDock() {
    if (isLoginPage()) { removeDock(); return; }
    var role = getRole();
    if (!role) { removeDock(); return; }
    if (role !== "admin" && role !== "teacher" && role !== "student") { removeDock(); return; }

    var dock = document.getElementById(DOCK_ID);
    var rail = document.getElementById(RAIL_ID);
    if (dock && rail && rail.getAttribute("data-ollix-rail-role") === role) {
      document.body.classList.add("ollix-dock-padding");
      return;
    }

    removeDock();
    dock = document.createElement("div");
    dock.id = DOCK_ID;
    dock.setAttribute("data-ollix-dock", "1");
    dock.appendChild(buildRail(role));
    document.body.appendChild(dock);
    document.body.classList.add("ollix-dock-padding");
  }

  // -------------------------------------------------------------------------
  // Custom dropdown factory
  // Native <select> option lists ignore CSS in Chrome/Edge on Windows.
  // We build our own dropdown from divs for full styling control.
  // -------------------------------------------------------------------------

  function makeCustomSelect(placeholderLabel, extraClass) {
    var wrapper = document.createElement("div");
    wrapper.className = "ollix-cs" + (extraClass ? " " + extraClass : "");

    var trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "ollix-cs-trigger";

    var trigText = document.createElement("span");
    trigText.className = "ollix-cs-trigger-text";
    trigText.textContent = placeholderLabel;
    trigger.appendChild(trigText);

    var arrow = document.createElement("span");
    arrow.className = "ollix-cs-arrow";
    arrow.setAttribute("aria-hidden", "true");
    trigger.appendChild(arrow);

    var panel = document.createElement("div");
    panel.className = "ollix-cs-panel";
    panel.style.display = "none";

    wrapper.appendChild(trigger);
    wrapper.appendChild(panel);

    var _value = "";
    var _items = [];
    var _handlers = [];

    function _isOpen() { return panel.style.display !== "none"; }

    function _close() {
      panel.style.display = "none";
      wrapper.removeAttribute("data-ollix-open");
    }

    function _open() {
      panel.style.display = "block";
      wrapper.setAttribute("data-ollix-open", "1");
    }

    trigger.addEventListener("click", function (e) {
      e.stopPropagation();
      if (_isOpen()) _close(); else _open();
    });

    // Close when clicking outside this dropdown
    document.addEventListener("click", function (e) {
      if (!wrapper.contains(e.target)) _close();
    }, true);

    function _updateTrigger(overrideLabel) {
      if (overrideLabel !== undefined) {
        trigText.textContent = overrideLabel || placeholderLabel;
        return;
      }
      var match = null;
      for (var i = 0; i < _items.length; i++) {
        if (_items[i].value === _value) { match = _items[i]; break; }
      }
      trigText.textContent = (match && !match.placeholder) ? match.label : placeholderLabel;
    }

    function _refreshHighlights() {
      var opts = panel.querySelectorAll(".ollix-cs-opt");
      for (var i = 0; i < opts.length; i++) {
        var o = opts[i];
        if (o.getAttribute("data-val") === _value) {
          o.classList.add("ollix-cs-opt-active");
        } else {
          o.classList.remove("ollix-cs-opt-active");
        }
      }
    }

    function populate(items) {
      _items = items || [];
      panel.innerHTML = "";
      for (var i = 0; i < _items.length; i++) {
        (function (item) {
          var opt = document.createElement("div");
          opt.className = "ollix-cs-opt";
          if (item.placeholder) opt.classList.add("ollix-cs-opt-placeholder");
          if (item.disabled)    opt.classList.add("ollix-cs-opt-disabled");
          if (item.value === _value && !item.placeholder) opt.classList.add("ollix-cs-opt-active");
          opt.setAttribute("data-val", item.value != null ? String(item.value) : "");
          opt.textContent = item.label;
          if (!item.disabled && !item.placeholder) {
            opt.addEventListener("click", function (e) {
              e.stopPropagation();
              _value = String(item.value);
              _updateTrigger(item.label);
              _refreshHighlights();
              _close();
              for (var h = 0; h < _handlers.length; h++) _handlers[h](_value);
            });
          }
          panel.appendChild(opt);
        })(_items[i]);
      }
      _updateTrigger();
    }

    function getValue() { return _value; }

    function setValue(val, label) {
      _value = val != null ? String(val) : "";
      _updateTrigger(label);
      _refreshHighlights();
    }

    function onChange(handler) { _handlers.push(handler); }

    var _loadingTimer = null;

    function setLoading(on) {
      if (_loadingTimer) { clearTimeout(_loadingTimer); _loadingTimer = null; }
      trigger.disabled = on;
      if (on) {
        wrapper.setAttribute("data-ollix-loading", "1");
        trigText.textContent = "Loading\u2026";
        // Safety fallback: clear loading after 8 s so UI never gets stuck
        _loadingTimer = setTimeout(function () { setLoading(false); }, 8000);
      } else {
        wrapper.removeAttribute("data-ollix-loading");
        trigger.disabled = false;
        _updateTrigger();
      }
    }

    // Clear loading automatically whenever populate() re-renders the list
    var _origPopulate = populate;
    populate = function (items) {
      if (_loadingTimer) { clearTimeout(_loadingTimer); _loadingTimer = null; }
      wrapper.removeAttribute("data-ollix-loading");
      trigger.disabled = false;
      _origPopulate(items);
    };

    return {
      el: wrapper,
      populate: populate,
      getValue: getValue,
      setValue: setValue,
      onChange: onChange,
      setLoading: setLoading,
    };
  }

  // -------------------------------------------------------------------------
  // Course wrap helpers
  // -------------------------------------------------------------------------

  function findCourseWrap() {
    var byId = document.getElementById(COURSE_WRAP_ID);
    if (byId) return byId;
    return queryShadowDeep("#" + COURSE_WRAP_ID);
  }

  function cleanupStudentHeaderUi() {
    var wrap = findCourseWrap();
    if (wrap) wrap.remove();
    if (!isLoginPage()) {
      var hidden = queryShadowDeepAll(".ollix-hide-chainlit-profile");
      for (var h = 0; h < hidden.length; h++) hidden[h].classList.remove("ollix-hide-chainlit-profile");
    }
  }

  function readStudentCoursesJson() {
    var el =
      document.querySelector("[data-ollix-chat-contexts]") ||
      queryShadowDeep("[data-ollix-chat-contexts]") ||
      document.querySelector("[data-ollix-student-courses]") ||
      queryShadowDeep("[data-ollix-student-courses]");
    var raw = el
      ? el.getAttribute("data-ollix-chat-contexts") || el.getAttribute("data-ollix-student-courses")
      : null;
    if (raw) {
      try {
        JSON.parse(raw);
        sessionStorage.setItem(STORAGE_STUDENT_COURSES, raw);
        return raw;
      } catch (e1) {}
    }
    return sessionStorage.getItem(STORAGE_STUDENT_COURSES);
  }

  function parseStudentContexts() {
    var raw = readStudentCoursesJson();
    if (!raw) return [];
    try {
      var list = JSON.parse(raw);
      if (!Array.isArray(list)) return [];
      for (var i = 0; i < list.length; i++) {
        if (list[i] && !list[i].assistants) list[i].assistants = [];
      }
      return list;
    } catch (e) {
      return [];
    }
  }

  function mergeAssistantMarkersIntoContexts(contexts) {
    var out = [];
    for (var i = 0; i < contexts.length; i++) {
      var c = contexts[i];
      out.push({ id: c.id, title: c.title, assistants: (c.assistants || []).slice() });
    }
    var markers = queryShadowDeepAll("[data-ollix-student-assistants]");
    for (var j = 0; j < markers.length; j++) {
      var m = markers[j];
      var cid = m.getAttribute("data-ollix-assistants-course-id");
      var raw = m.getAttribute("data-ollix-student-assistants");
      if (!cid || !raw) continue;
      try {
        var parsed = JSON.parse(raw);
        if (!Array.isArray(parsed)) continue;
        for (var k = 0; k < out.length; k++) {
          if (out[k].id === cid) { out[k].assistants = parsed; break; }
        }
      } catch (e2) {}
    }
    return out;
  }

  function readCurrentCourseFromMarkers() {
    var markers = queryShadowDeepAll("[data-ollix-current-course-id]");
    var last = markers.length ? markers[markers.length - 1] : null;
    if (last) {
      var id = last.getAttribute("data-ollix-current-course-id") || "";
      var title = last.getAttribute("data-ollix-current-course-title") || "";
      if (id) {
        sessionStorage.setItem(STORAGE_CURRENT_COURSE_ID, id);
        sessionStorage.setItem(STORAGE_CURRENT_COURSE_TITLE, title);
      }
      return { id: id, title: title };
    }
    return {
      id: sessionStorage.getItem(STORAGE_CURRENT_COURSE_ID) || "",
      title: sessionStorage.getItem(STORAGE_CURRENT_COURSE_TITLE) || "",
    };
  }

  function readCurrentAssistantFromMarkers() {
    var markers = queryShadowDeepAll("[data-ollix-current-assistant-id]");
    var last = markers.length ? markers[markers.length - 1] : null;
    if (last) {
      var id = last.getAttribute("data-ollix-current-assistant-id") || "";
      var name = last.getAttribute("data-ollix-current-assistant-name") || "";
      if (id) {
        sessionStorage.setItem(STORAGE_CURRENT_ASSISTANT_ID, id);
        sessionStorage.setItem(STORAGE_CURRENT_ASSISTANT_NAME, name);
      }
      return { id: id, name: name };
    }
    return {
      id: sessionStorage.getItem(STORAGE_CURRENT_ASSISTANT_ID) || "",
      name: sessionStorage.getItem(STORAGE_CURRENT_ASSISTANT_NAME) || "",
    };
  }

  // -------------------------------------------------------------------------
  // Header slot detection (unchanged logic)
  // -------------------------------------------------------------------------

  function headerRegionTopMax() { return 165; }

  function isInHeaderBand(el) {
    var r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.top >= 0 && r.top < headerRegionTopMax();
  }

  function findHeaderComboboxButton() {
    var all = queryShadowDeepAll('button[role="combobox"]');
    var candidates = [];
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      if (el.closest && el.closest("#" + DOCK_ID)) continue;
      if (isInHeaderBand(el)) candidates.push(el);
    }
    candidates.sort(function (a, b) {
      return a.getBoundingClientRect().left - b.getBoundingClientRect().left;
    });
    return candidates[0] || null;
  }

  function findHeaderControlByNeedle(needleLower) {
    var all = queryShadowDeepAll("a, button, [role='button']");
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      if (el.closest && el.closest("#" + DOCK_ID)) continue;
      if (el.closest && el.closest("#" + COURSE_WRAP_ID)) continue;
      if (!isInHeaderBand(el)) continue;
      var lbl = ((el.getAttribute("aria-label") || "") + " " + (el.textContent || "")).toLowerCase().replace(/\s+/g, " ");
      if (lbl.indexOf(needleLower) >= 0) return el;
    }
    return null;
  }

  function findLeftHeaderInsertSlot() {
    var newChat =
      findHeaderControlByNeedle("new chat") ||
      findHeaderControlByNeedle("new thread") ||
      findHeaderControlByNeedle("nouveau");
    if (newChat && newChat.parentNode) {
      return { parent: newChat.parentNode, before: newChat.nextSibling };
    }
    var all = queryShadowDeepAll("a, button, [role='button']");
    var cands = [];
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      if (el.closest && el.closest("#" + DOCK_ID)) continue;
      if (el.closest && el.closest("#" + COURSE_WRAP_ID)) continue;
      if (!isInHeaderBand(el)) continue;
      var r = el.getBoundingClientRect();
      if (r.width < 8 || r.width > 260) continue;
      cands.push({ el: el, left: r.left });
    }
    cands.sort(function (a, b) { return a.left - b.left; });
    if (cands.length && cands[0].el.parentNode) {
      var L = cands[0].el;
      return { parent: L.parentNode, before: L.nextSibling };
    }
    return null;
  }

  function findBannerLikeContainer() {
    var all = queryShadowDeepAll('[role="banner"], header, [data-slot="header"]');
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      if (el.closest && el.closest("#" + DOCK_ID)) continue;
      var r = el.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && r.top >= 0 && r.top < 220) return el;
    }
    return null;
  }

  function resolveCourseInsertSlot() {
    var profileCombobox = findHeaderComboboxButton();
    var leftSlot = findLeftHeaderInsertSlot();
    if (leftSlot && leftSlot.parent) {
      return { profileCombobox: profileCombobox, headerSlot: leftSlot, useBodyFallback: false };
    }
    var readme = findHeaderControlByNeedle("readme");
    if (readme && readme.parentNode) {
      return { profileCombobox: profileCombobox, headerSlot: { parent: readme.parentNode, before: readme }, useBodyFallback: false };
    }
    var ban = findBannerLikeContainer();
    if (ban) {
      return { profileCombobox: profileCombobox, headerSlot: { parent: ban, before: ban.firstElementChild }, useBodyFallback: false };
    }
    return { profileCombobox: profileCombobox, headerSlot: null, useBodyFallback: true };
  }

  // -------------------------------------------------------------------------
  // Course wrap: build / reuse, using custom dropdowns
  // -------------------------------------------------------------------------

  function attachCourseWrapInteractionGuard(wrap) {
    if (!wrap || wrap._ollixInteractionGuard) return;
    wrap._ollixInteractionGuard = true;
    wrap.addEventListener("pointerdown", function () {
      wrap.setAttribute("data-ollix-header-selecting", "1");
    }, true);
    wrap.addEventListener("pointerup", function () {
      setTimeout(function () { wrap.removeAttribute("data-ollix-header-selecting"); }, 750);
    }, true);
  }

  function courseWrapPlacementOk(wrap, headerSlot, useBodyFallback) {
    if (!wrap || !wrap.parentNode) return false;
    if (useBodyFallback) {
      return wrap.parentNode === document.body && wrap.classList.contains("ollix-student-course-fallback");
    }
    if (headerSlot && headerSlot.parent) {
      if (wrap.parentNode !== headerSlot.parent) return false;
      var ref = headerSlot.before || null;
      if (ref) return wrap.nextSibling === ref;
      return wrap === headerSlot.parent.lastElementChild;
    }
    return false;
  }

  function ensureAssistantSubCustomSelect(wrap) {
    // Return existing or create new assistant custom select
    if (wrap._ollixAsstCs) return wrap._ollixAsstCs;
    var asstCs = makeCustomSelect("Which assistant?", "ollix-cs-assistant");
    asstCs.el.setAttribute("data-ollix-assistant-sub", "1");
    asstCs.el.style.display = "none";
    wrap.appendChild(asstCs.el);
    wrap._ollixAsstCs = asstCs;
    return asstCs;
  }

  function ensureCourseWrap(headerSlot, useBodyFallback) {
    var wrap = findCourseWrap();
    if (!wrap) {
      wrap = document.createElement("div");
      wrap.id = COURSE_WRAP_ID;
      wrap.className = "ollix-student-course-wrap ollix-student-assistant-wrap";
      wrap.setAttribute("data-ollix-student-header", "1");
      wrap.setAttribute("data-ollix-header-assistant", "1");

      var classCs = makeCustomSelect("Select class", "ollix-cs-class");
      classCs.el.setAttribute("data-ollix-class-select", "1");
      wrap.appendChild(classCs.el);
      wrap._ollixClassCs = classCs;

      ensureAssistantSubCustomSelect(wrap);
    } else {
      wrap.classList.add("ollix-student-assistant-wrap");
      wrap.setAttribute("data-ollix-header-assistant", "1");
      if (!wrap._ollixClassCs) {
        var classCs2 = makeCustomSelect("Select class", "ollix-cs-class");
        classCs2.el.setAttribute("data-ollix-class-select", "1");
        wrap.insertBefore(classCs2.el, wrap.firstChild);
        wrap._ollixClassCs = classCs2;
      }
      ensureAssistantSubCustomSelect(wrap);
    }

    attachCourseWrapInteractionGuard(wrap);

    if (courseWrapPlacementOk(wrap, headerSlot, useBodyFallback)) {
      if (useBodyFallback) wrap.classList.add("ollix-student-course-fallback");
      else wrap.classList.remove("ollix-student-course-fallback");
      return { wrap: wrap };
    }

    if (headerSlot && headerSlot.parent) {
      wrap.classList.remove("ollix-student-course-fallback");
      var p = headerSlot.parent;
      var ref = headerSlot.before || null;
      if (ref) p.insertBefore(wrap, ref);
      else p.appendChild(wrap);
    } else if (useBodyFallback) {
      wrap.classList.add("ollix-student-course-fallback");
      document.body.appendChild(wrap);
    }
    return { wrap: wrap };
  }

  // -------------------------------------------------------------------------
  // Populate custom dropdowns
  // -------------------------------------------------------------------------

  function populateAssistantOptions(asstCs, assistants, curAssistantId) {
    if (!asstCs) return;
    var items = [{ value: "", label: "Which assistant?", placeholder: true }];
    for (var i = 0; i < assistants.length; i++) {
      var a = assistants[i];
      if (!a || !a.id) continue;
      items.push({ value: a.id, label: a.name || a.id });
    }
    asstCs.populate(items);
    if (curAssistantId) asstCs.setValue(curAssistantId);
  }

  function bindClassAssistantHandlers(wrap, getContextsFn) {
    var classCs = wrap._ollixClassCs;
    var asstCs  = wrap._ollixAsstCs;
    if (!classCs || !asstCs) return;

    if (!classCs._ollixBound) {
      classCs._ollixBound = true;
      classCs.onChange(function (v) {
        if (!v) return;
        var contexts = getContextsFn();
        var ctx = null;
        for (var i = 0; i < contexts.length; i++) {
          if (contexts[i].id === v) { ctx = contexts[i]; break; }
        }
        var asst = ctx && ctx.assistants ? ctx.assistants : [];
        var label = classCs.el.querySelector(".ollix-cs-trigger-text").textContent || "";
        sessionStorage.setItem(STORAGE_CURRENT_COURSE_ID, v);
        sessionStorage.setItem(STORAGE_CURRENT_COURSE_TITLE, label);
        if (asst.length === 0) {
          asstCs.el.style.display = "none";
          classCs.setLoading(true);
          submitChatCommand("/course " + v);
          return;
        }
        if (asst.length === 1) {
          asstCs.el.style.display = "none";
          classCs.setLoading(true);
          submitChatCommand("/pick " + v + " " + asst[0].id);
          return;
        }
        asstCs.el.style.display = "inline-flex";
        populateAssistantOptions(asstCs, asst, "");
      });
    }

    if (!asstCs._ollixBound) {
      asstCs._ollixBound = true;
      asstCs.onChange(function (a) {
        var c = classCs.getValue();
        if (!a || !c) return;
        asstCs.setLoading(true);
        submitChatCommand("/pick " + c + " " + a);
      });
    }
  }

  function populateStudentHeaderSelectors(wrap, contexts, curCourseId, curAssistantId) {
    if (!wrap) return;
    var classCs = wrap._ollixClassCs;
    var asstCs  = ensureAssistantSubCustomSelect(wrap);
    if (!classCs) return;

    var nextSig = JSON.stringify(contexts) + "|" + curCourseId + "|" + curAssistantId;
    if (wrap.getAttribute("data-ollix-header-sig") === nextSig) return;
    wrap.setAttribute("data-ollix-header-sig", nextSig);

    var items = [];
    if (!contexts.length) {
      items.push({ value: "", label: "No classes available", placeholder: true, disabled: true });
      classCs.populate(items);
      asstCs.el.style.display = "none";
      return;
    }

    items.push({ value: "", label: "Select class", placeholder: true });
    for (var i = 0; i < contexts.length; i++) {
      var c = contexts[i];
      if (!c || !c.id) continue;
      items.push({ value: c.id, label: c.title || c.id });
    }
    classCs.populate(items);
    if (curCourseId) classCs.setValue(curCourseId);

    var ctxSel = null;
    for (var j = 0; j < contexts.length; j++) {
      if (contexts[j].id === curCourseId) { ctxSel = contexts[j]; break; }
    }
    var nAsst = ctxSel && ctxSel.assistants ? ctxSel.assistants.length : 0;
    if (nAsst > 1) {
      asstCs.el.style.display = "inline-flex";
      populateAssistantOptions(asstCs, ctxSel.assistants, curAssistantId);
    } else {
      asstCs.el.style.display = "none";
    }
  }

  // -------------------------------------------------------------------------
  // Main injection entry point
  // -------------------------------------------------------------------------

  function injectStudentCourseSelector() {
    if (isLoginPage()) { cleanupStudentHeaderUi(); return; }
    var role = getRole();
    if (role !== "student" && role !== "teacher" && role !== "admin") {
      cleanupStudentHeaderUi();
      return;
    }

    var active = document.activeElement;
    var existingWrap = findCourseWrap();
    if (existingWrap && existingWrap.getAttribute("data-ollix-header-selecting")) return;
    if (existingWrap && active && existingWrap.contains(active)) return;

    var contexts = mergeAssistantMarkersIntoContexts(parseStudentContexts());
    var curCourse = readCurrentCourseFromMarkers();
    var curAsst   = readCurrentAssistantFromMarkers();
    var slot = resolveCourseInsertSlot();

    if (slot.profileCombobox) slot.profileCombobox.classList.add("ollix-hide-chainlit-profile");

    var ensured = ensureCourseWrap(slot.headerSlot, slot.useBodyFallback);
    populateStudentHeaderSelectors(ensured.wrap, contexts, curCourse.id, curAsst.id);
    bindClassAssistantHandlers(ensured.wrap, function () {
      return mergeAssistantMarkersIntoContexts(parseStudentContexts());
    });
  }

  // -------------------------------------------------------------------------
  // Scheduling / MutationObserver
  // -------------------------------------------------------------------------

  var debounceId = null;
  var _lastChatsJson = null;

  function scheduleInject() {
    if (debounceId) return;
    debounceId = setTimeout(function () {
      debounceId = null;
      if (isLoginPage()) { cleanupForLoginPage(); scrubAuthErrorToasts(); return; }
      var currentRole = getRole();
      if (currentRole === "student") {
        applyStudentMode();
      } else {
        clearStudentMode();
      }
      injectOllixDock();
      injectStudentCourseSelector();
      interceptReadmeButton();
      // Update the Chats section — readRecentChats() scans the DOM for new markers.
      // updateChatsSection() has its own signature guard so it only touches the DOM
      // when the data actually changes, breaking the MutationObserver feedback loop.
      var chats = readRecentChats();
      if (chats !== null) {
        var json = JSON.stringify(chats);
        if (json !== _lastChatsJson) {
          _lastChatsJson = json;
          updateChatsSection(chats);
        }
      }
    }, 320);
  }

  // -------------------------------------------------------------------------
  // Auto-resume a chat after fresh-page navigation
  // -------------------------------------------------------------------------

  function checkAndResume() {
    var chatId = sessionStorage.getItem("ollix_resume_chat_id");
    if (!chatId) return;
    sessionStorage.removeItem("ollix_resume_chat_id");

    // Wait until the chat textarea is ready and the session is authenticated,
    // then submit /openchat exactly once. Retry for up to 30 s.
    var attempts = 0;
    var submitted = false;
    var id = setInterval(function () {
      if (submitted) { clearInterval(id); return; }
      attempts++;
      if (attempts > 60) { clearInterval(id); return; }
      var role = getRole();
      if (!role) return;
      var input = document.getElementById("chat-input") || document.querySelector("textarea");
      if (!input) return;
      // Textarea exists and session is live — submit once, then stop polling
      submitted = true;
      clearInterval(id);
      setTimeout(function () {
        submitChatCommand("/openchat " + chatId);
      }, 400);
    }, 500);
  }

  function interceptReadmeButton() {
    var role = getRole();
    if (!role || isLoginPage()) return;
    var all = queryShadowDeepAll("button, a[role='button'], [role='button']");
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      if (el._ollixReadmeHooked) continue;
      var label = (el.getAttribute("aria-label") || el.textContent || "").trim().toLowerCase();
      if (label === "readme") {
        el._ollixReadmeHooked = true;
        el.addEventListener("click", function (e) {
          e.preventDefault();
          e.stopImmediatePropagation();
          submitChatCommand("/help");
        }, true);
      }
    }
  }

  function init() {
    checkAndResume();
    scheduleInject();
    var observer = new MutationObserver(scheduleInject);
    observer.observe(document.body, { childList: true, subtree: true });
    setInterval(function () {
      if (isLoginPage()) { cleanupForLoginPage(); return; }
      injectOllixDock();
    }, 5000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
