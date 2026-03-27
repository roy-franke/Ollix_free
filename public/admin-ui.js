/**
 * Ollix: fixed left dock — Workspace + Admin (Chainlit chat often uses Shadow DOM;
 * role marker must be found with a deep tree walk). Opens /workspace and /admin.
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

  var ICON_WORKSPACE =
    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="ollix-sidebar-nav-icon"><rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/></svg>';
  var ICON_ADMIN =
    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="ollix-sidebar-nav-icon"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></svg>';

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
  }

  function cleanupForLoginPage() {
    clearCachedSession();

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

    var hint = document.createElement("div");
    hint.className = "ollix-sidebar-rail-hint";
    hint.textContent = "Course tools";
    rail.appendChild(hint);

    if (role === "teacher" || role === "admin") {
      rail.appendChild(makeNavButton("workspace", "Workspace", ICON_WORKSPACE, "/workspace"));
    }
    if (role === "admin") {
      rail.appendChild(makeNavButton("admin", "Admin", ICON_ADMIN, "/admin"));
    }
    return rail;
  }

  function injectOllixDock() {
    if (isLoginPage()) {
      removeDock();
      return;
    }
    var role = getRole();
    if (!role || role === "student") {
      removeDock();
      return;
    }
    if (role !== "admin" && role !== "teacher") {
      removeDock();
      return;
    }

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
          if (out[k].id === cid) {
            out[k].assistants = parsed;
            break;
          }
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

  function headerRegionTopMax() {
    return 165;
  }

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

  /** Match visible header controls by visible label (Chainlit often has no chat profile / no <header> when only one profile). */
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

  /**
   * Far left of the chat chrome: insert after "New Chat" (notebook icon), else after the leftmost small header control.
   * referenceNode = insertBefore(wrap, ref) → wrap sits immediately before ref (i.e. after previous sibling).
   */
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
    cands.sort(function (a, b) {
      return a.left - b.left;
    });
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

  /**
   * Left-align next to New Chat; hide Chainlit chat profile combobox when present.
   * Fallbacks: Readme row → start of banner → fixed bar (top-left).
   */
  function resolveCourseInsertSlot() {
    var profileCombobox = findHeaderComboboxButton();
    var leftSlot = findLeftHeaderInsertSlot();
    if (leftSlot && leftSlot.parent) {
      return {
        profileCombobox: profileCombobox,
        headerSlot: leftSlot,
        useBodyFallback: false,
      };
    }

    var readme = findHeaderControlByNeedle("readme");
    if (readme && readme.parentNode) {
      return {
        profileCombobox: profileCombobox,
        headerSlot: { parent: readme.parentNode, before: readme },
        useBodyFallback: false,
      };
    }

    var ban = findBannerLikeContainer();
    if (ban) {
      return {
        profileCombobox: profileCombobox,
        headerSlot: { parent: ban, before: ban.firstElementChild },
        useBodyFallback: false,
      };
    }

    return { profileCombobox: profileCombobox, headerSlot: null, useBodyFallback: true };
  }

  function attachCourseWrapInteractionGuard(wrap) {
    if (!wrap || wrap._ollixInteractionGuard) return;
    wrap._ollixInteractionGuard = true;
    wrap.addEventListener(
      "pointerdown",
      function () {
        wrap.setAttribute("data-ollix-header-selecting", "1");
      },
      true
    );
    wrap.addEventListener(
      "pointerup",
      function () {
        setTimeout(function () {
          wrap.removeAttribute("data-ollix-header-selecting");
        }, 750);
      },
      true
    );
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

  function ensureCourseWrap(headerSlot, useBodyFallback) {
    var wrap = findCourseWrap();
    if (!wrap) {
      wrap = document.createElement("div");
      wrap.id = COURSE_WRAP_ID;
      wrap.className = "ollix-student-course-wrap ollix-student-assistant-wrap";
      wrap.setAttribute("data-ollix-student-header", "1");
      wrap.setAttribute("data-ollix-header-assistant", "1");
      var sel = document.createElement("select");
      sel.setAttribute("data-ollix-class-select", "1");
      sel.className = "ollix-student-course-select ollix-student-assistant-select ollix-header-class-select";
      sel.setAttribute("aria-label", "Class");
      wrap.appendChild(sel);
      ensureAssistantSubSelect(wrap);
    } else {
      wrap.classList.add("ollix-student-assistant-wrap");
      wrap.setAttribute("data-ollix-header-assistant", "1");
      var primary = wrap.querySelector("select:not([data-ollix-assistant-sub])");
      if (primary && !primary.getAttribute("data-ollix-class-select")) {
        primary.setAttribute("data-ollix-class-select", "1");
        primary.classList.add("ollix-header-class-select");
        primary.setAttribute("aria-label", "Class");
      }
      ensureAssistantSubSelect(wrap);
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

  function ensureAssistantSubSelect(wrap) {
    var sub = wrap.querySelector("select[data-ollix-assistant-sub]");
    if (!sub) {
      sub = document.createElement("select");
      sub.setAttribute("data-ollix-assistant-sub", "1");
      sub.className = "ollix-student-course-select ollix-student-assistant-select ollix-header-assistant-only";
      sub.setAttribute("aria-label", "Assistant");
      sub.style.display = "none";
      wrap.appendChild(sub);
    }
    return sub;
  }

  function populateAssistantOptions(asstSel, assistants, curAssistantId) {
    if (!asstSel) return;
    asstSel.innerHTML = "";
    var ph = document.createElement("option");
    ph.value = "";
    ph.textContent = "Which assistant?";
    if (!curAssistantId) ph.selected = true;
    asstSel.appendChild(ph);
    for (var i = 0; i < assistants.length; i++) {
      var a = assistants[i];
      if (!a || !a.id) continue;
      var o = document.createElement("option");
      o.value = a.id;
      o.textContent = a.name || a.id;
      if (a.id === curAssistantId) o.selected = true;
      asstSel.appendChild(o);
    }
  }

  function bindClassAssistantHandlers(wrap, getContextsFn) {
    var classSel = wrap.querySelector("select[data-ollix-class-select]");
    var asstSel = wrap.querySelector("select[data-ollix-assistant-sub]");
    if (!classSel || !asstSel) return;
    if (!classSel._ollixClassBound) {
      classSel._ollixClassBound = true;
      classSel.addEventListener("change", function () {
        var v = classSel.value;
        if (!v) return;
        var contexts = getContextsFn();
        var ctx = null;
        for (var i = 0; i < contexts.length; i++) {
          if (contexts[i].id === v) ctx = contexts[i];
        }
        var asst = ctx && ctx.assistants ? ctx.assistants : [];
        var opt = classSel.options[classSel.selectedIndex];
        var label = opt ? opt.textContent : "";
        sessionStorage.setItem(STORAGE_CURRENT_COURSE_ID, v);
        sessionStorage.setItem(STORAGE_CURRENT_COURSE_TITLE, label);
        if (asst.length === 0) {
          asstSel.style.display = "none";
          submitChatCommand("/course " + v);
          return;
        }
        if (asst.length === 1) {
          asstSel.style.display = "none";
          submitChatCommand("/pick " + v + " " + asst[0].id);
          return;
        }
        asstSel.style.display = "inline-flex";
        populateAssistantOptions(asstSel, asst, "");
      });
    }
    if (!asstSel._ollixAsstBound) {
      asstSel._ollixAsstBound = true;
      asstSel.addEventListener("change", function () {
        var a = asstSel.value;
        var c = classSel.value;
        if (!a || !c) return;
        submitChatCommand("/pick " + c + " " + a);
      });
    }
  }

  function populateStudentHeaderSelectors(wrap, contexts, curCourseId, curAssistantId) {
    if (!wrap) return;
    var classSel = wrap.querySelector("select[data-ollix-class-select]");
    var asstSel = ensureAssistantSubSelect(wrap);
    if (!classSel) return;

    var nextSig = JSON.stringify(contexts) + "|" + curCourseId + "|" + curAssistantId;
    if (wrap.getAttribute("data-ollix-header-sig") === nextSig) return;
    wrap.setAttribute("data-ollix-header-sig", nextSig);

    classSel.innerHTML = "";
    if (!contexts.length) {
      var o0 = document.createElement("option");
      o0.value = "";
      o0.textContent = "No classes available";
      o0.disabled = true;
      o0.selected = true;
      classSel.appendChild(o0);
      asstSel.style.display = "none";
      asstSel.innerHTML = "";
      return;
    }
    var phc = document.createElement("option");
    phc.value = "";
    phc.textContent = "Select class";
    if (!curCourseId) phc.selected = true;
    classSel.appendChild(phc);
    for (var i = 0; i < contexts.length; i++) {
      var c = contexts[i];
      if (!c || !c.id) continue;
      var o = document.createElement("option");
      o.value = c.id;
      o.textContent = c.title || c.id;
      if (c.id === curCourseId) o.selected = true;
      classSel.appendChild(o);
    }

    var ctxSel = null;
    for (var j = 0; j < contexts.length; j++) {
      if (contexts[j].id === curCourseId) ctxSel = contexts[j];
    }
    var nAsst = ctxSel && ctxSel.assistants ? ctxSel.assistants.length : 0;
    if (nAsst > 1) {
      asstSel.style.display = "inline-flex";
      populateAssistantOptions(asstSel, ctxSel.assistants, curAssistantId);
    } else {
      asstSel.style.display = "none";
      asstSel.innerHTML = "";
    }
  }

  function injectStudentCourseSelector() {
    if (isLoginPage()) {
      cleanupStudentHeaderUi();
      return;
    }
    var role = getRole();
    if (role !== "student" && role !== "teacher" && role !== "admin") {
      cleanupStudentHeaderUi();
      return;
    }

    var active = document.activeElement;
    var existingWrap = findCourseWrap();
    if (existingWrap && existingWrap.getAttribute("data-ollix-header-selecting")) {
      return;
    }
    if (existingWrap && active && existingWrap.contains(active)) {
      return;
    }

    var contexts = mergeAssistantMarkersIntoContexts(parseStudentContexts());
    var curCourse = readCurrentCourseFromMarkers();
    var curAsst = readCurrentAssistantFromMarkers();
    var slot = resolveCourseInsertSlot();

    if (slot.profileCombobox) slot.profileCombobox.classList.add("ollix-hide-chainlit-profile");

    var ensured = ensureCourseWrap(slot.headerSlot, slot.useBodyFallback);
    populateStudentHeaderSelectors(ensured.wrap, contexts, curCourse.id, curAsst.id);
    bindClassAssistantHandlers(ensured.wrap, function () {
      return mergeAssistantMarkersIntoContexts(parseStudentContexts());
    });
  }

  var debounceId = null;
  function scheduleInject() {
    if (debounceId) return;
    debounceId = setTimeout(function () {
      debounceId = null;
      if (isLoginPage()) {
        cleanupForLoginPage();
        return;
      }
      injectOllixDock();
      injectStudentCourseSelector();
    }, 320);
  }

  function init() {
    scheduleInject();
    var observer = new MutationObserver(scheduleInject);
    observer.observe(document.body, { childList: true, subtree: true });
    setInterval(function () {
      if (isLoginPage()) {
        cleanupForLoginPage();
        return;
      }
      injectOllixDock();
    }, 5000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
