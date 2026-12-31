// The Information panel tree (UX section 6), following the ARIA tree pattern.
// Each item takes real keyboard focus with a roving tabindex; there is no
// aria-activedescendant, which NVDA stayed silent with in RecallScore.
//
// Keys: Up and Down move through visible items, Right opens a group or goes to
// its first item, Left closes a group or goes to its parent, Home and End go
// to the first and last item. Typing a letter jumps to the next item starting
// with it. Enter is the registry's panel.go (P2-T17k), as on the desktop, and never opens or closes an item. A
// double click on one that only opens does: the core says so, and the page calls toggleItem (P6-T83).
//
// With onActivate, as the Information panel has, a click only highlights an item, a click on its arrow opens or
// closes it, and a double click calls onActivate, as in a Windows tree (P6-T83). Without it, as in the layers list
// and the world tree, a click opens and closes a group.
//
// An item can hold items of its own, to any depth, such as a region under Contains' "Regions 13"
// (P3-T4a): each has its aria-level. A group the core has not filled yet ("filled" false) can still be
// opened; opening or closing a group calls onOpen with the ids of the open groups, and the page asks
// the core to fill them.
//
// An item given `expandable` can be opened before it has items: opening it calls onItem(id, open), and the
// page fills it in, as the world tree does (P3-T9a).
//
// The layers list uses this tree too (P2-T18b), so its groups open and close as the panel's do.
// Its items are check boxes: an item given `checked` has aria-checked, and Space or a click
// ticks or clears it and calls onToggle(id, checked). A group given `checked` has a box too, after its arrow: a click on
// the arrow opens or closes it, and one on the box or the words ticks or clears it. An item given `disabled` is
// aria-disabled: the arrow keys still reach it, but its box cannot be changed (P6-T84).

import { languageOf, setText } from "./langs.js";

// An item's own words: its text before any list of items it holds.
function labelText(li) {
  let out = "";
  for (const n of li.childNodes) {
    if (n.nodeType === Node.ELEMENT_NODE && n.getAttribute("role") === "group") break;
    out += n.textContent;
  }
  return out;
}

// A group heading is a top-level item. Its id starts "group:", but so does an island group's, such as
// "group:record:british-isles", so the id alone cannot tell them apart (P5-T8e, DP251).
function isHeading(li) {
  return li.getAttribute("aria-level") === "1";
}

// An item named with aria-label (a group, or an item that opens) cannot mark part of its name, so an item
// whose words are a single name in another language gets that language itself, as world tree items do.
// The items inside such an item would take its language too, so every other item says the page's own.
function wholeLang(li, label) {
  const lang = languageOf(label);
  if (lang) li.lang = lang;
  else if (li.closest("[lang]:not(html)")) li.lang = document.documentElement.lang;
  else li.removeAttribute("lang");
}

// Whether a click was on an item's arrow, which its style draws before its words.
function onArrow(item, e) {
  const words = document.createRange();
  words.selectNodeContents(item);
  words.setEnd(item, [...item.childNodes].findIndex((n) => n.nodeType === Node.ELEMENT_NODE && n.getAttribute("role") === "group"));
  const first = words.getClientRects()[0];
  return Boolean(first) && e.clientX < first.left;
}

export class Tree {
  constructor(element, onSelect, onToggle = null, onOpen = null, onItem = null, onActivate = null) {
    this.el = element;
    this.onSelect = onSelect;
    this.onToggle = onToggle;
    this.onOpen = onOpen;
    this.onItem = onItem;
    this.current = null;
    this.expanded = new Set();
    this.el.addEventListener("keydown", (e) => this._key(e));
    this.el.addEventListener("focusin", (e) => {
      const item = e.target.closest('[role="treeitem"]');
      if (item) this._setCurrent(item, false);
    });
    this.el.addEventListener("click", (e) => {
      const item = e.target.closest('[role="treeitem"]');
      if (!item) return;
      if (onActivate) {
        if (item.hasAttribute("aria-expanded") && onArrow(item, e)) this._toggle(item);
      } else if (item.hasAttribute("aria-expanded") && !(item.hasAttribute("aria-checked") && !this._onOpener(item, e))) this._toggle(item);
      else if (item.hasAttribute("aria-checked")) this._check(item);
      this._setCurrent(item, true);
      e.stopPropagation();
    });
    if (onActivate) {
      this.el.addEventListener("dblclick", (e) => {
        const item = e.target.closest('[role="treeitem"]');
        if (item && !(item.hasAttribute("aria-expanded") && onArrow(item, e))) onActivate();
      });
    }
  }

