# Changelog

## Unreleased (catalog data 3: component registry)

- Added: `data/components.toml`, the component registry as data only: the closed list of four renderers (`blinc`, `bevy`, `html`, `terminal`), `[bounds] max_fallback_chain = 3`, and 30 components (the core and standard ids of `data/component-tiers.toml`, the role default providers `kanban`, `tree`, `table-grid`, and the one fallback chain of the components cut: `book-3d`, `page-reader`, `plain-text`). All entries are `provisional = true` (placeholder renderer lists). Read and checked with the real reader of the format crate: 0 findings. Nothing reads the file yet.

## Unreleased (catalog data 2: role registry)

- Changed: `data/role-registry.toml`: kanban is marked `pending_shape = true` (`shape:grouping` stays a need, `grouping` stays out of `[shapes]`); `reparent` is a module-native word in `[words]`; `resolve` and `items_apply` are host words, unused until a component declares them; the type `name` and the role `role:name` both exist (roles are keyed `"role:<name>"`), `order` is a role only; the closed `target` list of `reference` is removed (the target is a kind name or absent); the role `tables` lists each of the sheet's field types as its own optional `field:` item; `lists` is `core = true`; `records` is marked unconfirmed. Data only. AI help: Written with AI help, Claude Sonnet 5.5.

## Unreleased (catalog data 2: component tiers)

- Changed: `data/component-tiers.toml`: one key shape for provisional ids in every tier (`provisional_id = true` in a one-component table, `provisional_ids = [...]` in a table that holds a list; [core] now lists `notification` and `settings`), stated once in the header. `pictures` and `rich` are marked `provisional` (every word count is provisional until the catalog check recounts by program kind). A comment at `rich` names the editor contract dependency (open for the installer head); a comment at the group `project-management` says `lists` (core) sits there by design. Data only. AI help: Written with AI help, Claude Sonnet 5.5.

## Unreleased (role registry)

- Added: `data/role-registry.toml`, the role registry as data only: the closed lists `[words]`, `[fields]` (types and the two roles `name` and `order`) and `[shapes]` (`container`, `tree`; `grouping` waits for the host owners), and the first `[roles]` for kanban, lists, tables and tree with `needs`, `optional`, default provider, contract and an empty digest (filled by the catalog build). No reader code yet (CHECKLIST card). AI help: Written with AI help, Claude Sonnet 5.5.

## Unreleased (component tiers)

- Added: `data/component-tiers.toml`, the three install tiers of the components (`core`, `standard`, `optional` groups) as data only, the criterion `standard_min_program_kinds = 3` (counted by program kind, not by repo), and the owner's three `tier_override` entries (sound standard, calendar grid standard, kanban optional). Two standard entries (basic drawing canvas, location field) are marked `provisional`. No reader code yet (CHECKLIST card). AI help: Written with AI help, Claude Sonnet 5.5.

## Unreleased (fs-issued)

- Added: a schema-2 catalog root carries `fs-issued` (Unix seconds, the generation time; serial, issue and expiry come from one clock, `gen_catalog.now()`) next to `fs-expires`, as the new format crate `fs-format-package-catalog` requires. `--check` (`format_directory.root_issues`) refuses a schema-2 catalog without `fs-issued` or `fs-expires`, non-digit values, and an expiry not strictly after the issue; schema-1 output stays byte-identical (tested). `examples/catalog.example.xml` now has `fs-serial="1" fs-issued="1" fs-expires="2"`. `catalog.xml` is not regenerated here (the next signed run writes the new root). Docs: `docs/format.md` (the German copy `docs/format.de.md` still lacks this paragraph). AI help: Written with AI help, Claude Sonnet 5.5.

## Unreleased (format directory, Catalog side)

