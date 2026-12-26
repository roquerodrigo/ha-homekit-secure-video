# Code Style Guide

Style conventions for the `ha-homekit-secure-video` project. Before committing,
run `uv run ruff format --check .`, `uv run ruff check .` and
`uv run mypy` — all must exit cleanly.
`uv run pytest` (with the 90 % coverage gate) follows.

**Always read this file before adding or restructuring code.**

## Language

- Code is written in **English**: file names, class names, function names,
  variable names, dictionary keys, identifier strings.
- The conversation language with the user can be Portuguese or anything else;
  what is committed to disk stays English.
- User-facing strings live in `custom_components/homekit_secure_video/translations/{en,pt-BR}.json`
  only — never hardcoded in Python.

## File organization

- **The root of the integration holds only the modules Home Assistant looks up
  by name** (`__init__.py`, `config_flow.py`, `diagnostics.py`), plus `const.py`.
  Everything else lives in a package named after its concept:

  | Package | Holds |
  |---|---|
  | `accessory/` | the published accessory: `manager.py` (publish, withdraw, reset), `camera_accessory.py` (the HAP-python camera), `camera_recording.py`, `driver.py`, `hap_server/`, `hap_services/`, `triggers/` and `hap_compatibility/` (what HAP-python 5.2 lacks of 6) |
  | `coordinators/` | the coordinator that hands the status of the accessory to the entities |
  | `datastream/` | HomeKit Data Stream: the connection and the server, `framing/`, `messages/`, `opack/`, `sessions/` and `exceptions/` |
  | `entities/` | the base entity |
  | `ffmpeg/` | what every ffmpeg process shares: H.264 arguments, how it ends, what it says and the redaction |
  | `flows/` | the form schemas and the reservation of the port |
  | `issues/` | the repair issues of a camera, and how one is raised and withdrawn |
  | `migrations/` | one file per change of what earlier versions stored |
  | `models/` | the data types several packages share: `config/`, `diagnostics/`, `stored/`, the source profile, the status and the runtime data |
  | `notifications/` | the notification with the pairing code |
  | `offer/` | what HomeKit is offered to watch and to record, for a camera and its limits |
  | `recording/` | `configuration/` (what is offered and chosen), `encoding/` (the recorder and its supervisor), `delivery/` (`dataSend`) and `exceptions/` |
  | `source/` | the stream of a camera entity: its address, the probe, its profile |
  | `storage/` | the files kept next to the config entry |
  | `streaming/` | the live views and their ffmpeg command |
  | `binary_sensor/`, `button/`, `image/`, `sensor/` | one entity per file, and `__init__.py` with `PARALLEL_UPDATES` and `async_setup_entry` |

- **One top-level class per file, with no exceptions**: entities, models,
  TypedDicts, enums and exceptions. A platform is a package even with a single
  entity.
- Group by concept, then by kind. Split a package that starts to mix two
  subjects, and do not repeat its name in the files inside it.
- A package re-exports in `__init__.py` what the outside uses, and nothing else.
- A helper function lives in the file of the class that uses it, or in a file
  named after what it does. `type` aliases live next to the model they
  describe; the JSON ones are in `models/json_types.py`.
- **`__init__.py` of the integration package** wires the setup, the unload, the
  migration and the removal hooks and nothing else.

## Models

- A model is a **clean value**: `@dataclass(frozen=True, slots=True)` with
  fields, and at most properties that only read them. The ffmpeg commands are the
  longest example: their arguments are properties of what was negotiated.
- No conversion inside it (`from_tlv`, `to_payload`), no I/O and no Home
  Assistant. A parser reads the outside world and is the only place that knows its
  names: `source/parsers/` for ffprobe, `streaming/parsers/` for what HAP-python
  hands over, `selected_configuration_parser.py` and `message_codec.py` for the
  wire. A missing value is `None`, never 0 or an empty string.
- `TypedDict` only for what really is JSON or a `dict` of HAP-python: the entry
  data, the options, the diagnostics, the stored state and the negotiated stream.
- A secret field uses `field(repr=False)`, so printing the model never shows it.

## Entities: one class per entity

- **One class per entity.** Every entity gets its own dedicated class — never
  share a generic class parameterized by an `EntityDescription` subclass with
  callable fields like `value_fn` or `action_fn`. Encode the entity's behaviour
  directly in its class via `@property` and class-level `_attr_*` constants.
  - Don't write an `<DOMAIN><Platform>Description` subclass with a
    `value_fn` / `action_fn` field.
  - Do write `<DOMAIN><Name><Platform>` (e.g. `HomeKitSecureVideoCameraModeSensor`,
    `HomeKitSecureVideoResetPairingButton`, `HomeKitSecureVideoPairedBinarySensor`).