  // Bring the tree up to date in place: existing items keep their identity and only change their
  // words, so the screen reader reads the item that has focus without Up then Down (INF-10).
  fill(groups) {
    const lists = [...this.el.children];
    while (this.el.children.length > groups.length) this.el.lastElementChild.remove();
    groups.forEach((group, gi) => {
      let g = this.el.children[gi];
      if (!g) {
        g = this._item(`group:${group.id}`, group.label, 1, gi + 1, groups.length);
        const list = document.createElement("ul");
        list.setAttribute("role", "group");
        g.appendChild(list);
        g.setAttribute("aria-expanded", String(this.expanded.has(group.id)));
        this.el.appendChild(g);
      }
      this._label(g, group.label);
      g.dataset.id = `group:${group.id}`;
      g.setAttribute("aria-setsize", String(groups.length));
      g.dataset.filled = String(group.filled !== false);
      if (group.checked !== undefined) g.setAttribute("aria-checked", String(!!group.checked));
      const items = group.items.length ? group.items : (group.empty ? [{ id: "", label: group.empty }] : []);
      this._fillList(g, g.querySelector(':scope > [role="group"]'), items, 2);
    });
    if (!this.current || !this.el.contains(this.current)) {
      this._setCurrent(this.el.querySelector('[role="treeitem"]'), false, true);
    }
  }

  // A list's items, in place, at the level given; an item with children of its own gets its own list.
  _fillList(parent, list, items, level) {
    while (list.children.length > items.length) {
      const last = list.lastElementChild;
      if (last === this.current || last.contains(this.current)) this._setCurrent(parent, false, true);
      last.remove();
    }
    items.forEach((item, ii) => {
      let li = list.children[ii];
      if (li && li.getAttribute("aria-level") !== String(level)) { li.remove(); li = null; }
      if (!li) {
        li = this._item(item.id, item.label, level, ii + 1, items.length);
        list.insertBefore(li, list.children[ii] || null);
      }
      this._label(li, item.label);
      li.dataset.id = item.id;
      if (item.checked !== undefined) li.setAttribute("aria-checked", String(!!item.checked));
      if (item.disabled) li.setAttribute("aria-disabled", "true"); else li.removeAttribute("aria-disabled");
      li.classList.toggle("bold", Boolean(item.bold));   // what shape mode shows (P6-T35)
      li.setAttribute("aria-setsize", String(items.length));
      const kids = item.children || [];
      let sub = li.querySelector(':scope > [role="group"]');
      if (kids.length || item.expandable) {
        if (!sub) {
          sub = document.createElement("ul");
          sub.setAttribute("role", "group");
          li.appendChild(sub);
          li.setAttribute("aria-expanded", String(this.expanded.has(item.id)));
          li.setAttribute("aria-label", item.label);
        }
        this._fillList(li, sub, kids, level + 1);
        if (item.open !== undefined) {   // the core opens and closes subgroups (P6-T104)
          li.setAttribute("aria-expanded", String(item.open));
          if (item.open) this.expanded.add(item.id); else this.expanded.delete(item.id);
        }
      } else if (sub) {
        if (sub.contains(this.current)) this._setCurrent(li, false, true);
        sub.remove();
        li.removeAttribute("aria-expanded");
        li.removeAttribute("aria-label");
      }
    });
  }

  // The ids of the groups that are open, for the core to fill (P3-T4a).
  openGroups() {
    return [...this.el.children].filter((g) => g.getAttribute("aria-expanded") === "true")
      .map((g) => g.dataset.id.replace(/^group:/, ""));
  }

