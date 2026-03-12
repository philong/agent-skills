---
name: dependency-updates
description: Update project dependencies in any ecosystem (npm, Gradle, Maven, Python, Cargo, Go, ...), one confirmed commit at a time. Use this skill when the user wants to update, upgrade, or check for newer versions of project dependencies. Triggers on `/dependency-updates [patch|minor|major] [libraries...]`.
---

# Updating Library Dependencies

## 1. Set the rules

### From the user's request

- **Scope:** `patch` (default), `minor` (patch + minor), or `major` (everything).
- **Libraries:** if any are named, update only those.
- **Exclusions and forced versions:** apply any the user gives.
- **URLs:** use them as changelog sources.

### From the project

Project rules override newer versions found in step 2. Look for them in:

- Agent and contributor docs (`AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`): version ceilings, excluded libraries, platform constraints (e.g. a required language or framework version).
- Comments next to version declarations. A comment saying a version is held back is a rule.
- Update bot configuration (`renovate.json`, `.github/dependabot.yml`): ignored packages and groups.

If the user and the project disagree, point it out and ask.

### Conventions

- **Commits:** follow the style of recent dependency commits (`git log`).
- **Changelog:** check whether the project keeps one (`CHANGELOG.md`, or a folder of entries such as `changelogs/unreleased/` or `.changeset/`) and whether past dependency updates were recorded in it. If not, skip every changelog step below.

## 2. Find updates

Detect the package manager from its manifest and lock files. Prefer an update command the project already defines; otherwise:

| Ecosystem | Command |
| --- | --- |
| npm / pnpm | `npm outdated` / `pnpm outdated` |
| Gradle | `./gradlew dependencyUpdates --no-parallel` (needs the `com.github.ben-manes.versions` plugin) |
| Maven | `mvn versions:display-dependency-updates versions:display-plugin-updates` |
| Python | `uv tree --outdated`, `poetry show --outdated`, or `pip list --outdated` |
| Cargo | `cargo update --dry-run --verbose` |
| Go | `go list -m -u all` |
| Ruby | `bundle outdated` |
| PHP | `composer outdated --direct` |
| .NET | `dotnet list package --outdated` |

For anything else, use the ecosystem's equivalent. If the tool is missing, ask before adding a plugin or package to the project.

Then filter the report:

- Keep direct dependencies only, unless the user asks for transitive ones.
- Drop pre-releases, unless the project already uses one for that library.
- Apply the scope and the rules from step 1. If the latest version is out of scope, look for the newest one that is in scope.

**If nothing is left, say so and stop.** Otherwise, show the list (library, current version, new version) before starting.

## 3. Update, one library at a time

Repeat for each library. Never combine unrelated libraries in one commit. Libraries released together (same project, or versions that must match) count as one update, e.g. `react` + `react-dom`, or all Hibernate modules.

### 3.1. Locate the version

Find where the version is declared: manifest, version catalog, shared properties, or a hardcoded value in a submodule. Check that it isn't declared in several places.

### 3.2. Investigate (minor and major only)

Find the library's changelog or migration guide, and list the breaking changes that affect this project's code. Work out the code changes they need.

### 3.3. Word the change

- **Upgrade** for major/minor changes: `Upgrade Foo from 1.2.3 to 1.3.0`
- **Update** for patch changes: `Update Foo from 1.2.3 to 1.2.4`

The project's own commit style wins if it differs.

If the project keeps a changelog, check for an unreleased entry about this library:

- **Entry exists:** change only its "to" version. **Never change its original "from" version**, since users upgrade from the last release. Pick upgrade/update from the entry's full range, so its wording can differ from the commit's.
- **No entry:** add one in the project's format. For major/minor upgrades, briefly describe significant changes.

Leave unrelated content and whitespace alone.

### 3.4. Ask for confirmation

```
**Update**: [library] [from] → [to]
**Commit message**: [message, plus description if there are breaking changes]
**Breaking changes**: [those affecting this project and the planned code changes, or none]
**Changelog**: [file, new or existing, and entry; omit if the project has none]

Proceed and commit?
```

If the user declines, skip to the next library.

### 3.5. Apply and commit

1. Change the version, and make any code changes needed.
2. Regenerate the lock file with the package manager. Never edit it by hand.
3. Update the changelog, if there is one.
4. Run the project's build and tests. If they fail and you can't fix it, don't commit: report the failure, the breaking change behind it, and what fixing it would take.
5. Commit only the files belonging to this update.

## Build tool updates

Treat an update of the build tool or package manager itself as its own update, with the same confirmation, and use its official upgrade command. For the Gradle wrapper, run it twice so the wrapper files are regenerated by the new version:

```sh
./gradlew wrapper --gradle-version=<new-version> && ./gradlew wrapper
```

## Finish

List what was updated, what was skipped and why, and any newer versions left out of scope.
