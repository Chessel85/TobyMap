# Carried into Phase 6: your notes of 17 December 2026

On 17 December 2026 you went through the Phase 5 desktop checklist again (docs/checklists/phase-5-desktop-results.md) and wrote a wishlist (toDo.txt, in the repository's top folder). You chose to stop testing there and release version 2026.1.0. Everything below is carried into Phase 6 and is planned with it. Questions that need your answer are in the discussion points, DP300 to DP306.

## Faults from the checklist

* 1.1: on starting, TobyMap said it could not load the world pack, though it then started in about 2 seconds. I started it with both packs on 17 December and it loaded each in under 3 seconds, so please try it again and note the command you used.
* 4.6: at 50.9109,-1.3679, Chine Avenue was not in Nearby, so it could not be entered.
* 8.11, DP297: in network mode on the River Itchen, facing 146 degrees, Look around (L) and Space on Nearby's items play from a different side from the direction said, such as "footpath, 12 metres north-east" heard in the left ear.
* 9.7: on the West Sussex and Hampshire border at 50.84605,-0.93249, a stretch of 1 metre where two lines join, though it is not a tripoint.
* 11.9: driving. Ctrl+Up drives the way you last moved, which is hard to know and cannot be changed while driving (DP300). A pedestrian crossing just passed was not said. The spatial voice sometimes stops after part of a word.
* 11.14: in the Earcons tab, after choosing your own sound file once, choosing another did not work until Default was pressed; and the edit box before Browse is always empty. It should show the chosen file and be named "Selected file".
* 14.5: Hampshire's Contained by still has fourth-level divisions, such as Chilcomb and Itchen Valley. Steps 14.6 to 14.17 were not done.
* 16.6: on the M4 by the Prince of Wales Bridge, Right to face Wales came to a dead end. Steps 16.7 to 16.11 were not done.

## Wording and what is said

* 7.4: "Bridge over A3024, 30 metres along West End Road": you are not sure the distance helps. Left as it is for now.
* 7.7 and 9.5: turning round, with Right at a pedestrian crossing or on a border, says what is now ahead, but not that you have turned round. Something should say so, such as "Turned round."
* 9.3: the first item of an area says "Its nearest point, 28 kilometres east". You prefer "Its border, 28 kilometres east", as the checklist said.
* 15.6: Ctrl+Shift+H should say "Map curtain on" and "Map curtain off", not "Map not drawn" and "Map drawn".
* Wishlist: at the staggered crossroads of Peartree Avenue, Chessel Avenue and Little Lances Hill, every road was said in the junction's name and then again with its direction. A shorter way of saying a junction is wanted.
* Wishlist: "Travelled 94 metres" as part of what a move says.
* Wishlist: when you turn at a junction to go back the way you came, nothing is said about what lies that way.
* Wishlist: US states are called "regions". Each country's own word for its levels should be used, such as states in the United States and Australia, provinces in Canada and departments in France, with the next level down, such as county; and perhaps which side of the road traffic drives on (DP301).

## Driving (12.6 and 11.9)

* The screen reader says far too much while driving, the hierarchy of places among it. Driving should say only what is near, in the spatial voice, the most important things you pass; the faster you go, the fewer and more important they are (DP302).

## The Information panel

* Wishlist: the coastline, under borders, should give its share of the border as the other entries do.
* Wishlist: Tasmania and Victoria are said to share a border of 80 metres, though Bass Strait lies between them.
* Wishlist: Malaysia is said to be in Asia, and the world list puts it under Asia, but Asia's own lists do not have Malaysia as bordering, contained or overlapping. Likely there are other such cases.
* Wishlist: Isla de Narza, part of Colombia, with an area of 0 square kilometres: what is it?
* Wishlist: in the middle of a group, Up goes to the group heading before the current one. It should go to the current entry's group heading; only on a group heading should Ctrl+Up go to the one before.
* Wishlist: a setting for the spatial voice to say each entry as it is chosen in the panel, by the arrows or by first letter.
* Wishlist: at 51.03786,-0.32950 at a scale of 100 kilometres, Space says you are near Horsham, 2.8 kilometres away, but Horsham is not in Nearby. You asked which two rules make this happen. I will answer it in docs/design/explanation.md.
* Wishlist: going to Kentucky with search sets the scale to 500 kilometres, and Contained by lists only second-level divisions and lakes, so Louisville was hard to find.

## Settings and dialogs

* Wishlist: in the Earcons tab, when an earcon is unticked, its volume, sound file and other controls are unavailable, so Tab goes from the list straight to OK.
* Wishlist: in the Layers dialog, the minimum scale list starts with "No limit" then goes up; the maximum scale list starts with "No limit" then goes down.

## Speed and the map

* Search in a pack with every street was slow, up to 19 seconds for "spring road" on England (P5-T13aw). Done on 18 December 2026: about half a second now. Left: "church lane" still takes 0.6 to 0.9 seconds, and "high street" and "church lane" list main roads before the streets of that name nearby.
* Wishlist: the map should be drawn several times a second at any scale. You saw it slow with countries, continents, islands, enclaves and exclaves, oceans and seas, bays and straits, rivers, lakes, groups of islands, and cities and towns on.
* Wishlist: Choke Canyon Reservoir, 81 square kilometres, is drawn at a scale of 1,000 kilometres with 2,390 kilometres across in view. Should the smallest size rule leave it out (DP303)?

## New ideas

* Wishlist: Worldle says "12,000 kilometres east". Two places on one line of latitude are east of each other along that line, but the shortest way, the great circle, sets off in another direction. Which should it say (DP304)? Is the answer the same in fixed and cardinal facing?
* Wishlist: a key mode with Q, W, E, A, S, D, Z, X and C for the eight directions, and S for where you are, as in Accessible Atlas (DP305).
* A pack covering Louisville, Kentucky, and San Diego, California, the first outside England (DP306).

## Checklist writing

* 12.1 had too much in one step. Steps must be broken up into smaller ones.

## Left over from Phase 5

* P5-T11b: the World pack installed by the pack manager from the release. The packs are published for the desktop; trying it is a step for your next checklist.
* The web version's packs on Hugging Face, and the web version on GitHub Pages: parked at your word of 17 December 2026. What it needs: a Hugging Face account of yours with a dataset for the packs, and a write key made once; the packs and the catalogue put there (a browser page cannot read GitHub release files, and GitHub Pages holds at most 1 GB, less than the World pack); the web catalogue address set; GitHub Pages switched on; the Pages workflow changed to publish the page without a pack; and the web checklist done in Firefox first.
* Your question of 17 December 2026: one place for packs that every browser uses. A browser's private storage is its own, so as an option beside downloading, the web version could open packs from a folder on disk that you choose, such as the desktop version's packs folder, so one copy serves the desktop, Chrome, Edge and Firefox. Chrome and Edge remember the folder and ask only to allow it again; Firefox cannot remember it, so you would choose the pack file each visit.
* The web version should ask the browser to keep its packs (navigator.storage.persist), so a browser short of disk space does not delete a downloaded pack (P4-T6c left it out).
* The pack manager should make sure everyone has the World pack (your note of 17 December 2026): installing a pack with street detail, such as England, while the World pack is missing should install the World pack first, or offer to, and removing the World pack while another pack needs it should be refused or warned. The catalogue already says which packs each one needs ("depends"), but nothing acts on it yet.
* P5-T12b and P5-T12c, the web and sighted checklists, were not done.

## Pack versions and formats (18 December 2026)

* The plan in docs/plan/pack-versions-plan.md, agreed with you on 18 December 2026:
  * pack versions as year.format.update, set by mapdata
  * formats 1 to 4 scrapped, and format 6 as the new baseline, with every part always present
  * sample packs and release tests for each format TobyMap reads
  * a record in each pack of how it was built
  * `mapdata publish`
  * telling you when a newer pack or TobyMap is out
* Its order of work is in the plan. DP307 to DP310 are open. TobyMap's own version numbering, year.release.fix, is in docs/developer/releasing.md.