- The reason: each entity is a discrete contract; mixing them through a
  generic class hides the contract behind indirection and discourages per-entity
  refinement (icons, state attributes, custom logic).
- **Everything that describes an entity is declared in its class**, the icon
  included: `_attr_icon` when it is fixed, an `icon` property when it follows
  the state. Only names and state labels live elsewhere, in `translations/`,
  because each language has its own. There is no `icons.json`: Home Assistant
  needs one only for actions, triggers and conditions.

## Naming

- Classes are prefixed with `HomeKitSecureVideo`.
- Concrete platform entities end with the entity type:
  `HomeKitSecureVideoLastRecordingSensor`, `HomeKitSecureVideoPairingQrCodeImage`.
- Exception classes end with `Error`: `HomeKitSecureVideoDataStreamError`,
  `HomeKitSecureVideoOpackError`, `HomeKitSecureVideoRecordingError`.
- Private attributes / functions are prefixed with `_`.

## Typing

**Strict typing. No generics, no `Any`.** Mypy (`uv run mypy`) enforces this.

Banned: `typing.Any`, `object` as a value type, bare `dict` / `list` / `tuple` /
`set`, `dict[str, Any]`, `Mapping[str, Any]`.

Required:

- Frozen dataclasses for the models and `TypedDict` for real JSON (see "Models").
- Named `type` aliases for recursive / shared shapes: `JsonPrimitive`, `JsonValue`
  and `JsonObject` in `models/json_types.py`, `OpackValue` in `datastream/opack/`,
  `TaskFactory` in `ffmpeg/`.
- `frozenset[str]` / `tuple[str, ...]` for fixed string collections.
- `cast("TypedDictName", value)` at HA framework boundaries that hand us a
  permissive type (e.g. `entry.data` is `MappingProxyType[str, Any]`).

When narrowing an HA-provided callback signature (e.g. `async_step_user`),
mypy reports `[override]` (Liskov violation). Add `# type: ignore[override]`
with a one-line comment explaining the deliberate narrowing — see
`config_flow.py` for the canonical example.

## Properties and `__init__`

- **A fixed value is an `_attr_*` constant of the class; a value that can change
  is a `@property`.** `translation_key`, `icon`, `device_class` and `options` are
  constants. `unique_id`, `device_info`, `available` and the state are properties.
  `sensor/camera_mode_sensor.py` is the example.
- **Never assign `_attr_*` in `__init__` or in a method.** State the entity owns
  itself is a private field read by a property, such as the date of the QR code.
- When the body of `__init__` would only call `super().__init__(...)`, omit
  `__init__` entirely and let Python inherit the parent.

## What a paired HomeKit remembers

HomeKit stores the ids of the services and characteristics, and a home hub does not
negotiate a recording again. `tests/test_compatibility.py` holds what a controller
reads, and has to stay green with its fixture untouched:

- HAP-python numbers the services in the order they are added. Nothing in
  `accessory/camera_accessory.py` may be reordered, and a new service goes last.
- `add_active_to_stream_managements` looks redundant and is not: the ids it uses up
  are what the later services are numbered after.
- The offer of `offer/` for the same camera and limits may not change: the
  configuration HomeKit chose from another offer is thrown away.
- The pairing file, the recording state, the port, the pairing code and the setup id
  of an entry keep their name, their format and their value.

## Tasks and processes

- **Work that waits runs on a background task of the config entry.** Classes that do
  not know the entry take a `TaskFactory`. Never a bare `asyncio.create_task`, nor
  `hass.async_create_task` for something that sleeps: Home Assistant would wait for
  it while it starts or stops.
- A child process belongs to the one task that starts reading it, inside
  `try`/`finally`, and `async_end_process` is the only way to end one. It takes at
  most `PROCESS_END_SECONDS`, and every limit around it is longer than what it
  waits for.
- **Publishing, withdrawing and resetting share one lock**, and check inside it that
  the entry is still loaded.
- After every `await` that comes before a process is started, whoever asked may be
  gone. A live view that is opening is a task its owner can call off.
- Every attempt of the recorder that does not end with a running one is followed by
  another, whatever was raised: only a cancellation ends them. The integration of a
  camera may let any error out, so `HomeKitSecureVideoCameraSource` catches them all.
