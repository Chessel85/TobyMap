# P5-T0f: NVDA and the Shift key

7 December 2026. For the PO.

## The question

NVDA pauses speech when Shift is pressed. A scratch journey is made with Shift held down, and when Shift is let go TobyMap takes you back and says where you are. Would NVDA swallow those words, so that P5-T2k must wait for speech to resume before speaking?

## The answer

No. The words said when Shift is let go are heard, and P5-T2k does not need to wait for anything.

## How this was found

By reading NVDA's own source code, at the release that is on this laptop, NVDA 2026.2. Claude cannot hear speech, so a test with NVDA running could only show what NVDA was given to say, not what you hear. The source shows what NVDA does with each key. The checklist step below lets you confirm it by ear.

## What NVDA does

### Pressing Shift on its own

* NVDA pauses speech when Shift goes down, and only when it first goes down. Holding Shift does not keep pausing and resuming.
* If speech is already paused, pressing Shift resumes it instead.
* This happens only when the setting "Speech interrupt for typed characters" is on. It is on in your NVDA.

### Pressing an arrow with Shift held

* Shift+Right, Shift+Up and the others are ordinary key presses to NVDA. Like any key press, they stop speech, and that also clears the pause.
* So each move in a scratch journey is said as a step is said today: the new words cut off the old ones.

### Letting go of Shift

* NVDA does nothing to speech when Shift is let go. It only notes that Shift is no longer held.
* NVDA passes the release on to TobyMap, so TobyMap knows that Shift has been let go.

### New words while speech is paused

* Whenever NVDA is given something new to say while speech is paused, it first clears the pause, then speaks the new words.
* This holds for both versions of TobyMap. The desktop version speaks through Windows announcements, and the web version through the browser's announcements or live regions. Both reach the same place in NVDA.
* So even if you press Shift and let it go without moving, anything TobyMap says next is heard.

## What this means for scratch journeys

* Shift down: whatever was being said pauses.
* Each Shift+arrow: the pause is cleared, and the move is said.
* Shift up: NVDA does nothing; TobyMap takes you back and says where you are, and you hear it.

One thing to know: if you press Shift again while TobyMap is saying where you are, that pauses it, as Shift does anywhere in Windows. Pressing Shift once more resumes it, and an arrow moves on.

## For P5-T2k

* Send the release command as soon as Shift is let go. No delay, and no waiting for speech to resume.
* Send it only after at least one move with Shift held, as the key list says. Pressing Shift alone does nothing in TobyMap.

## The checklist step

For the Phase 5 desktop checklist (P5-T12a), and the same step in the web checklist (P5-T12b):

* At a junction in network mode, hold Shift and press Up twice, then let go of Shift. Straight after you let go, you hear where you are, as Space says it, at the junction you started from.
