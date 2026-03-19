/**
 * Admin UI: inject "Admin Settings" button into Chainlit's top-right header area.
 * Only visible when the backend sends data-ollix-role="admin" in the welcome message.
 * On click, sends /admin to the chat which opens the AdminPanel custom element
 * in the sidebar (display="side"). Typing /admin manually still works as fallback.
 */
(function () {
  "use strict";

  var ROLE_ATTR = "data-ollix-role";
  var STORAGE_KEY = "ollix_user_role";
  var ADMIN_BTN_ID = "ollix-admin-settings-btn";

  function getRole() {
    var el = document.querySelector("[" + ROLE_ATTR + "]");
    if (el) {
      var r = el.getAttribute(ROLE_ATTR);
      if (r) sessionStorage.setItem(STORAGE_KEY, r);
      return r;
    }
    return sessionStorage.getItem(STORAGE_KEY) || "";
  }

  function triggerAdminMenu() {
    var input = document.getElementById("chat-input") || document.querySelector("textarea");
    if (!input) return false;

    var nativeSet = Object.getOwnPropertyDescriptor(
      window.HTMLTextAreaElement.prototype, "value"
    ).set;
    nativeSet.call(input, "/admin");
    input.dispatchEvent(new Event("input", { bubbles: true }));

    setTimeout(function () {
      var sendBtn = document.getElementById("chat-submit");
      if (sendBtn && !sendBtn.disabled) {
        sendBtn.click();
      }
    }, 200);
    return true;
  }

  function createAdminButton() {
    if (document.getElementById(ADMIN_BTN_ID)) return null;
    var btn = document.createElement("button");
    btn.id = ADMIN_BTN_ID;
    btn.type = "button";
    btn.className = "ollix-admin-btn";
    btn.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="margin-right:4px;vertical-align:middle"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></svg>Admin';
    btn.setAttribute("aria-label", "Open admin settings");
    btn.onclick = function (e) {
      e.preventDefault();
      e.stopPropagation();
      if (!triggerAdminMenu()) {
        console.warn("[Ollix] Could not find chat input. Try typing /admin.");
      }
    };
    return btn;
  }

  function findHeaderRightArea() {
    // Chainlit header: div with h-[60px] and justify-between
    var headerBar = document.querySelector('div[class*="h-[60px]"]')
      || document.querySelector('div[class*="justify-between"][class*="flex"][class*="items-center"]');
    if (!headerBar) return null;

    // Right side: the last flex container with gap-1 inside the header
    var rightCandidates = headerBar.querySelectorAll('div[class*="gap-1"], div[class*="gap-2"]');
    for (var i = rightCandidates.length - 1; i >= 0; i--) {
      var c = rightCandidates[i];
      if (c.getBoundingClientRect().left > headerBar.getBoundingClientRect().width / 2) {
        return c;
      }
    }
    // Fallback: just the header bar itself
    return headerBar;
  }

  function injectAdminButton() {
    if (getRole() !== "admin") return;
    if (document.getElementById(ADMIN_BTN_ID)) return;

    var target = findHeaderRightArea();
    if (!target) return;

    var btn = createAdminButton();
    if (!btn) return;

    // Insert before the first child so it appears to the left of Readme/theme/avatar
    var first = target.firstElementChild;
    if (first) {
      target.insertBefore(btn, first);
    } else {
      target.appendChild(btn);
    }
  }

  function removeAdminButton() {
    var btn = document.getElementById(ADMIN_BTN_ID);
    if (btn) btn.remove();
  }

  function poll() {
    var role = getRole();
    if (role === "admin") {
      injectAdminButton();
    } else if (role && role !== "admin") {
      removeAdminButton();
    }
  }

  function init() {
    poll();

    // Watch for DOM changes (React re-renders, role marker appearing)
    var observer = new MutationObserver(poll);
    observer.observe(document.body, { childList: true, subtree: true });

    // Periodic check as safety net
    var retry = 0;
    var id = setInterval(function () {
      poll();
      if (++retry > 30) clearInterval(id);
    }, 2000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