- A callback that reaches the listeners from the write of a controller or from the
  data stream is guarded where it is called: `_handle_change` of the recording.
- Setup registers what releases a resource before it acquires it, and
  `EVENT_HOMEASSISTANT_STOP` withdraws the accessory: Home Assistant does not unload
  entries when it stops.
- Never `suppress(asyncio.CancelledError)` around an `await`: it swallows the
  cancellation of the caller too. Cancel, then
  `await asyncio.gather(task, return_exceptions=True)`.

## Imports

- No `from __future__ import annotations`. Python 3.14 evaluates annotations
  only when they are read, so a name imported under `TYPE_CHECKING` needs no
  quotes. Quotes remain in `cast("Name", value)` and in the brackets of a base
  class.
- Relative imports (`from .module import …`, `from ..models import …`) are the
  convention, and `TID252` is ignored for the whole project.
- Move type-only imports into a `TYPE_CHECKING` block (Ruff `TC001`/`TC003`).
- `noqa` comments are reserved for unavoidable framework constraints (e.g.
  `# noqa: ARG001` for HA-framework callback parameters that must exist but go
  unused). Document the reason inline if non-obvious. Never silence to "make
  ruff happy" — fix the underlying code.

## Docstrings

- Every public class, function, method (including `@property`) and `__init__`
  has a docstring. Ruff enforces this via `D102`/`D107`.
- A single sentence is usually enough. Describe the *contract* or the *why*,
  not the obvious implementation.
- Module-level docstring at the top of every `.py` file.
- Avoid restating the type — the signature already does that.

## Comments

- Default to **no comments**. Add one only when the *why* is not obvious from
  the code: a hidden constraint, a workaround, a subtle invariant, or a
  deliberate type-system override.
- Never describe *what* the code does — well-named identifiers handle that.
- **No section dividers** like `# --- API payloads ---` to group related
  declarations. If a file has so many sections that you feel the need for
  visual separators, split it into multiple files instead.

## Logging

- Each module uses the package-level `LOGGER` from `const.py`
  (`LOGGER: Logger = getLogger(__package__)`); never call `logging.getLogger(...)`
  ad-hoc.
- Use **lazy `%`-formatting**, never f-strings — they force string interpolation
  even when the level is filtered:

  ```python
  LOGGER.warning("Refresh failed: %s", exception)   # ✓
  LOGGER.warning(f"Refresh failed: {exception}")    # ✗
  ```

- Levels:
  - `debug` — successful fetch summaries, every-poll diagnostics.
  - `info` — one-shot lifecycle (setup complete, reauth flow started).
  - `warning` — recoverable failures (transient API error, falling back).
  - `error` / `exception` — unrecoverable in current cycle; pair `exception`
    with caught exceptions inside `except` blocks for full tracebacks.
- **Never log the address of a camera or the key of a stream.** An address carries
  its credentials in the user info, in the query string or as a token in the path,
  and ffmpeg quotes it in its errors. Whatever may hold one goes through `redact` of
  `ffmpeg/`, with the `secrets` of the command; `read_error_lines` already does it.
  The error of somebody else goes through `describe_error`. A camera is named by its
  entity id.
- `loggers` is left out of the manifest on purpose. HAP-python writes every decrypted
  request and answer at debug level, the camera snapshots and the keys of the live
  view included, and people attach their debug log to public issues.
- HAP-python prints the pairing code to the standard output. `setup_message` is
  overridden to keep it out of the log.

## Error messages

- Format: `"Failed to <verb> <object>: <cause>"` where `<cause>` is the
  exception or a short reason. Keep them short and grep-able.
- What a controller writes comes straight off the wire. It is checked where it is
  read, and becomes `HomeKitSecureVideoDataStreamError` or
  `HomeKitSecureVideoRecordingError`: any other exception reaches the controller as
  a failed write, which the Home app reports as "unable to configure".
- Every error that reaches the user carries a `translation_key`.

## Coordinator and runtime data

- All state flows through `entry.runtime_data: HomeKitSecureVideoData`
  (`models/runtime_data.py`), never `hass.data`. It does not exist on an unloaded
  entry: a hook that can run on one checks `entry.state` first.
- The coordinator is a `DataUpdateCoordinator[HomeKitSecureVideoAccessoryStatus]`
  that polls nothing: `update_interval` is `None`, and
  `async_handle_status_change` publishes what the accessory pushes. The entities
  get their subscription and their single value from it.
