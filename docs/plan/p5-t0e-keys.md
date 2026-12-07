# Phase 5 keys (P5-T0e)

Written on 7 December 2026 by Claude Code, for you and for the network mode, driving and distance work items. As in Phase 4, the command list cannot hold a command before it has a handler, so each key is added to the key maps, and docs/design/keymap.csv made again, by the work item that adds its command. keymap.csv was checked today with `tools/make_key_list.py --check` and is up to date. This file gives the keys to use and the clashes found.

The Mac keys are chosen from Apple's and VoiceOver's conventions, without asking you, as agreed.

## Keys on Windows, desktop and web

### Network mode

* Enter or leave network mode: N, on the map. Unused today, and the same on every keyboard layout.
* In network mode, the arrow keys do what the plan says: Left and Right choose a link, or turn you round part way along one; Up travels; Down goes back. They are the same commands as stepping (move.north and the rest), and the core decides what they do from the mode, as hierarchy mode already does.
* Shift+Left and Shift+Right: today these turn by the large amount. Network mode has no turning keys (NAV-12), so in network mode the core takes them as Left and Right made during a scratch journey. No new key.
* Shift+Up and Shift+Down: unused today. Two new commands, Up and Down during a scratch journey, on the map only, repeating when held, as the arrows do. Outside network mode they do nothing and play nothing.
* Letting go of Shift: this is not a key in any key map, and cannot be changed in Settings. Each shell sends a command from the command list, with no key and no menu entry, when Shift is let go after a move with Shift held. Rule 3 still holds: the command is in the command list, and no shell decides what it does. P5-T2k adds it, after P5-T0f has found out what NVDA does with Shift.

### Driving

* Start driving forward: Ctrl+Up, on the map.
* Start driving back: Ctrl+Down, on the map. In network mode this means the way you came, as Down does. In stepping mode it means the opposite of your heading. Any movement key stops driving. This is a suggestion: the user experience description has only Ctrl+Up. If you do not want driving back, Ctrl+Down stays free.
* Faster and slower: Ctrl+Page Up and Ctrl+Page Down on the desktop. Page Up and Page Down change the scale, and Shift with them changes the step, so Ctrl with them changes the speed.

### Distance along a line

* Shift+N, on the map: the distance along the line from the measure start to where you are (INF-12), such as "1.4 kilometres along Spring Road". N is network mode, and Shift+M is the straight-line measure, so Shift+N is the measure along the network. It is also in the Information panel's Measure item (P5-T5b).

## In the web version on Windows

These are the same as on the desktop, apart from one:

* Faster and slower: Alt+Page Up and Alt+Page Down. Chrome, Edge and Firefox use Ctrl+Page Up and Ctrl+Page Down to move between tabs, and a page may not be able to stop them. Alt with Page Up and Page Down does nothing in these browsers or in NVDA. P5-T6e's browser test checks that the page gets the keys. If it shows the page does get Ctrl+Page Up and Ctrl+Page Down in both browsers, the web version can use them instead, as on the desktop.

## Keys on a Mac

The Mac key maps turn Ctrl into Cmd in every key they take from Windows, so most of these need no line of their own.

* N, Shift+N, the arrows, Shift with the arrows, and letting go of Shift: the same as on Windows. VoiceOver's own keys all use Control and Option together (the VO keys), so none of these clash.
* Driving: Cmd+Up and Cmd+Down. Control with Up and Down is Mission Control and App Exposé, which is why the Information panel's groups use Option there. Cmd+Up and Cmd+Down move to the top and bottom of a document, which the map does not have.
* Faster and slower, desktop: Cmd+Page Up and Cmd+Page Down (on a Mac laptop, with Fn: Cmd+Fn+Up and Cmd+Fn+Down).
* Faster and slower, browser: Option+Page Up and Option+Page Down, taken from the Windows browser key map. Option is not turned into anything.

## Checked against NVDA's own keys

* NVDA's own keys use the NVDA key (Insert or Caps Lock), apart from a few. None of the keys above uses the NVDA key.
* Ctrl on its own stops NVDA's speech. So pressing Ctrl+Up, Ctrl+Down, Ctrl+Page Up or Ctrl+Page Down cuts off whatever is being said. That is the right effect when you start driving or change speed: the new words follow straight away.
* Shift on its own pauses NVDA's speech, and pressing it again carries on. This touches scratch journeys and Shift+N. P5-T0f found that this does no harm: an arrow with Shift held clears the pause, and any new words clear it too (docs/plan/p5-t0f-shift-note.md).
* N and Shift+N are NVDA's browse mode keys for the next and previous text that is not a link. The web version's map is in focus mode, as it is for its other single letters, such as H and L, so the page gets them.
* Alt+Page Up and Alt+Page Down are not NVDA keys in the desktop or laptop layout.

## Clashes checked

* Ctrl+Up and Ctrl+Down go to the next and previous group in the Information panel. Driving is on the map only, so there is no clash. On a Mac the panel uses Option+Up and Option+Down and driving uses Cmd, so the keys differ there anyway.
* Alt+N opens the Navigation menu on the desktop. N alone, and Shift+N, do not.
* N is on the map only, so the Information panel's first-letter search keeps N. After Enter on a line in the Information panel, the focus is on the group's heading, so you press F2, to go to the map, then N. P5-T2c may suggest instead that Enter on a network line puts the focus on the map. That would be a change of behaviour for you to agree, so it would be a discussion point first.
* Shift+Left and Shift+Right keep their turning in stepping mode. Only network mode reads them as a scratch journey.
* No key here uses Ctrl+Alt with a letter, so the Alternative key map needs no new line.
