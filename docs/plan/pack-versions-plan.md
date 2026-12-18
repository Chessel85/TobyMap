# Pack versions: a plan

18 December 2026, revised the same day after the PO's answers. A plan for knowing how each pack was built, whether a TobyMap can read it and use it correctly, and whether a newer one is out. Your questions on it are DP307 to DP310.

## Decisions

These were agreed with the PO, or left to Claude Code as lead developer:

* **Formats 1 to 4 are scrapped.** TobyMap stops reading them, and the code for them is removed. No pack in use is in those formats.
* **The new baseline is format 6, not format 5.** Format 5 is not one fixed thing:
  * the network was added inside it on 8 December
  * the word list was added inside it on 17 December
  * the World pack has no word list, and the England pack has one

  A format number must name one fixed set of what a pack holds, so a sample can stand for it. Format 6 is format 5 with every part added since, all required, plus the build record from Part 3. All four packs are written again in format 6 in any case, for their new versions.
* **Format 5 is still read, for now.** The packs installed on 17 and 18 December keep working after TobyMap is updated. Format 5 is dropped in a later release, once the format 6 packs are published and installed. Its sample is kept until then.
* **One number, the format number, says what a pack holds.** Any change to what a pack holds, or to what any part of it means, raises the format number. The earlier idea of a version number for each part is dropped: it is more to get wrong, and one number with a sample for each is easier to test.

  The cost is that a TobyMap refuses any pack newer than it knows, even if only a small part was added. The person updates TobyMap, which is free, and TobyMap tells them (Part 5).
* **The pack version is year.format.update**, such as 2026.6.3, worked out by mapdata (Part 1, DP307).
* **The TobyMap version is year.release.fix**, such as 2026.2.0. A TobyMap that reads a new pack format, or stops reading one, is always a new release number, never a fix. So a fix never changes which packs can be read. The rules and release steps are in docs/developer/releasing.md. The PO agreed this in conversation on 18 December 2026, with no discussion point needed.
* **Claude Code decides when the format number goes up**, as lead developer, by the rule in Part 2. Each change is recorded in the pack format specification's version history, with the reason.

## What is there now

### What works

* **The pack format number.** Every pack starts with a format number, now 5. A pack in a newer format is refused with the message "made for a newer TobyMap".
* **The checksum.** Every pack has a checksum, checked after a download (PCK-5).
* **The update offer.** When TobyMap starts, it reads the pack list on GitHub, catalogue.json. It offers an update when a pack's version is newer than the installed one, and only if this TobyMap can use the pack.

### What does not

* **The pack version never changes.** It is typed by hand into each pack's settings file, and every pack ever built says 0.1.0. So the update offer has never been made.
* **Changing the version rebuilds the whole pack.** The whole settings file, version included, goes into every stage's fingerprint.
* **The TobyMap versions a pack works with are typed by hand, and are wrong.** The World pack says it works with TobyMap 0.0.1 onwards.
* **Parts were added without raising the format number.** So "format 5" means different things in different packs.
* **Reading older formats is claimed but not tested.**
  * Formats 2 and 3 are not tested at all.
  * Format 4 is tested only through an imitation the current writer makes.
  * No real old pack is kept in the tests.
  * The tests check that packs load, not that they give the right answers.
* **"Built" is the wrong date.** The manifest's "built" date is the date of the newest source.
* **Nothing says how a pack was made**: no code, no settings, and no World pack matched with.
* **Publishing is done by hand**, and the catalogue is edited by hand.
* **Nothing says that a new TobyMap is out.**
* **The pack format specification is out of date** in places. For example, its version checks still say formats above 4 are refused.

## The plan

There are six parts. Each becomes a task in Phase 6.

### Part 1: a pack version that changes by itself

The pack version is year.format.update, as the PO proposed (DP307). For example, 2026.6.3:

* **The year** is the year the pack was written.
* **The format** is the pack's format number itself, not a count of format changes. So it still matches the format when the year changes.
* **The update** counts data updates. It starts at 1 again whenever the year or the format changes.

How it is set:

* Nobody types it. When the writing stage runs, mapdata reads the pack version already published for that pack in the catalogue:
  * if the year and format are the same, it adds 1 to the update
  * otherwise the update is 1
  * a pack never published is year.format.1