- `await coordinator.async_config_entry_first_refresh()` runs during
  `async_setup_entry`, after the accessory is published.

## Config / options / issues / diagnostics

- `config_flow.py` carries the `user` and `reconfigure` steps, sharing one
  `_validate_camera` helper and the schema builder in `flows/camera_schema.py`.
- There is no options flow (see `CLAUDE.md`): the reconfigure step edits the
  streaming options too. Their fields live in `flows/streaming_options.py`, they are
  stored in `entry.options`, and new options keys go into the
  `HomeKitSecureVideoOptionsData` TypedDict in `models/config/options_data.py`.
- `issues/` raises and withdraws informational repair issues. Their id starts with
  the id of the entry, they go away with the cause, the unload and the removal of the
  entry, and none is fixable, so there is no `repairs.py`.
- `diagnostics.py` returns `HomeKitSecureVideoDiagnosticsPayload`, and only the entry
  section when the entry is not loaded. Sensitive keys go into the
  `TO_REDACT: frozenset[str]` constant, the entity ids included. The entry title is
  left out, because it is the name of the camera.

## Translations

- Two locales: `en.json` and `pt-BR.json`. `tests/test_translations.py`
  parametrizes over every locale and fails if their nested key sets or their
  placeholders diverge.
- Issue strings live under `issues.<issue_id>`; flow strings, the streaming
  options included, under `config.step.<step_id>`; entity names under
  `entity.<platform>.<key>.name`; errors shown to the user under
  `exceptions.<key>.message`. Every form field has a `data_description`.

## HACS publishing requirements