- Added: the format directory. `data/format-directory.toml` (families parents first with titles in `en` and `de`, order, media type assignments; empty today) and `data/catalog-policy.toml` (bounds as a ceiling with a floor in code). With at least one family the generator writes `fs-schema="2"` and ONE `<fs-directory>` element inside `<components>`, covered by the same signature; with none, `catalog.xml` is byte-identical to before (tested). New offer kind `format` (installable offer with `families`, `claims`, `reads`, `writes`, `open`, `endings`, `shapes`, `standard`, `loses`).
- Added: `--check` gates 1-7 of the paper (families, a format never creates a family, no wildcard media type, assignments and order, closed with writes, key syntax, policy ceiling/floor) and the serial rule (a schema-2 catalog without a positive `fs-serial` is refused). New scripts `scripts/format_directory.py`, `scripts/format_policy.py`; workflows list them (test.yml py_compile, sign.yml paths). Docs: `docs/format.md`, `docs/format.de.md`. Tests: `tests/test_format_directory.py`. AI help: Written with AI help, Claude Sonnet 5.5.

## Unreleased (packages module 0.6.0)

- `packages.toml`: the module `fs-module-packages` moves from tag v0.5.1 to v0.6.0 (0.9 contract family; the stopgap of 0.5.1 is gone because the rpm object no longer starts dnf per package; the Installed page reads in about 2 seconds). AI help: Written with AI help, Claude Sonnet 5.5.

## Unreleased (packages module 0.5.1)

- `packages.toml`: the module `fs-module-packages` moves from tag v0.5.0 to v0.5.1 (the Installed page no longer times out on a machine with many programs: the system questions of the listing run in parallel; state words and a question before uninstall). AI help: Written with AI help, Claude Sonnet 5.5.

## Unreleased (workflow module 0.4.2)

- `packages.toml`: the module `fs-module-workflow` moves from tag v0.3.0 to v0.4.2 (the package ships the flow files below /usr/share/freesynergy/workflows/<module>, 16 files; the Windows package has a place for them).

## Unreleased (packages module 0.5.0)

- `packages.toml`: the module `fs-module-packages` moves from tag v0.4.3 to v0.5.0 (a package that is installed outside the installer and signed with the FreeSynergy release key can be updated here and is then managed by the installer; the module is on the 0.8 contract family).

## Unreleased (catalog module 0.11.2)

- `packages.toml`: the module `fs-module-catalog` moves from tag v0.11.1 to v0.11.2 (the offer pages answer with their type, so the packages module can list programs installed outside the installer).

## Unreleased (packages module 0.4.3)

- `packages.toml`: the module `fs-module-packages` moves from tag v0.4.2 to v0.4.3 (the Installed page lists the programs installed outside the installer).

## Unreleased (fs-tasks 0.0.23)

- `packages.toml`: the program `fs-tasks` moves from v0.0.22 to v0.0.23 and now needs the module `fs-module-task` (its rpm requires `fs-module-task >= 0.1.1`); its board window moves to v0.0.23; the new offer `fs-frontend-tasks-tasks-list` (the list window, same release). The same package name upgrades, so 0.0.22 is replaced by 0.0.23 (no conflict).

## Unreleased (fs-starter 0.15.6)

- `packages.toml`: the starter `fs-kernel-starter` moves from tag v0.15.5 to v0.15.6 (signed x86_64 and aarch64 rpm on the release).

## Unreleased (fs-module-task offer)

- `packages.toml`: the offer `fs-module-task` (repo fs-module-task, tag v0.1.1, noarch rpm, kind component; needs the offers `fs-object-host` and `fs-module-person`).

## Unreleased (fs-workflows offers)

- `packages.toml`: the offers `fs-workflows` (program, working version) and `fs-frontend-workflows-workflows` (its window) at tag v0.0.2 of fs-workflows; `requires_offers` = the module `fs-module-workflow` (its rpm needs `fs-module-workflow >= 0.3.0`) and the window. No icon yet (card). AI-assisted by Claude Sonnet 5.5.

## Unreleased (fs-object-host entry)

- `packages.toml`: the offer `fs-object-host` (repo fs-kernel-object-host, tag v0.4.6, asset `fs-object-host-{version}-1.x86_64.rpm`, kind component): the host that serves sheet modules; `fs-module-task` needs it (`Requires: fs-object-host >= 0.4`). The bump raises the tag to the newest complete release. AI-assisted by Claude Sonnet 5.5.