  // The words are the item's own text, before any list of items it holds, replaced only when they change.
  // A name in another language among them is a span with its lang attribute (P3-T12b).
  _label(li, label) {
    if (labelText(li) !== label) {
      const sub = li.querySelector(':scope > [role="group"]');
      for (const n of [...li.childNodes]) if (n !== sub) n.remove();
      li.insertBefore(setText(document.createElement("span"), label), li.firstChild);
      li.firstChild.replaceWith(...li.firstChild.childNodes);
    }
    if (li.hasAttribute("aria-expanded")) li.setAttribute("aria-label", label);
    wholeLang(li, label);
  }

  // F3: go to an item by its id (the item last focused, or Within's first), opening its group.
  // An area can be in two groups, so the item is looked for in its own group first.
  focusItem(id, groupId, heading = false) {
    // heading: Shift and a number puts the focus on the group's heading, opened, so its count is heard first.
    const g = groupId ? this._byId(`group:${groupId}`) : null;
    let item = id ? (g && this._byId(id, g)) || this._byId(id) : null;
    if (!item && g) {
      this._expand(g, true);
      item = heading ? g : g.querySelector('[role="group"] > [role="treeitem"]') || g;
    }
    if (!item) item = this.current;
    if (!item) return;
    for (let p = item.parentElement.closest('[role="treeitem"]'); p; p = p.parentElement.closest('[role="treeitem"]')) {
      this._expand(p, true);
    }
    this._setCurrent(item, true);
    item.focus();
  }

  toFirst() {   // the first group is where Tab comes to, without telling the core (P6-T67)
    const first = this.el.querySelector('[role="treeitem"]');
    if (first) this._setCurrent(first, false, true);
  }

  focusCurrent() {
    if (this.current) this.current.focus();
  }

  focusGroup(groupId) {
    const g = this._byId(`group:${groupId}`);
    if (!g) return;
    this._expand(g, true);
    const first = g.querySelector('[role="group"] > [role="treeitem"]');
    this._setCurrent(first || g, true);
    this.current.focus();
  }

  _item(id, label, level, pos, size) {
    const li = document.createElement("li");
    li.setAttribute("role", "treeitem");
    li.setAttribute("aria-level", String(level));
    li.setAttribute("aria-posinset", String(pos));
    li.setAttribute("aria-setsize", String(size));
    li.setAttribute("aria-selected", "false");
    li.tabIndex = -1;
    li.dataset.id = id;
    // The words go straight inside the item, with no labelling element, because
    // NVDA's say current line was silent in Firefox otherwise (PO test of
    // tools/spikes/s5/say_line.html). A group also holds its items, so it is
    // named with aria-label, or its name would be all its items' words.
    // A name in another language is a span with its lang attribute, still inline (P3-T12b).
    li.append(...setText(document.createElement("span"), label).childNodes);
    if (level === 1) li.setAttribute("aria-label", label);
    wholeLang(li, label);
    return li;
  }

  _byId(id, within = this.el) {
    return [...within.querySelectorAll('[role="treeitem"]')].find((i) => i.dataset.id === id) || null;
  }

  _visible() {
    return [...this.el.querySelectorAll('[role="treeitem"]')].filter((item) => {
      const parent = item.parentElement.closest('[role="treeitem"]');
      return !parent || parent.getAttribute("aria-expanded") === "true";
    });
  }

  _setCurrent(item, select, quiet = false) {
    if (!item) return;
    if (this.current && this.current !== item) {
      this.current.tabIndex = -1;
      this.current.setAttribute("aria-selected", "false");
    }
    this.current = item;
    item.tabIndex = 0;
    item.setAttribute("aria-selected", "true");
    if (!quiet && (select || document.activeElement === item)) {
      const id = item.dataset.id;
      // A group heading is in its own group: Go to comes back to it (P2-T17k). An item under a heading
      // inside a group, as in Contains, is in the group at the top (P3-T4a).
      let group = item;
      for (let p = item.parentElement.closest('[role="treeitem"]'); p; p = p.parentElement.closest('[role="treeitem"]')) group = p;
      if (group === item && !item.hasAttribute("aria-expanded")) group = null;
      // A heading is known by its level, not its id: an island group's own id starts "group:" too (P5-T8e, DP251).
      this.onSelect(id && !isHeading(item) ? id : null,
                    group ? group.dataset.id.replace(/^group:/, "") : null);
    }
  }