[Home Assistant Autopilot](https://github.com/marketplace/actions/home-assistant-autopilot)
validates the repository shape on every push: `hassfest`, the catalog checks of
the [Home Assistant Marketplace](https://contributors.home-assistant.io/marketplace/),
`hacs.json` and the versions it declares. The official
[HACS action](https://hacs.xyz/docs/publish/action) and
[hassfest](https://developers.home-assistant.io/blog/2020/04/16/hassfest/) also
run as jobs of their own in `ci.yml`, without `ignore` keys, because the HACS
default catalog asks for their runs when a repository is submitted. Every check
must stay green:

- **One integration per repository**, located in `custom_components/<domain>/`.
- `manifest.json` must declare `domain`, `name`, `version`, `documentation`,
  `issue_tracker`, `codeowners`. The `version` key is **mandatory for custom
  integrations** (omit it in core integrations only) and must parse as
  `AwesomeVersion` — CalVer or SemVer.
- `manifest.json` also declares `integration_type`. JSON carries no comments,
  so the choice is recorded here: this repository ships `device` because one
  config entry publishes exactly one camera as one HomeKit accessory, and that
  accessory is the single device the entry registers — `hub` is for a gateway
  exposing several, and `service` for an entry that is not a device at all.
  There is deliberately no bridge (see `CLAUDE.md`). `categories` and
  `connectivity` are how people find the integration in the Marketplace.
- `requirements` pins a library exactly, except the ones core also uses:
  `HAP-python` has a `>=` floor, and the tests run on the version Home Assistant
  pins and on the next one. See "HAP-python" in `CLAUDE.md` before either changes.
- `hacs.json` at the repo root pins the minimum HA core via the
  `homeassistant` key, always the latest release (see `CLAUDE.md`).
- Brand assets live under `custom_components/<domain>/brand/` — `icon.png`,
  `logo.png` (+ `@2x` variants) and `icon.svg`. This repository ships the Apple
  HomeKit artwork described in
  [`brand/README.md`](./custom_components/homekit_secure_video/brand/README.md).
  Home Assistant 2026.3 and later serves them from that directory, so nothing
  is registered in [home-assistant/brands](https://github.com/home-assistant/brands).
- A `README.md` at the repo root is required; HACS surfaces it as the
  integration description. Its header follows the layout below.

[Release Autopilot](https://github.com/marketplace/actions/release-autopilot) tags a release each time the
release pull request merges into `main`; HACS surfaces the five most recent
GitHub releases to users, so keep the changelog grep-able.

## README header

Every repository opens `README.md` with the title, then the badges and the
"Open your Home Assistant instance" button inside the Home Assistant
Marketplace exclusion markers, so the Marketplace page leaves them out:

```markdown
# <Title>

<!-- ha-marketplace:exclude-start -->
[![CI](https://github.com/roquerodrigo/<repo>/actions/workflows/ci.yml/badge.svg)](https://github.com/roquerodrigo/<repo>/actions/workflows/ci.yml)
[![GitHub release](https://img.shields.io/github/v/release/roquerodrigo/<repo>)](https://github.com/roquerodrigo/<repo>/releases/latest)
[![Sponsor](https://img.shields.io/badge/Sponsor-%E2%9D%A4-db61a2?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/roquerodrigo)

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=roquerodrigo&repository=<repo>&category=integration)
<!-- ha-marketplace:exclude-end -->
```

- `owner=` is always `roquerodrigo`; `repository=` is the repository name.
- `category=integration` for an integration; `category=plugin` for a Lovelace
  card repository.
- The button uses the `hacs_repository` redirect, which opens HACS before
  Home Assistant 2026.11 and the Marketplace from 2026.11 on.
- No `---` separator follows the header.
- Installation, Contributing, Trademark and License sit inside exclusion
  markers too. Visible text never links to an in-page `#anchor`: headings get
  no ids in the Marketplace.

**A private repository gets no "Open your Home Assistant instance" button.**
`my.home-assistant.io` resolves the target through the public GitHub API, so on
a private repository the button lands on something that cannot be installed.
It is the same reason the catalog checks skip those repositories. Add the
button when, and only when, the repository is made public.

## Quality scale

- `quality_scale.yaml` is **optional** and this repository does not ship one. It
  is required only when `manifest.json` declares a `quality_scale` tier — and
  then every claim in it must be honest (`done` only when the rule is actually
  implemented; use `todo`/`exempt` otherwise).
- The goal is to apply the [Bronze/Silver/Gold rules](https://developers.home-assistant.io/docs/core/integration-quality-scale/)
  that are pertinent to the integration; Platinum is an aspiration, not a
  review gate.

## Pre-commit hooks

`pre-commit` is a dev dependency (`pyproject.toml`) and `.pre-commit-config.yaml`
runs ruff format, ruff check and mypy as **local hooks through `uv run`**, so
every commit uses the exact tool versions pinned in `pyproject.toml`/`uv.lock` —
the same ones CI resolves. Never switch these to mirrored hooks
(`ruff-pre-commit`, `mirrors-mypy`): a mirrored hook carries its own version
pin that silently drifts from the project's. Install once per clone:

```bash
pre-commit install
```

The hook runs the same lint gates as CI on every commit. Skip it only on
emergency `git commit --no-verify` and immediately re-run `scripts/lint` (or
the equivalent direct commands).

## Conventional commits

All commits follow [Conventional Commits](https://www.conventionalcommits.org/),
which Release Autopilot parses to bump the version and write the release notes
and `CHANGELOG.md`:

| Type | Meaning | Bump |
|---|---|---|
| `feat` | New feature | minor |
| `fix` | Bug fix | patch |
| `perf` | Performance improvement | patch |
| `deps` | Dependency bump | patch |
| `docs` | Documentation only | none |
| `refactor` | Refactor without behavior change | none |
| `test` | Test-only change | none |
| `ci` | CI / tooling change | none |
| `chore` | Anything else (rarely) | none |

- Subject line: imperative mood, lowercase, no trailing period.
- Use scopes when useful: `fix(sensor): map non-enum interface values to None`.
- A `BREAKING CHANGE:` footer (or `!` after type) bumps the major version.

## Linting and verification

- Ruff configuration lives in `pyproject.toml` (`[tool.ruff]`) with `select = ["ALL"]`.
- Mypy configuration lives in `pyproject.toml` (`[tool.mypy]`). Run both with
  `uv run ruff check .` and `uv run mypy`.
- After every change run `uv run ruff format --check .`, `uv run ruff check .`,
  `uv run mypy` and `uv run pytest`.
  Both gates mirror CI. `scripts/lint` is a thin wrapper that only chains
  these four commands — running it or running the commands directly is
  equivalent; the wrapper exists so CI, docs and local habits share one
  source of truth.
- Tests live in `tests/`, mirroring the production layout. `installation.py` sets an
  entry up with only the network, the camera and ffmpeg replaced: prefer it for
  anything about lifecycles. `fake_ffmpeg.py` is a real child process, so a test can
  tell whether one was left behind. The 90 % coverage
  gate (`pyproject.toml`, `[tool.pytest.ini_options]`) prevents untested code
  from sneaking in. When a test
  exercises a state that is impossible under the new types, update or remove
  it — never weaken the type to satisfy the test.
