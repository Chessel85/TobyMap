// The menu bar, built from the command registry (AD-3), following the ARIA
// menubar pattern with real focus on each item.
// On the bar: Left and Right move, Enter, Space or Down open a menu.
// In a menu: Up and Down move, Enter or Space choose, Left and Right switch
// menus, Escape goes back to the bar. On the bar, Escape goes back to the map.
// Tab leaves the menu bar for the next region, so Escape is never needed (ACC-7).

export class MenuBar {
  constructor(element, menus, onCommand, onTab, onEscape) {
    this.el = element;
    this.onCommand = onCommand;
    this.onTab = onTab;
    this.onEscape = onEscape;
    this.build(menus);
  }

  // Built again when a key changes, so the keys shown are right.
  build(menus) {
    this.el.textContent = "";
    this.tops = [];
    this.popups = [];
    menus.forEach((menu, mi) => {
      const top = document.createElement("button");
      top.type = "button";
      top.className = "menubar-item";
      top.setAttribute("role", "menuitem");
      top.setAttribute("aria-haspopup", "menu");
      top.setAttribute("aria-expanded", "false");
      top.tabIndex = mi === 0 ? 0 : -1;
      top.textContent = menu.label;
      const popup = document.createElement("ul");
      popup.className = "menu";
      popup.setAttribute("role", "menu");
      popup.setAttribute("aria-label", menu.label);
      popup.hidden = true;
      menu.items.forEach((item) => {
        if (item.section) {   // a line between two sections of the menu
          const line = document.createElement("li");
          line.setAttribute("role", "separator");
          line.className = "menu-separator";
          popup.appendChild(line);
        }
        const li = document.createElement("li");
        li.setAttribute("role", item.toggle ? "menuitemcheckbox" : "menuitem");
        if (item.toggle) li.setAttribute("aria-checked", "false");
        li.tabIndex = -1;
        li.dataset.command = item.name;
        const label = document.createElement("span");
        label.textContent = item.label;
        li.appendChild(label);
        if (item.key) {
          li.setAttribute("aria-keyshortcuts", item.key.replace(/ /g, ""));
          const key = document.createElement("span");
          key.className = "key";
          key.textContent = item.key_text;   // "Ctrl+Comma", not "Ctrl+,"
          li.appendChild(key);
        }
        li.addEventListener("click", () => this._choose(li));
        popup.appendChild(li);
      });
      top.addEventListener("click", () => (popup.hidden ? this._open(mi, true) : this.closeAll(true)));
      top.addEventListener("keydown", (e) => this._topKey(e, mi));
      popup.addEventListener("keydown", (e) => this._menuKey(e, mi));
      this.el.appendChild(top);
      this.el.appendChild(popup);
      this.tops.push(top);
      this.popups.push(popup);
    });
    this.el.hidden = false;
  }

  // The tick of the toggles (Link step to zoom, Mute, Key describer).
  setChecked(states) {
    for (const li of this.el.querySelectorAll('[role="menuitemcheckbox"]')) {
      if (li.dataset.command in states) li.setAttribute("aria-checked", String(!!states[li.dataset.command]));
    }
  }

  // Ctrl+Alt+M goes to the first menu, Map, without opening it (DP93).
  focusBar() {
    this.closeAll(false);
    this._focusTop(0);
  }

  contains(node) {
    return this.el.contains(node);
  }

  closeAll(focusTop) {
    this.popups.forEach((p, i) => {
      p.hidden = true;
      this.tops[i].setAttribute("aria-expanded", "false");
    });
    if (focusTop !== false && focusTop !== true) focusTop.focus();
  }

  _open(mi, focusFirstItem) {
    this.closeAll(false);
    const top = this.tops[mi];
    const popup = this.popups[mi];
    popup.style.left = `${top.offsetLeft}px`;
    popup.hidden = false;
    top.setAttribute("aria-expanded", "true");
    this.tops.forEach((t, i) => (t.tabIndex = i === mi ? 0 : -1));
    const items = popup.querySelectorAll('[role^="menuitem"]');
    if (focusFirstItem && items.length) items[0].focus();
  }

  // The menu is left open, with the focus on the item: onCommand closes it when the answer comes,
  // so the focus goes straight from the item to where the answer puts it (P5-T7c).
  _choose(li) {
    this.onCommand(li.dataset.command);
  }

  _topKey(e, mi) {
    const n = this.tops.length;
    let handled = true;
    switch (e.key) {
      case "ArrowRight": this._focusTop((mi + 1) % n); break;
      case "ArrowLeft": this._focusTop((mi - 1 + n) % n); break;
      case "ArrowDown": case "Enter": case " ": this._open(mi, true); break;
      case "Home": this._focusTop(0); break;
      case "End": this._focusTop(n - 1); break;
      case "Tab": this.closeAll(false); this.onTab(e.shiftKey ? -1 : 1); break;
      case "Escape": this.closeAll(false); this.onEscape(); break;   // checklist 2.4
      default: handled = false;
    }
    if (handled) { e.preventDefault(); e.stopPropagation(); }
  }

  _focusTop(i) {
    this.tops.forEach((t, k) => (t.tabIndex = k === i ? 0 : -1));
    this.tops[i].focus();
  }

  _menuKey(e, mi) {
    const items = [...this.popups[mi].querySelectorAll('[role^="menuitem"]')];
    const i = items.indexOf(document.activeElement);
    const n = this.tops.length;
    let handled = true;
    switch (e.key) {
      case "ArrowDown": items[(i + 1) % items.length].focus(); break;
      case "ArrowUp": items[(i - 1 + items.length) % items.length].focus(); break;
      case "Home": items[0].focus(); break;
      case "End": items[items.length - 1].focus(); break;
      case "Enter": case " ": if (i >= 0) this._choose(items[i]); break;
      case "ArrowRight": this._open((mi + 1) % n, true); break;
      case "ArrowLeft": this._open((mi - 1 + n) % n, true); break;
      case "Escape": this.closeAll(this.tops[mi]); break;
      case "Tab": this.closeAll(false); this.onTab(e.shiftKey ? -1 : 1); break;
      default: handled = false;
    }
    if (handled) { e.preventDefault(); e.stopPropagation(); }
  }
}