* Trial builds between two publishes get the same next pack version. Only one of them is published. `mapdata publish` refuses a pack whose pack version is already published with a different checksum (Part 5).
* Each pack has its own count. England might be 2026.6.4 while the World pack is 2026.6.2.
* The order always comes out right: 2027.6.1 is newer than 2026.6.9, and 2026.7.1 is newer than 2026.6.9. The catalogue already compares versions number by number, so it needs no change.

Other changes:

* The pack version, the title and the TobyMap versions come out of every stage's fingerprint except the writing stage's. A new pack version never builds the areas again.
* The version and app_versions settings come out of the pack settings files.
* Pack versions and TobyMap versions look alike, such as 2026.6.1 and 2026.2.0. Everything TobyMap and mapdata say uses "pack version" or "TobyMap version", never "version" alone. Both are in the glossary.
* Packs installed now say 0.1.0. The first format 6 packs are 2026.6.1, or 2027.6.1 if written after New Year. Either is higher, so they are offered as updates to everyone.

### Part 2: format 6, the sample packs, and the rule for the format number

#### Format 6

* There are no optional parts. The earlier idea of needed and optional parts, where TobyMap could skip a part it did not know, is dropped. TobyMap either knows the format number, and so every part in it, or refuses the pack.
* Every part is always present in a format 6 pack, even when it is empty. For example, a pack of an area with no roads still has a network record saying it has none. The one exception is the regional coverage record, which only a regional pack has.
* So a missing part always means a damaged pack or a wrong build, never "this area has none". The writer's self-check and the release tests check that every part is there.
* The reader's code for doing without a missing part, such as a pack with no word list, stays only while format 5 is read. It is removed when format 5 is dropped.
* Format 6 holds everything a pack holds today:
  * the feature table
  * relationships
  * the contents tree
  * crossings
  * the search index with its word list
  * the network
  * drawing levels
  * the regional coverage, for a regional pack
  * the build record from Part 3
* The network's own version number is folded into the format number.
* The pack format specification is rewritten for format 6: one section for each record, saying what it holds and what it means. Format 5 gets a short section on how it differs. Formats 1 to 4 keep only their lines in the version history.

#### The sample packs

* For each format TobyMap reads, two small packs are kept in `tests/samples/packs`:
  * a world pack
  * a regional pack, as the two have different coverage records
* They are built from the same small test data as the other test packs, and hold every kind of record the writer can write. A test checks this against the writer's own list of record kinds. A writer that gains a record kind with no sample to show it fails the tests.
* **A sample is never built again.** Its point is to be exactly what that format's writer made. A test checks each sample's checksum, so it cannot be replaced by accident.
* Samples are small, under 1 MB each, so they go in git. That fits the rule on large binary files.
* The format 5 samples are made now, from the code as it is, before any change. They are the first.

#### The release tests

These are a set of tests, in `tests/release`, that answer: which formats can this TobyMap load and use correctly?

* For each sample pack, the test opens it and checks a list of **expected answers**, not just that it loads. For example:
  * what is said at chosen points
  * the details of a feature
  * what search finds, in order
  * the Information panel's lists, in order
  * a network move
  * the drawing's shape list at two scales

  Expected answers are kept beside each sample. Where a format really lacks something, its answer says so. This catches a change in meaning, such as a list stored in reverse order, which would load without complaint but read out wrongly.
* A pack one format above the newest is refused with "made for a newer TobyMap". A pack below the oldest is refused as "not a TobyMap pack". Both messages are checked.
* The tests write a short report in plain lines: each format, loaded or not, and answers right or not. The release notes take their list of formats this TobyMap reads from it.
* They run in continuous integration on every push, like the other tests, as the samples are small. Making a release (packaging/build.ps1) refuses to start unless they pass on the code being released.

#### When the format number goes up

The rule Claude Code follows as lead developer:

* **It goes up for any change to the pack's contents:**
  * a record kind added or removed
  * a field added or removed
  * a change to what a field or record means, or to its order or units
  * a change to what is required
* **It does not go up for** a change to the code that builds the same contents faster, or for a pack holding different map data, such as a newer planet file. That is a new pack version, not a new format.
* **When it goes up, in the same commit:**
  * the writer and reader are changed
  * the specification's section and version history get the reason
  * the two new samples are made and their expected answers written
  * the previous format's samples stay, until that format is dropped