  _move(item) {
    if (!item) return;
    this._setCurrent(item, true);
    item.focus();
  }

  _expand(item, open) {
    if (!item.hasAttribute("aria-expanded")) return;
    item.setAttribute("aria-expanded", String(open));
    const top = isHeading(item);
    const gid = top ? item.dataset.id.replace(/^group:/, "") : item.dataset.id;
    const was = this.expanded.has(gid);
    if (open) this.expanded.add(gid); else this.expanded.delete(gid);
    if (top && was !== open && this.onOpen) this.onOpen(this.openGroups());
    if (!top && was !== open && this.onItem) this.onItem(item.dataset.id, open, this._groupOf(item));
  }

  _groupOf(item) {   // the id of the group at the top that an item is in
    let top = item;
    for (let p = item.parentElement.closest('[role="treeitem"]'); p; p = p.parentElement.closest('[role="treeitem"]')) top = p;
    return top.dataset.id.replace(/^group:/, "");
  }

  toggleItem({ group, item }) {   // a double click on an item that only opens (P6-T83)
    const g = this._byId(`group:${group}`);
    const li = item ? g && this._byId(item, g) : g;
    // On the words of an empty group, which have no id, there is nothing to open or close.
    if (!li || (!item && this.current !== g && g.contains(this.current) && !this.current.dataset.id)) return;
    if (li.hasAttribute("aria-expanded")) this._toggle(li);
  }

  _toggle(item) {
    this._expand(item, item.getAttribute("aria-expanded") !== "true");
  }

  // The arrow of an item that has a box as well: the first half of what is drawn before its words. A screen reader's
  // click may have no place, and is not on the arrow.
  _onOpener(item, e) {
    const left = item.getBoundingClientRect().left;
    const words = document.createRange();
    words.selectNodeContents(item);
    const first = words.getClientRects()[0];
    return Boolean(first) && e.clientX >= left && e.clientX > 0 && e.clientX < (left + first.left) / 2;
  }

  _check(item) {
    if (item.getAttribute("aria-disabled") === "true") return;
    const checked = item.getAttribute("aria-checked") !== "true";
    item.setAttribute("aria-checked", String(checked));
    if (this.onToggle) this.onToggle(item.dataset.id, checked);
  }

  _key(e) {
    const item = e.target.closest('[role="treeitem"]');
    if (!item || e.ctrlKey || e.altKey || e.metaKey) return;
    const visible = this._visible();
    const i = visible.indexOf(item);
    let handled = true;
    switch (e.key) {
      case "ArrowDown": this._move(visible[i + 1]); break;
      case "ArrowUp": this._move(visible[i - 1]); break;
      case "Home": this._move(visible[0]); break;
      case "End": this._move(visible[visible.length - 1]); break;
      case "ArrowRight":
        if (item.getAttribute("aria-expanded") === "false") this._expand(item, true);
        else if (item.getAttribute("aria-expanded") === "true") this._move(item.querySelector('[role="treeitem"]'));
        break;
      case "ArrowLeft":
        if (item.getAttribute("aria-expanded") === "true") this._expand(item, false);
        else this._move(item.parentElement.closest('[role="treeitem"]'));
        break;
      case " ":
        if (item.hasAttribute("aria-checked")) this._check(item);
        else handled = false;
        break;
      default:
        if (e.key.length === 1) {
          // Letters typed quickly add up, as in a Windows tree; a pause of a second starts afresh. The same
          // letter repeated cycles through the items that start with it.
          const now = Date.now();
          if (now - (this._typedAt || 0) > 1000) this._typed = "";
          this._typedAt = now;
          this._typed += e.key.toLowerCase();
          const same = this._typed.length > 1 && [...this._typed].every((c) => c === this._typed[0]);
          const text = same ? this._typed[0] : this._typed;
          const starts = (v) => labelText(v).toLowerCase().startsWith(text);
          // Growing text may stay on the current item; a single or repeated letter goes to the next.
          const from = same || this._typed.length === 1 ? i + 1 : i;
          const after = visible.slice(from).concat(visible.slice(0, from));
          this._move(after.find(starts));
        } else handled = false;
    }
    if (handled) e.preventDefault();
  }
}