## Unreleased (unreviewed/catalog-sign-shape)

- `sign.yml`, job `sign`: before the hash check, `scripts/check_generated_shape.py` (new, tested in `tests/test_shape.py`) checks the downloaded artifact: only `catalog.xml`, `catalog.xml.sha256` and `catalog.drafts`; regular files only, no symlink or special file; `catalog.xml` has no DOCTYPE/ENTITY and parses. Any problem fails the job before anything is copied or signed. The script is also in the `paths` trigger of `sign.yml` and the `py_compile` list of `test.yml` (AI-written, Claude Sonnet 5.5, c3).
- `sign.yml`: the hash of the job `generate` now covers `catalog.drafts` too (every regular file of the artifact), and the workflow says plainly that it is a "transport check", not a trust boundary (the same job writes file and hash). The job `sign` also checks that the hash lists exactly the files that are present.
- The note of every signature: the signing commit now carries "Made by the FreeSynergy sign pipeline from packages.toml at commit X. The signature says the catalog came from this pipeline; it does NOT say that a person checked the content of the listed packages." The README says the same.

## Unreleased (vault-facts generator)

- `sign.yml`: new job `generate` (no secret, contents: read) builds `fs-blueprint` from a PINNED commit of fs-tool-release (9e7de9d0), runs the generator with `FS_BLUEPRINT` and hands `catalog.xml` (+ drafts) with a SHA-256 to the job `sign` as an artifact; `sign` checks the hash, signs and commits as before. Foreign code never runs in the job that holds the signing secrets.
- Test fix: `tests/support.py` `build` now mocks `repo_binary` (no types.bin) so the unit tests never call `gh`.
- Working version, only lightly tested, may change (AI-written, Claude Sonnet 5.5, c3). `gen_catalog.py` derives the declared fields of a component from the package's own `catalog/types.bin` at its tag (the canonical TypeRegistry file, read by `fs-blueprint types-fields`, command named by `FS_BLUEPRINT`; `declared_fields`) and writes them as `fs:fields.<KindName>` = `name:basic,...` (the kind is the name of the type description, e.g. `Mail`); a `uses` table in the packages file writes `fs:uses.<module>`. Entries without the file are unchanged ("not declared").

## Unreleased (unreviewed/catalog-draw-r1)

- New entries: fs-draw, its window frontend and the drawing module; fs-recipes, its window frontend and the recipe module (working version, not tried; AI-assisted by Claude Sonnet 5.5). `catalog.xml` is NOT changed here; the sign run does that.

## Unreleased (unreviewed/catalog-capture-r1)

- New entries: fs-capture, its tiles frontend and the capture module (working version, not tried; AI-assisted by Claude Sonnet 5.5). `catalog.xml` is NOT changed here; the sign run does that.

## Unreleased (unreviewed/installer-002)

- fs-installer 0.0.2: the three old installer window entries are removed, `fs-frontend-installer-installer-manager` is added (AI-assisted by Claude Sonnet 5.5). `catalog.xml` is NOT changed here; the sign run does that.

## Unreleased (unreviewed/catalog-data-r1)

- New entries: fs-data, its frontend and the table module (AI-assisted by Claude Sonnet 5.5). `catalog.xml` is NOT changed here; the sign run does that.

## Unreleased (unreviewed/catalog-requires-r2)

- S1b: programs and modules name the offers that come with them (`requires_offers`); German texts for the component entries (AI-assisted by Claude Sonnet 5.5). `catalog.xml` is NOT changed here; the sign run does that.

## Unreleased (unreviewed/catalog-files-r1)

- New entries: fs-files, its frontend and the files module (AI-assisted by Claude Sonnet 5.5). `catalog.xml` is NOT changed here; the sign run does that.

## Unreleased (unreviewed/installer-s1a-versions)

- fs-module-catalog 0.7.0 -> 0.8.0 and fs-module-packages 0.1.2 -> 0.2.0 (AI-assisted by Claude Sonnet 5.5).