* **Dropping an old format** means raising the oldest format read and removing its samples and their answers, together. This is done only after the newer packs are published, and is noted in the release notes.
* **Tests that make this hard to forget:**
  * A test describes the writer's output for the test data, as its record kinds and fields. If the writer's output changes while the format number does not, the test fails.
  * The samples' expected answers fail if the reader changes what an existing format means.

A line in CLAUDE.md points to this rule, so every future session follows it.

### Part 3: the pack says how it was built

A build record in the manifest gives:

* the date and time it was written
* the code: the commit, and whether there were uncommitted changes
* the TobyMap version of that code
* a fingerprint of its settings file
* each source's date
* for a regional pack, the version and checksum of the World pack it was matched with

The old "built" field becomes "data date". The record can be seen in three places:

* `mapdata inspect <pack> manifest`
* the build log
* a new "About this pack" item in the pack manager

A pack built from uncommitted code is marked as a trial pack.

### Part 4: the pack builder follows all of this

* It writes only the current format. The writer's option to write an older format, there only for the tests, is removed.
* It sets the pack version (Part 1) and the build record (Part 3) itself.
* It works out the TobyMap versions a pack works with from its format number, using a table in the code. The table says which TobyMap release first read each format. The catalogue gets the same values from the same table.
* Its self-check after writing confirms that each required part of the format is there.
* `mapdata check` and the build's start warn if the World pack a regional pack would be matched with is in an older format.

### Part 5: `mapdata publish`

* It puts the pack and its checksum in the pack's GitHub release. It then makes catalogue.json from the manifests of every published pack, so the catalogue can never disagree with a pack.
* It reads the catalogue back and checks every address, size and checksum.
* It refuses a pack that:
  * fails the self-check
  * is a trial pack
  * is not in the current format
  * has the same version as the published one but a different checksum
* It writes plain lines, for a screen reader.
* Hugging Face, for the web version, is added when the web version is taken up again.

### Part 6: telling you what is new

* **Pack updates.** These are offered at start-up, as now, and Part 1 makes them happen. A one-line "what is new" is added if you want it (DP310).
* **A newer pack that this TobyMap cannot read.** TobyMap says so once, instead of staying silent: "A newer England pack is available. It needs TobyMap 2026.2 or later."
* **A new TobyMap.** At start-up, TobyMap reads the latest release on GitHub and says if a newer TobyMap is out (DP309). It never downloads anything without asking, it can be turned off, and it is skipped when offline.
* **People on an older TobyMap.** They keep the packs they have. The catalogue can keep the previous pack for them too, if you want (DP308).

## Related things

* **Regional packs and the World pack.** Identifiers are OpenStreetMap's own, so a newer World pack nearly always still matches. Part 3 records which World pack was used. The pack manager warns only if the installed World pack is older than the one a regional pack was matched with.
* **Bookmarks, settings and key files.** These already have their own version numbers. No change.
* **The catalogue's format.** It stays at 1, unless keeping previous packs (DP308) needs 2.
* **The web version.** The release tests run in the Python tests. The web version runs the same core, so a browser run of them is added when the web version is taken up again.

## The order

1. **Make the format 5 samples and their expected answers from the code as it is**, and the release tests for them. This fixes today's behaviour as the reference before anything changes.
2. **Remove formats 2 to 4** from the reader and the writer, and correct the specification.
3. **Part 1, the automatic version, and Part 3, the build record.**
4. **Format 6 and its samples (Part 2), and the pack builder's changes (Part 4).** The release tests now check formats 5 and 6.
5. **Write all four packs again.** Only the writing stage and the stages after it run: about two hours for England, and less for the others.
6. **Part 5, `mapdata publish`.** Publish the four packs with it, and release the TobyMap that reads format 6, after its release tests pass.
7. **Part 6, telling you what is new**, after your answers to DP308 to DP310.
8. **In a later release, drop format 5**, with its samples.

## Your decisions

* **DP307:** is the pack version year.format.update, such as 2026.6.3, worked out by mapdata, as agreed in conversation? Confirm in the PO Response column.
* **DP308:** when a new pack needs a newer TobyMap, should the catalogue keep the previous pack for people on the older TobyMap?
* **DP309:** should TobyMap say when a newer TobyMap is out?
* **DP310:** should a pack update say in a line what is new?
