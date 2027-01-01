# Releasing TobyMap

How TobyMap versions are numbered, and the steps for a release. Agreed with the PO on 18 December 2026. Pack versions and pack formats are in docs/plan/phase-6.md Part 2 and docs/developer/pack-format.md.

## TobyMap version: year.release.fix

The TobyMap version is held in version.txt in the repository's top folder, such as 2026.2.0.

* **The year** is the year of the release.
* **The release number** counts the releases in that year that bring something new:
  * new features
  * changed behaviour
  * a pack format read for the first time
  * a pack format no longer read

  It starts at 1 each year, so the first release of 2027 is 2027.1.0.
* **The fix number** counts fixes to that release. A fix puts faults right, or makes something quicker without changing what it does. It starts at 0 with each new release number.

## The rule linking it to pack formats

* **A TobyMap that reads a new pack format, or stops reading an old one, is always a new release number, never a fix.**
* So a fix release never changes which packs can be read, and installing a fix is always safe for the packs you have.
* The release notes say which pack formats each release reads, such as "TobyMap 2026.2.0 reads pack format 6", taken from the release tests' report.

2026.1.1 was numbered before this rule. By the rule it would have been 2026.2.0, as it read the new word list. It is not renumbered; the rule applies from the next release.

## Two kinds of version

* **TobyMap version**, such as 2026.2.0: year, release number, fix number.
* **Pack version**, such as 2026.6.1: year, pack format number, update number.

They look alike but count different things. Everything TobyMap and mapdata say, and every document, uses "TobyMap version" or "pack version" in full, never "version" alone (glossary).

## The web version

It is at https://chessel85.github.io/TobyMap/ and changes only when it is published by hand (P6-T112):

1. Continuous integration must be green on main.
2. Run `gh workflow run pages.yml --ref main`. It takes a few minutes.
3. Open the page in a browser, and check that it starts and that the pack manager lists the packs.

The page holds no packs. It installs them from the Hugging Face dataset Chessel85/TobyMap, so a new pack goes there as well as on GitHub.

## The steps for a release

1. Decide the number by the rules above, and write it into version.txt.
2. Add the release's section to docs/release-notes.md, headed with the TobyMap version and its date. Say what is new, and which pack formats it reads.
3. Commit and push. Continuous integration must be green on every job, including the release tests (from Phase 6, docs/plan/phase-6.md Part 2, section 2).
4. Run `.\packaging\build.ps1`, which makes TobyMap-<TobyMap version>-setup.exe and TobyMap-<TobyMap version>-portable.zip in dist_installer. From Phase 6 it refuses to start unless the release tests pass.
5. Run the built program's self-test.
6. Make the GitHub release with the tag v<TobyMap version>, such as v2026.2.0, with the installer, the portable zip and the release notes' section.
7. If the release reads a new pack format, publish the packs in that format with `mapdata publish` (from Phase 6) after the release, so the packs are never offered before a TobyMap that can read them.