## Unreleased (unreviewed/installer-s1a-r1)

- S1 (install with requirements): the retired legacy programs (fs-packages, fs-files, fs-texts, fs-maps, fs-draw, fs-messages, fs-forms, fs-activities, fs-resources, fs-broadcast) and all `-simple` parts are no longer offered. New: fs-installer, fs-settings and the nine frontends; fs-people, fs-groups, fs-calendars, fs-starter and the module entries at their rpm channel versions. No entry names a requirement yet (the released packages module refuses such an offer; step S1b adds them) (AI-assisted by Claude Sonnet 5.5).
- A `component` entry keeps its own name and texts from packages.toml (its repo's `scaffold.toml` describes the program). `catalog.xml` is NOT changed here; the sign run does that.

## Unreleased (unreviewed/sign-purpose-r2)

- SK-3: `sign.yml` signs `catalog.xml` through the ONE implementation, the fs-tool-release action `sign-files` (mode detached, purpose `catalog`: the hashed, non-critical notation `purpose@freesynergy.net=catalog`); no gpg lines in this workflow any more. The installer's catalog reader (fs-signing-openpgp 0.2.0) refuses a signature without the notation. Takes effect with the next run (`gh workflow run sign.yml -R FreeSynergy-Net/Catalog`). Prepared with the help of an AI assistant (Claude).

## Unreleased (unreviewed/base-offers)

- L-5 (CUT-installer-round2): `fs-starter` and seven `fs-module-*` (catalog, event, group, packages, person, planning, settings) are offers of their own; the 7 double releases (calendars, draw, messages, forms, activities, resources, broadcast) are two offers each (`<name>` and `<name>-simple`), `<name>` carries AppStream `<requires><id><name>-simple</id></requires>` (new key `requires_offers`). New: `format = "rpm"` also takes a `.x86_64.rpm` main file, and an rpm offer lists only the files of its own package name. `catalog.xml` is NOT changed here; the sign run does that. (AI-assisted by Claude Sonnet 5.5)

## Unreleased (unreviewed/german-texts)

- Every `program` entry has its `description` in English and German. On top of `catalog-names`: the maps short line is corrected, and fs-tasks no longer repeats the stage word (its catalog text still comes from its own `scaffold.toml`). The English texts were checked against the release tag and narrowed where they promised more than the version can do (maps: it does have a map screen, without map data). Summaries of forms, resources and broadcast say only what works. `summary` carries no languages in the format, so it stays English. Written with AI help (Claude Sonnet 5.5).
- Auf Deutsch: Jeder Eintrag der Art `program` hat seine `description` auf Englisch und Deutsch. Die englischen Texte sind am Release-Tag geprüft und dort zurückgenommen, wo sie mehr versprachen, als die Version kann (maps: eine Kartenseite gibt es, ohne Kartendaten). Die Kurzzeilen von forms, resources und broadcast sagen nur, was geht. `summary` kennt im Format keine Sprachen und bleibt englisch. Mit KI-Hilfe geschrieben (Claude Sonnet 5.5).

## Unreleased (unreviewed/catalog-names)

- `<name>`, `<summary>` and `<description>` come from the program's own data at its tag (`scaffold.toml`, else its `.desktop` entry), with `xml:lang` for every language the program ships; packages.toml is the fallback. `<name>` carries no `FreeSynergy.` prefix. Mirrored programs (`upstream`) are unchanged. (AI-assisted by Claude Sonnet 5.5)
- Forms, Resources and Broadcast keep the previous short line, marked `Preview` (their own line says more than the version can do); Tasks is marked `Working version` as its changelog says. New optional keys `stage` and `own_summary`. (AI-assisted by Claude Sonnet 5.5)
- Short lines say only what the version can do: Calendars, Draw, Messages and Activities are marked `Preview` with a new line; Maps and Groups say what is missing; Packages keeps `install, update and remove`. (AI-assisted by Claude Sonnet 5.5)

## Unreleased (unreviewed/rename-a2)

- Addresses follow the naming wave: every `repo` is `FreeSynergy-Net/...`; `fs-forms` now lives in `fs-kernel-forms`, `fs-zentinel` in `fs-service-zentinel` (ids, names and asset names unchanged). `bump_catalog.py` accepts repos under `FreeSynergy-Net/` only; the capability list is read from `fs-kernel-interfaces`.

## Unreleased (unreviewed/inst-8-docs)

- Docs for the optional key `format` (`tar.gz` default | `rpm`) in `docs/format.md` and `docs/format.de.md`; `rpm` = one noarch rpm as main file, no `platform` (selection: fits any machine; installing needs an rpm system).
- Comments "any machine" made precise (`scripts/gen_catalog.py`, `tests/test_generator.py`); class `NoarchRpmMain` moved before the `__main__` block, so a direct run executes all 19 tests.

## Unreleased (unreviewed/catalog-packages-0022)

- `fs-packages` tag `v0.0.21` -> `v0.0.22` (asset `fs-packages-0.0.22-linux-x86_64.tar.gz`; other fields unchanged).
- New entry `fs-broadcast` (`FreeSynergy.Broadcast`, tag `v0.0.2`, asset `fs-broadcast-0.0.2-linux-x86_64.tar.gz`, schema 1, no `provides` yet, "Contract: draft"; preview; the tarball holds `fs-broadcast` and `fs-broadcast-simple`).

## Unreleased (unreviewed/catalog-calendars)

- Entry `fs-calendar` (`FreeSynergy.Calendar`, tag `v0.0.4`) replaced by `fs-calendars` (`FreeSynergy.Calendars`, tag `v0.0.5`, asset `fs-calendars-0.0.5-linux-x86_64.tar.gz`, schema 1, no `provides`, "Contract: draft"; preview with example data; the tarball holds `fs-calendars` and `fs-calendars-simple`). NOTE: whoever has fs-calendar installed gets no `replaces` with Store 0.0.21 yet (needs schema 2); the installed program stays installed, the switch comes with `replaces` as with wiki -> texts.

## Unreleased (unreviewed/catalog-activities)

- New entry `fs-activities` (`FreeSynergy.Activities`, capability key `history`, tag `v0.0.2`, asset `fs-activities-0.0.2-linux-x86_64.tar.gz`, schema 1, no `provides` yet (comes with schema 2), "Contract: draft"; the tarball holds `fs-activities` and `fs-activities-simple`).
- `fs-tasks` tag `v0.0.9` -> `v0.0.10` (asset `fs-tasks-0.0.10-linux-x86_64.tar.gz`; other fields unchanged).

## Unreleased (unreviewed/catalog-packages-0021)

- `fs-packages` tag `v0.0.20` -> `v0.0.21` (asset `fs-packages-0.0.21-linux-x86_64.tar.gz`; other fields unchanged).

## Unreleased (unreviewed/catalog-tasks-009)

- `fs-tasks` tag `v0.0.8` -> `v0.0.9` (asset `fs-tasks-0.0.9-linux-x86_64.tar.gz`; other fields unchanged).

## Unreleased (unreviewed/catalog-packages-0020)

- `fs-packages` tag `v0.0.19` -> `v0.0.20` (asset `fs-packages-0.0.20-linux-x86_64.tar.gz`; other fields unchanged).

## Unreleased (unreviewed/catalog-forms-resources)

- New entry `fs-forms` (`FreeSynergy.Forms`, tag `v0.0.2`, asset `fs-forms-0.0.2-linux-x86_64.tar.gz`, schema 1, no icon and no `provides` yet, "Contract: draft"; the tarball holds `fs-forms` and `fs-forms-simple`).
- New entry `fs-resources` (`FreeSynergy.Resources`, tag `v0.0.2`, asset `fs-resources-0.0.2-linux-x86_64.tar.gz`, schema 1, no icon and no `provides` yet, "Contract: draft"; the tarball holds `fs-resources` and `fs-resources-simple`).

## Unreleased (unreviewed/catalog-draw-messages-packages)

- `fs-packages` tag `v0.0.18` -> `v0.0.19` (pre-release; asset `fs-packages-0.0.19-linux-x86_64.tar.gz`; other fields unchanged).
- New entry `fs-draw` (`FreeSynergy.Draw`, tag `v0.0.2`, asset `fs-draw-0.0.2-linux-x86_64.tar.gz`, schema 1, no icon and no `provides` yet, "Contract: draft").
- New entry `fs-messages` (`FreeSynergy.Messages`, tag `v0.0.3`, asset `fs-messages-0.0.3-linux-x86_64.tar.gz`, schema 1, no icon and no `provides` yet, "Contract: draft").

## Unreleased (unreviewed/catalog-make-icons-weg)

- Removed `icons/make_icons.py`; icons come from the fs-icons set (it would have overwritten `server.png` with the old CC0 drawing). `icons/README.md` shortened accordingly.

## Unreleased (unreviewed/catalog-groups-texts)

- New entry `fs-groups` (`FreeSynergy.Groups`, tag `v0.0.2`, asset `fs-groups-0.0.2-linux-x86_64.tar.gz`, schema 1, no icon yet).
- New entry `fs-texts` (`FreeSynergy.Texts`, tag `v0.0.13`, asset `fs-texts-0.0.13-linux-x86_64.tar.gz`, binary `fs-texts`, ADR 0087).
- Removed the `fs-wiki` entry (renamed fs-texts, ADR 0087); an installed fs-wiki stays installed and keeps its data folder `wiki`; the switch to fs-texts comes with `replaces` in fs-packages 0.0.19.

## Unreleased (unreviewed/catalog-zentinel)

- `fs-people` tag `v0.0.3` -> `v0.0.14` (pre-release; asset `fs-people-0.0.14-linux-x86_64.tar.gz`); description unchanged.
- New entry `zentinel` (`kind = "server"`, upstream Zentinel `26.11_2`, tag `v26.11_2`): tar.gz and debs for amd64/arm64 with signature and SHA-256,
  `provides gateway.reverse-proxy`, `schema = 2` for this package only. The 7 existing programs are unchanged.
- Wrapper tags (variant B): `v<upstream version>` for the first build, `v<upstream version>-fs<N>` (N >= 2) for further builds of our packaging. A package
  with `upstream` takes only wrapper tags, one without only `vMAJOR.MINOR.PATCH`. `tag_key` orders like rpm/dpkg (`~` < word/pre-release < end < number,
  `+build` ignored); `bump_catalog.py` never goes back from a final version to a pre-release and never mixes the two families.
- Hardening of the tag pattern: ASCII digits only (`[0-9]`, not `\d`) and `\Z` instead of `$` (a trailing newline is refused); only lower-case `-fs` is a suffix.
- Rule for `server`: offered only when the release has a signed rpm or deb (ADR 0077 section 3); otherwise skipped.
- `schema = 2` can be set per package inside `[[package]]`; the file stays at `schema = 1` for the older entries.
- Neutral server icon `icons/server.png` (MIT, own drawing of the FreeSynergy project from the fs-icons set, see `icons/README.md`; replaces the earlier CC0 icon); the icon address points to `main`, so the file exists only after the merge. 21 further programme and kind icons added to `icons/` (not referenced by an entry yet).
- Docs: `docs/format.md` and `docs/format.de.md` describe the wrapper rule, ordering, per-package schema and the server rule.
- Tests: tag table with pre-release ordering, bump test, hardening (ASCII digits, `\Z`, `v1.0-Fs2`), generator and validation tests for `zentinel`.

- `capabilities_ref` is `v0.0.21` (packages.toml, default in `scripts/catalog_check.py`, docs, example, test fixture). fs-interfaces v0.0.21 names
  `gateway.reverse-proxy`, `messages.matrix`, `messages.matrix.oidc-server` (all `planned`), so the `zentinel` entry now passes the real check.
- The test filter that hid the `gateway.reverse-proxy` error for `zentinel` is removed.
