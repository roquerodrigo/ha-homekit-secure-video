# CLAUDE.md

Guidance for Claude Code (claude.ai/code) agents working in this repository.

## Always read `CODE_STYLE.md` first

Before creating, renaming or restructuring any file/class/function, **read [`CODE_STYLE.md`](./CODE_STYLE.md)**. It is the single source of truth for conventions: language, file organisation, naming, typing, properties vs `__init__`, imports, docstrings, comments, tasks and processes, issues/diagnostics layout, translations, lint workflow.

For user-facing topics (features, configuration, entities, troubleshooting), see [`README.md`](./README.md); for the development setup, the check commands and the pull request workflow, see [`CONTRIBUTING.md`](./CONTRIBUTING.md).

This file adds only the verification workflow, the architectural reasoning that is not obvious from `CODE_STYLE.md`, and what is and is not implemented.

## Project status

Each config entry publishes one Home Assistant camera as a standalone HomeKit accessory: it pairs with the Home app, serves live video and audio over SRTP, answers snapshot requests, reports a motion trigger and, when a doorbell sensor is linked, doorbell presses.

**Secure Video recording is implemented** end to end: the accessory publishes `CameraRecordingManagement`, `CameraOperatingMode` and `DataStreamTransportManagement`, negotiates a recording configuration, keeps a prebuffer of fragmented MP4, and delivers recordings over the `dataSend` protocol when the motion trigger fires.

Recording can only be exercised against a real Apple home hub (HomePod or Apple TV) with an iCloud+ plan that has a free camera slot; without one the Home app never offers "Stream & Allow Recording". Everything below the hub is covered by tests: `tests/test_recording.py` is a simulated hub that verifies its pairing, negotiates, connects and records from a real child process, `tests/test_wire.py` is everything else a controller does over that connection, and `tests/test_compatibility.py` holds what a paired controller reads.

Protocol references worth keeping at hand: `homebridge/HAP-NodeJS` (`src/lib/datastream/`, `src/lib/camera/RecordingManagement.ts`), `bauer-andreas/secure-video-specification`, and `koush/scrypted` (`plugins/homekit/src/types/camera/camera-recording.ts`).

## Verification workflow

**After every code change, always run lint then tests, in that order, before declaring the task done.** `scripts/lint` chains the four commands — `ruff format --check`, `ruff check`, `mypy` and `pytest`, all configured in `pyproject.toml`. `pytest` enforces a **90 % coverage gate** (`--cov-fail-under`). Both gates mirror CI (`.github/workflows/ci.yml`); skip only when the change literally cannot affect lint or tests (e.g., README-only edits).

## Bumping the Home Assistant version

The integration runs on the latest stable Home Assistant, and `tests/test_versions.py` keeps its version equal in three places:

1. `pyproject.toml` `[dependency-groups] dev`: `homeassistant==<X.Y.Z>`;
2. the test harness beside it, `pytest-homeassistant[bluetooth]==<X.Y.Z>`, which Home Assistant publishes with the same number;
3. `hacs.json`: `"homeassistant": "<X.Y.Z>"`, the minimum the user needs.

Dependabot proposes the first two together; push the third to its branch. `HAP-python`, `ha-ffmpeg` and `PyTurboJPEG` follow the versions Home Assistant pins, which the same test checks. `pytest` and `pytest-asyncio` are not pinned directly: the harness pins them.

### HAP-python

**The integration runs on two versions of it**, because Home Assistant pins the library and updates by itself: 5.2.0 up to 2026.12, 6.0.1 from 2027.1 on. The code is written for 6, whose delegates answer what a controller reads and writes and whose handles say which connection it came over. `accessory/hap_compatibility/` is what it takes to run on 5.2 as well, and looks for what 6 has instead of comparing versions. The one thing outside it that a single version uses is `_answer_accessory_read` in `accessory/driver.py`, which is for 6 and stays.

When `hacs.json` asks for 2027.1:

1. delete `accessory/hap_compatibility/` and `tests/accessory/test_hap_compatibility.py`;
2. import `Characteristic` from `pyhap.characteristic`, `CharacteristicDelegate` from `pyhap.delegates` and `HapStatusError` from `pyhap.errors`, in `accessory/hap_services/` and in the tests;
3. keep only the side of 6 of the `hasattr` checks in `tests/builders.py` and `tests/test_compatibility.py`;
4. delete the `tests-hap-python-6` job, and what this section and `CONTRIBUTING.md` say about 5.2.

The lock has the version of the minimum Home Assistant. Run the suite on the other one too:

```bash
uv run --with 'HAP-python[QRCode]==6.0.1' pytest
```

**A delegate answers without waiting for anything.** HAP-python 5.2 needs the answer inside the call, and 6 cancels one that takes too long. Work that waits goes to a task of the entry.

**A new version of HAP-python is a change to what a paired HomeKit sees, and to what this integration overrides.** Check, against its source:

- `tests/test_compatibility.py`, with the fixture untouched: the ids, the order and the offers;
- `tests/test_pairing_file.py`: the file with the pairing is the same byte for byte in both versions, the configuration version and the hash of the accessory included. A hash that differs would make every controller read the accessory again;
- `tests/test_wire.py` and `tests/test_recording.py`: a controller that verifies its pairing over a real connection, and does everything HomeKit does;
- `accessory/hap_server/`: `HAPServer.async_start`, and `HAPServerProtocol.connection_made`, whose request handler becomes ours;
- `accessory/driver.py`: 6 leaves out of `/accessories` the value of a characteristic whose read fails, and `_answer_accessory_read` keeps the stored one;
- `accessory/manager.py`: `async_start` of 6 waits until the mDNS record is announced, so a start interrupted there has a record to withdraw. `mdns_service_info` tells;
- `AccessoryDriver.derive_session_key`, `Camera.start_stream`, `stop_stream`, `set_streaming_available` and `Accessory.setup_message`.

## Architecture

### One accessory per entry, never a bridge

HomeKit does not accept cameras behind a bridge, so each entry runs its own `AccessoryDriver` in accessory mode, on its own port, with its own pairing code and mDNS advertisement. The core `homekit` integration reaches the same conclusion for cameras. `config_flow` reserves the lowest port in `FIRST_HAP_PORT..LAST_HAP_PORT` that no other entry holds and that binds cleanly, and stores it in `entry.data`.

### Nothing is polled

The accessory is local and pushes its own changes, so the coordinator runs with `update_interval=None`. `HomeKitSecureVideoAccessoryManager` keeps a list of status listeners; `HomeKitSecureVideoAccessoryDriver` fires them on pair/unpair and the camera accessory fires them when a live view or a recording starts or ends, or HomeKit writes a setting. The coordinator's listener calls `async_set_updated_data`. `_async_update_data` still exists so `async_config_entry_first_refresh` has something to read at setup — it returns the manager's current status. The coordinator is kept because it is what gives the entities their subscription and one value to read; replacing it would take more code than it saves.

### Pairing state on disk

`pyhap` persists the accessory's key material itself. The file lives at `.storage/homekit_secure_video.<entry_id>.state`, mirroring what the core `homekit` integration does. `async_remove_entry` deletes it, and the "Reset pairing" button stops the accessory, deletes the file and starts it again, which drops every paired controller. The pairing code and setup id are *not* regenerated — they are pinned on the config entry (see below), so the QR code and the pairing notification stay valid for pairing again.

### Nothing acquired survives its owner

Publishing takes a listening socket for the data stream, the reserved HAP port, an mDNS record and ffmpeg processes, and it can fail at any step: the camera's own integration not having come up yet is routine on a restart. **Home Assistant does not call `async_unload_entry` for an entry that never reached `LOADED`, nor for any entry when it stops.** So:

- `_async_publish` withdraws what it took before it raises, on a cancellation too;
- `async_setup_entry` registers `accessory_manager.async_stop` with `entry.async_on_unload` *before* it starts, which is the hook Home Assistant runs in the failed-setup path;
- `EVENT_HOMEASSISTANT_STOP` calls `async_shut_down`, which calls off an accessory that is still being published, withdraws it and tells nobody: a camera that is still paired must not be recorded as unpaired on every restart, and an issue the user ignored must stay ignored.

**One lock covers publishing, withdrawing and resetting the pairing.** Two accessories of an entry would share a port and an identity. The reset checks inside the lock that the entry is still loaded, and again before it publishes: a reload that starts meanwhile only waits for the lock, and publishes on its own.

**Every step of the withdrawal is bounded, and the bound is longer than what it waits for.** The accessory goes first and by itself, because HAP-python only gets to it after it withdrew the mDNS record. The live views end together, so eight that ignore the request take as long as one. `async_end_process` ends a process in at most `PROCESS_END_SECONDS`, and at once when its caller is cancelled.

**A process belongs to the task that reads it.** `HomeKitSecureVideoRecorder`, `HomeKitSecureVideoLiveView` and the probe all run it inside `try`/`finally`, so stopping one is cancelling its task and waiting. What is still resolving the stream source has no process yet: the supervisor cancels its tasks, and a live view that is opening is called off by whoever closes it. HAP-python marks the slot as taken when `start_stream` returns, so closing waits for that answer first; otherwise the slot would be freed and then taken for good.

### A driver that never started is taken apart by hand

pyhap's `AccessoryDriver.async_stop` assumes a driver that started: it unregisters an mDNS service that was never registered and cancels a connection cleanup that was never scheduled, so calling it after `async_start` failed (port in use, say) raises `AttributeError` and replaces the `OSError` that `async_setup_entry` maps to `ConfigEntryNotReady`. The manager therefore records whether the driver started; when it did not, it closes the HAP socket only if it was opened.

### What runs in the executor

`AccessoryDriver.__init__` builds a `pyhap` `Loader` that reads JSON off disk, and `add_accessory` reads or writes the persist file. Both go through `async_add_executor_job`; the rest of the lifecycle is async.

### Types at the edge of HAP-python

HAP-python hands us permissive dicts at two boundaries: the negotiated stream and the stream session. Both are typed where they arrive (`streaming/negotiated_stream.py`, `streaming/stream_session_info.py`), and `streaming/parsers/` turns the first into a frozen model whose keys never show up in a `repr`.

### Config flow surface

- `async_step_user` — camera selection; rejects a camera without `CameraEntityFeature.STREAM`, sets unique_id from the camera entity id (which is what enforces one camera per entry), reserves the port.
- `async_step_reconfigure` — the only editor an entry has: camera, motion trigger, doorbell sensor and streaming options together. Changing the camera moves the entry's unique id with it and keeps the port and pairing, so the accessory does not have to be added to the Home app again; a camera another entry already publishes is rejected on the field. The motion sensor is offered as a `suggested_value`, never a `default` — a default is re-applied on submit, which makes the field impossible to clear.

### One editor, no options flow

**There is deliberately no options flow.** Two screens for one entry — "Configure" holding the streaming knobs and "Reconfigure" holding the camera — is what users actually trip over: they open one, do not find the field they came for, and conclude it does not exist. `async_get_options_flow` is therefore not implemented, `supports_options` is `False`, and the reconfigure step is the whole editor.

`flows/streaming_options.py` owns the schema fields for `max_width`, `max_height`, `max_fps`, `reencode` and `stream_audio`, plus `as_numbers` (the dropdowns hand back strings) and `STREAMING_OPTION_KEYS`. The reconfigure step splits its submission on that set and writes those keys to `entry.options` and the rest to `entry.data` — the storage split survives, only the second screen is gone. The size caps filter `SUPPORTED_RESOLUTIONS` and `RECORDING_RESOLUTIONS` (or their `SQUARE_*` counterparts, for a square source) before either is advertised; the frame-rate cap clamps them instead (see below).

**No update listener either.** `async_update_reload_and_abort` already reloads the entry; an `add_update_listener(async_reload_entry)` on top of it republished the HAP accessory twice for every change, which a paired controller sees as the camera dropping out and coming back.

### Live streaming

`camera_accessory.start_stream` hands the request to `HomeKitSecureVideoLiveViews`, which resolves the address through its `HomeKitSecureVideoCameraSource` and runs one ffmpeg per view. The live views and the recorder each take their source from outside, so nothing assumes that both read the same camera. The live command follows the same `reencode` option as recording and re-encodes by default; copying is what the option turns on, and it only rewrites an over-spec H.264 level in the stream header. Video codec profiles and levels must be passed to `pyhap` as the `bytes` values from `pyhap.camera.VIDEO_CODEC_PARAM_*_TYPES`; plain ints blow up inside `pyhap.tlv.encode`.

**The frame-rate cap clamps what is advertised; it must never filter it.** Every entry in `SUPPORTED_RESOLUTIONS` (`offer/catalogue.py`) but the Apple Watch one carries 30 fps, so dropping the ones above the cap leaves a single 320x240 entry — or an empty list, which pyhap encodes as a camera advertising no resolution at all, with no error anywhere.

Live audio is a **second output of the same ffmpeg process**, on the port and SRTP key HomeKit negotiates separately from video, encoded with `libopus` at the negotiated sample rate, bitrate, channel count and packet time. It is emitted only when the probed source actually has an audio track and HomeKit picked Opus — mapping a track that is not there makes ffmpeg refuse to start.

**Only Opus is advertised.** The Home Assistant ffmpeg build has no `libfdk_aac`, and the native `aac` encoder cannot produce AAC-ELD, so offering AAC-ELD would let HomeKit negotiate a codec this integration cannot encode. The same applies to recording: `SupportedAudioRecordingConfiguration` offers AAC-LC alone, because a hub that selected AAC-ELD would have every recorder start die on `Profile not supported`. And libopus refuses the 30 ms packet time HomeKit may negotiate for live audio (it takes 20, 40 or 60), so the live command snaps it to the largest accepted value below it — a rejected frame duration kills the whole live ffmpeg, video included.

### HomeKit Data Stream

`datastream/` is a from-scratch implementation of the transport HAP-python does not have. The pieces, in the order a session goes through them:

- `accessory/hap_services/data_stream_transport.py` handles the `SetupDataStreamTransport` write: it validates the request, derives the session keys and answers with the listening port plus the accessory's key salt. What is stored for a later *read* deliberately omits the salt; HAP-python 6 answers the controller that wrote with its own answer again, salt included, and the others with what is stored.
- `sessions/key_derivation.py` derives both directions with HKDF-SHA512 over the HAP session secret, which `AccessoryDriver.derive_session_key` never hands out, salted with `controller_salt + accessory_salt` and separated by the info strings `HDS-Read-Encryption-Key` / `HDS-Write-Encryption-Key`.
- `framing/` frames the wire: `type(1) || length(3, big-endian)` as the AAD, ChaCha20-Poly1305, 16-byte tag, and a per-direction little-endian nonce counter. **A failed decryption must not advance the nonce** — that is what lets an unidentified connection try the same frame against every prepared session.
- `opack/` is Apple's binary format, and `messages/` what it carries. Its decoder resolves back-references (tags 0xA0-0xCF) by index into every scalar seen so far; the encoder never emits them, because HAP-NodeJS's writer and reader disagree on whether booleans count toward that index.
- `connection.py` / `server.py` accept the TCP connection, identify which prepared session it belongs to, require `control`/`hello` as the first message and route the rest to handlers registered per protocol and topic.

Two things that will bite whoever touches this:

- **Bind the data stream server to one address.** Left to itself `create_server(port=0)` opens one socket per address family, each on a *different* ephemeral port, and the port handed to the controller matches only one of them.
- **`prepare_session` is synchronous.** The delegate that answers the setup does not wait (see "HAP-python"), so the listening socket has to already exist.

### Recording

`recording/` holds everything below the HomeKit services:

- `configuration/supported_configuration_encoder.py` builds the three "supported" TLVs; `configuration/selected_configuration_parser.py` parses the one HomeKit writes back. That parser is fed straight from the wire, so it turns pyhap's unchecked `IndexError` into a reportable error.
- `encoding/recorder.py` runs one persistent ffmpeg while recording is enabled, feeding `prebuffer.py` — the seconds *before* a trigger, which is the whole point of Secure Video. The window keeps 2.5× what HomeKit negotiated, because fragments keep arriving while an earlier recording is still being delivered.
- `encoding/recorder_supervisor.py` keeps it running exactly while HomeKit wants recordings.
- `encoding/fragmented_mp4.py` splits ffmpeg's output into the `ftyp`+`moov` initialization segment and the `moof`+`mdat` fragments. A trailing `mfra` box only exists when the input was a file; live sources never produce one.
- `delivery/recording_deliveries.py` answers what the hub asks for, and `delivery/recording_session.py` implements `dataSend`: it answers `open`, streams the initialization segment, the prebuffer and then live fragments in ≤262144-byte chunks, and keeps going until the hub closes the stream. The **hub** ends a clip, a few seconds after it sees the motion end; this side marks `endOfStream` only at the recording ceiling or when the camera stops sending (see below).

**What HomeKit negotiated has to survive a restart.** A hub remembers the negotiation and does not repeat it on every connection: reconnecting to an accessory that came back empty, it writes `Active` = 1, reads `SelectedCameraRecordingConfiguration`, gets the failure, subscribes, and never writes a configuration again — recording stays off with nothing above DEBUG but pyhap's one-line error per read (issue #19, on iOS/tvOS 27 hubs; older hubs re-negotiate from the `Supported*` values on every connection, which is why it went unnoticed at first). `storage/recording_state_store.py` therefore keeps the selected configuration, both `Active` flags and the three operating-mode switches in `.storage/homekit_secure_video.<entry_id>.recording`, exactly what HAP-NodeJS's `RecordingManagement.serialize` persists, and the manager restores it before publishing the accessory. The selected configuration is only taken back while the offer it was selected from is unchanged — `HomeKitSecureVideoEncodedOffer.fingerprint` is the digest the state carries — and the whole file goes with the pairing: "Reset pairing" and entry removal delete it. The state also carries the source profile the offer was built from, and `HomeKitSecureVideoCameraSource` falls back to it when the camera has a stream but does not answer the probe: an unanswered probe would otherwise turn the offer into the full catalogue at 30 fps, change the fingerprint, and discard the negotiation the hub expects to find.

**Nothing but this accessory can be relied on to end a recording.** Every path that marks a session closed — the acknowledgement, the hub's `close` — belongs to the home hub, while every way a delivery ends on its own (the recording ceiling, a fragment timeout) does not. A session left in flight is not merely leaked: `_rejection_for` answers `BUSY` to every later `dataSend/open`, so one lost acknowledgement stops the camera recording until the entry is reloaded, with nothing above DEBUG in the log. Three things close that hole and all three are load-bearing: the delivery waits `recording/delivery/constants.py`'s `CLOSE_TIMEOUT_SECONDS` for the hub and then closes the stream itself, the delivery task releases the session in a done-callback whatever it ends on, and the data stream server notifies registered listeners from `connection_lost` so a recording whose connection died is released with it.

**A recorder that cannot keep up with real time delivers clips the hub throws away.** ffmpeg has to produce a fragment of negotiated footage in less than the wall-clock time that footage covers; below 1x, the media it emits falls further behind the hub's clock with every fragment, and the hub silently keeps none of them. Nothing about this looks wrong from here: the fragments are well formed, the keyframes land on the boundaries, the delivery completes, and no error is logged or shown in the Home app. Measure it before suspecting anything else — time the gap between `moof` boxes and compare it with `fragment_milliseconds`. The cause is normally an over-sized re-encode: one camera sending 640x480 at 10 fps, upscaled to the 1080p at 30 fps HomeKit had negotiated, ran at 0.70x and never produced a single stored recording, while two cameras re-encoding from larger sources on the same host ran at 0.92x and recorded fine. Capping that entry's resolution and frame rate is what fixes it — the limits of the entry narrow what is advertised, so HomeKit negotiates something the host can actually sustain.

**A clip must end on a fragment that carries footage.** The `endOfStream` marker is a flag on a `dataSend/data` event, so it needs a fragment to ride on — and the hub discards the whole recording, answering `UNEXPECTED_FAILURE` within milliseconds, when that flag arrives on a packet whose `dataTotalSize` is zero. Delivery therefore always holds one fragment back: the recording can only be ended on a fragment already in hand, never at the moment the next one fails to arrive. Getting this wrong fails every single recording while leaving the negotiation, the transport and the ffmpeg side looking perfectly healthy — the log shows fragments going out, the Home app shows no error, and the clip simply never appears.

**The hub ends a clip; an end of stream from this side is not acknowledged.** Once `MotionDetected` goes false the hub closes the stream with `NORMAL` about 4 s later (3.4–4.1 s over every such close measured). An `endOfStream` sent on the end of the motion is ignored instead: with the acknowledgement window raised to 60 s, 15 clips ended that way got no acknowledgement at all, even when the hub had seen the motion end seconds before, and the hub closed each one with `TIMEOUT` 15–17 s later, while every clip left open was closed with `NORMAL`. The integration used to end clips itself, one negotiated fragment after the trigger cleared, which raced the hub's own close; a motion sensor that flickers on and off lost that race on most clips (81 of 91 in three hours on one camera). An older measurement, with hubs on earlier software, saw those clips acknowledged, so the hub's behaviour has changed and should be measured again before ending clips from this side. This matches what `koush/scrypted` does: it never ends a clip on motion, only on its duration ceiling. The motion listener stays a `@callback`: without it Home Assistant runs it in an executor thread, and the characteristic it updates belongs to the event loop.

**Nothing guarantees the trigger will ever clear.** `always_on_motion` never lowers `MotionDetected` at all, and a linked sensor can stay on longer than `MAX_RECORDING_SECONDS`, so the ceiling and the fragment timeout are ordinary endings, not failure paths. Both have to produce a well-formed end of clip, or continuous recording never delivers anything. The hub does not acknowledge a clip ended by the ceiling — the trigger is still on, so the hub still sees motion; it closes the stream after this side does and opens the next one — so that missing acknowledgement is logged at DEBUG; a clip that ran out of fragments and was not acknowledged still warns, with the fragments and bytes it delivered.

**Nothing may hold the recorder lock indefinitely.** `HomeKitSecureVideoRecorderSupervisor` serialises every start and stop under one lock, and resolving the source, probing it and ending ffmpeg all run inside it, so a single await that never returns there stops the camera recording for good: `_rejection_for` then answers `INVALID_CONFIGURATION` to every `dataSend/open` at DEBUG, the hub retries thousands of times a minute, and each retry used to queue another task behind that lock until the process ran out of memory. Both halves are load-bearing — every wait is bounded (the camera telling its address, and the one after `kill()`, since a lost exit notification is enough to hang it), and `request_sync` coalesces the storm into one pending synchronisation. That same storm arrives as writes, not just as requests: the hub rewrites `SelectedCameraRecordingConfiguration` with the value it already chose hundreds of times a minute, so an identical write returns before it announces anything — announcing it republishes every entity of the entry behind the coordinator.

**A recorder that dies is invisible unless it says so.** `read_segments` simply stops yielding when ffmpeg exits — which `-shortest` guarantees for a camera that reboots — and a request arriving with no recorder running is rejected before a session exists, so nothing re-synchronises on its own. The recorder reports the end of its stream and the supervisor starts it again with an exponential backoff, resetting after a run long enough to count as working — either when a run ends having lasted, or from `_async_confirm_health`, which counts a run that is *still going* after `HEALTHY_RUN_SECONDS`. **An attempt that never gets to ffmpeg counts too**: a camera that is unavailable when the restart comes, or that has no address yet, schedules the next one like any other failure. For the same reason the recorder is restarted when the negotiated configuration or the audio setting it was spawned with stops matching: both are read once, when ffmpeg starts.

**The end of the output is not the end of the process.** ffmpeg can stop producing fragments while it is still alive, so `_async_run` ends the process itself and only then reads the exit code: read at the moment the pipe closes, `returncode` is still `None` nine times out of ten, and the log line that is supposed to explain why a camera stopped recording says nothing. Worse, a process that is never waited for keeps `is_running` answering `True`, and `_rejection_for` then accepts `dataSend/open` against a recorder that has nothing left to send — the hub gets a clip that runs out of fragments and is never acknowledged, once a minute, for as long as the camera stays down. ffmpeg's stderr is kept for the same reason: it is a `PIPE` drained into a small ring buffer, because the last thing it wrote is the only account of what went wrong. `async_end_process` returns what was still in the pipe.

**A recorder that is alive is not a recorder that is working.** A camera that loses power sends no FIN and no RST, and ffmpeg only reads from its RTSP socket, so the kernel has nothing to retransmit and no keepalive to fail: the connection stays `ESTABLISHED` and ffmpeg waits on it forever, keeping `is_running` answering `True`, long after the camera came back. The hub then opens a recording every few minutes, gets the stale prebuffer, runs out of fragments, and stores nothing, while the live view works, since each live stream opens its own connection, and the last-recording sensor keeps advancing. The proof is `ss -tin 'dport = :554'` showing `lastrcv` growing on the recorder's socket. `_async_read_segments` therefore holds ffmpeg to `STALLED_OUTPUT_SECONDS` between segments and takes the ordinary restart path when it goes over. This lives on the output rather than in ffmpeg's RTSP `-timeout` because it also covers a source that is not RTSP, and a connection that stays up with no media on it.

**A camera that does not answer the probe must not be asked again on every start.** `HomeKitSecureVideoCameraSource.async_has_audio` re-probes only a profile whose probe failed, and each of those costs up to `PROBE_TIMEOUT_SECONDS` under the recorder lock, with the hub waiting. A failed answer is therefore kept for `PROBE_RETRY_SECONDS`, and a successful one replaces the profile for good — which also gives the level, the size and the frame rate to everything else that reads it.

**HAP-python does not give a standalone accessory everything HAP requires.** Its absence is invisible in the logs — the controller simply treats the accessory as incomplete and refuses to configure it. `ProtocolInformation` (service `A2`) with `Version` = `1.1.0` is added by hand in `accessory/hap_services/protocol_information.py`: HAP-python adds its own only to an accessory created with an id, which a standalone one gets later.

**`add_active_to_stream_managements` looks redundant and must stay.** HAP-python publishes `Active` on every `CameraRTPStreamManagement` by itself, and ignores a second one. The eight ids handed out to the second ones stay used up, though, and every later service, recording included, is numbered after them. A paired HomeKit knows the services by those numbers.

**When stuck, diff against a working accessory instead of guessing.** `Controller` from `aiohomekit` (already in Home Assistant) pairs with any unpaired accessory and dumps its full description; comparing services and characteristics against ours turned a long guessing streak into three concrete findings in one pass. The accessory has to be unpaired first, and the dump script should remove its own pairing afterwards.

**Reading `SelectedCameraRecordingConfiguration` before one is negotiated must FAIL.** Answering an empty value with a success status tells the controller a configuration is already in place — an empty one — so it never writes the one it was about to select, and the Home app reports the generic settings error. The reference implementation throws `SERVICE_COMMUNICATION_FAILURE` there, which is also what HAP-python answers when a delegate raises. `/accessories` is the exception: there the stored value is served, empty or not.

**The caps are a ceiling on the camera, not a target.** `max_width`, `max_height` and `max_fps` are worded as maxima and must behave as maxima: `offer/limits.py` narrows the advertised offer to what the camera actually sends before the caps are applied, because anything advertised above that can only be honoured by upscaling or by duplicating frames — an encode proportional to pixels and frames that carry nothing new. One camera sending 640x480 at 10 fps, advertised at 1080p30, cost a whole core doing exactly that.

**HomeKit only negotiates a frame size it already knows.** The narrowing stops at the catalogue: offered its own 896x512, a camera left `SelectedCameraRecordingConfiguration` unwritten and never recorded again, while the 1920x1080 camera beside it carried on — no error anywhere, `selected_configuration` simply stayed `null`. A camera smaller than every entry is therefore offered the smallest entry *alone*, so the upscale is the least the catalogue allows rather than whatever HomeKit would have picked. The frame rate has the same kind of constraint, below.

**The recording offer only carries 15 or 30 fps.** A camera advertising its own 10 fps left `SelectedCameraRecordingConfiguration` unwritten and recorded nothing; the same camera at 15 fps recorded normally. A 1920x1080 camera advertising its own 20 fps did the same — freshly paired, the hub wrote `Active` = 1 on every motion event, re-read the `Supported*` values and never selected, while an identical camera beside it, capped at 15 fps, recorded all along. `RECORDING_FRAME_RATES` therefore rounds the camera's rate down to one a hub is known to take, and raises only a camera slower than all of them — the one place duplicated frames cannot be avoided. In copy mode the camera keeps sending its own rate whatever was negotiated, which the hub accepts. The live offer is not affected: it streams at 20 fps without complaint.

**HomeKit takes 16:9 and square frames, so a 4:3 camera is pillarboxed and that is the end of it.** This was tried and reverted, and the attempt is worth knowing about: `RECORDING_RESOLUTIONS` grew a 4:3 pair and the offer was narrowed to the shape matching the camera, so a 640x480 camera was offered 640x480 alone — one entry, 4:3, at a frame rate already known to work. The hub left `SelectedCameraRecordingConfiguration` unwritten and the camera recorded nothing, while the 16:9 cameras beside it carried on. Removing and re-adding the camera in the Home app did not help; only the still image came back. **The live side fails worse.** `SUPPORTED_RESOLUTIONS` has exactly one 4:3 entry — the 320x240 the Apple Watch asks for — so narrowing by shape leaves a camera advertising nothing but a thumbnail, which is the same trap the frame-rate cap is warned about above. Both offers must stay 16:9 for every shape but square; the black bars are the price.

**Square is the exception, and it is offered as a whole catalogue, never mixed in.** `catalogue_for_source` swaps in `SQUARE_SUPPORTED_RESOLUTIONS` and `SQUARE_RECORDING_RESOLUTIONS` for a source within 5% of square, typically a video doorbell. A hub recorded a square doorbell at 1080x1080, and the live side keeps four square sizes plus the Apple Watch 320x240, so neither offer collapses to a thumbnail. A source of unknown shape keeps the 16:9 catalogues: adding the square entries to every camera would double the recording offer, which is what the next paragraph warns against.

**A hub reuses the configuration it has cached.** It may write back a configuration that is no longer in the offer — one camera kept 15 fps after the accessory narrowed its advertisement to the source's 10 — so a changed offer does not take effect until the hub renegotiates on its own.

**Offer HomeKit little, not much.** The controller picks one configuration out of what the accessory advertises, and it fails to pick at all when offered too many: recording advertises exactly two resolutions (`RECORDING_RESOLUTIONS`) and a single audio sample rate, matching what Scrypted narrowed its own offer to. A too-wide offer surfaces in the Home app as a generic "error updating this setting" on **any** mode change — not just recording — with every HAP write answered `204 No Content`, so the log gives no hint.

**Whatever follows `HomeKitCameraActive` must follow it in both directions.** The linked motion sensor's `StatusActive` mirrors it; updating that only when the camera is switched *off* leaves the sensor inactive forever, and HomeKit then refuses to switch the camera back on — it writes the new mode, waits about 13 seconds for the accessory to look usable, and reverts. Same generic Home app error, same silent HAP log.

**`FirmwareRevision` must be set and shaped like `x[.y[.z]]`.** HAP-python leaves it empty unless `set_info_service` is given one, and a controller then re-reads it in a loop and refuses to apply settings to the accessory — same symptom, same silent log.

**The video is re-encoded, not copied — unless the `reencode` option says otherwise.** Copying is far cheaper, and it was the original design, but it hands HomeKit whatever the camera happens to send: common cameras ship H.264 level 4.1 or 5.1 at 20 fps, some at resolutions such as 2880x1616 — none of which HomeKit accepts, and all of which it had just negotiated something else for. `libx264 -preset ultrafast` re-encodes 1080p in real time at roughly one core of a current ARM single-board computer, against a tenth of a core for two cameras in copy mode; `RECORDING_RESOLUTIONS` and the negotiated frame rate keep that bounded. Rewriting only the level in the SPS (`-bsf:v h264_metadata=level=4`) works and costs nothing, but it fixes just one of the three mismatches.

Four things that will bite whoever touches the ffmpeg side:

- **Recording keyframes must land on fragment boundaries.** Every fragment has to open on one, so `-g` and `-force_key_frames` are both set from the negotiated fragment length. Leaving it to `frag_keyframe` alone means fragments as long as the camera's own GOP.
- **The movflag is `default_base_moof`**, not `default_base_is_moof`. The wrong spelling is in a lot of prior art; ffmpeg rejects it outright and nothing records.
- **`-shortest` is not optional.** The silent audio track is generated by `anullsrc`, which never ends: without it a dead camera leaves ffmpeg alive forever, emitting fragments that carry nothing but silence.
- **HomeKit will not play a recording without an audio track.** `source/source_probe.py` asks ffprobe whether the camera has one, because mapping a track that is not there makes ffmpeg refuse to start. The answer comes from the profile probed when the accessory was published — probing again would hold the recorder lock for up to fifteen seconds while the hub waits, on every start.

### The `/pairings` guard

`accessory/hap_server/` replaces HAP-python's request handler for one
method. `HAPServerHandler.handle_pairings` asserts that the connection has been
verified *one line above* the check written to reject it, so a controller
asking to add a pairing on an unverified connection gets a `500` instead of the
authentication error the spec calls for. iOS then abandons adding the **home
hub** — and Secure Video recording only ever runs through a hub, so the Home
app reports the camera as unconfigurable with no failing HAP write in sight.
Worth reporting upstream; the override is faithful to what the pyhap code
plainly intends.

### Pairing identity is ours, not HAP-python's

`pyhap` regenerates `pincode` and `setup_id` on every start — it persists the key material and the paired clients, but not those two. Since this integration shows the QR code as an entity and the code in a notification, they are generated once in the config flow, stored on the config entry and fed back into the driver on every start. `migrations/pairing_identity.py` backfills entries created before this existed.

### The pairing code stays out of entity state

Entity state is readable by every Home Assistant user and lands in the recorder history, and since the code is pinned, a value sitting in history stays valid for pairing after "Reset pairing". So the code is never an entity: `notifications/pairing_notification.py` shows it in a persistent notification while the accessory is published and unpaired, and dismisses it on pairing and on unload — the way the core `homekit` integration does. The QR code stays an image entity, whose state is only a timestamp. Config entry version 3 removed the sensor that used to publish the code, and its migration replaced the code that sensor had recorded with a fresh one; existing pairings do not depend on the code.

### Diagnostics

`diagnostics.py` returns `HomeKitSecureVideoDiagnosticsPayload`. The pairing code and the setup id are redacted, since the two are enough to pair with the accessory, and so are the entity ids, which name the rooms of the house. The entry title is the name of the camera and is left out. An entry that is not loaded reports only itself. `.github/ISSUE_TEMPLATE/bug.yml` asks users to attach the dump.

Besides the entry and the accessory status, the dump carries what the camera sends right now and the `recording` block: what HomeKit negotiated (`selected_configuration`, rendered field by field), how many recordings have been started, what the last session delivered (`fragments_sent`/`bytes_sent`) and the recorder's own state, prebuffer included. **Never let a `MagicMock` reach it in tests** — the diagnostics view serialises the payload as JSON and a mock hangs there rather than failing.

### Repair issues

`issues/` re-evaluates three issues on every start, from what the source probe found, and withdraws each one as soon as it stops applying: `no_stream_source`, `unsupported_codec` (anything other than H.264, raised **only while copying** — re-encoding produces H.264) and `oversized_source` (a picture larger than the largest offered resolution, raised **only while copying** — re-encoding scales it down). A fourth, `recorder_unavailable`, is not decided by the probe but by the accessory: `UNHEALTHY_FAILURES` failures in a row without a healthy run is a camera recording nothing, and nothing else says so — every rejection the hub collects is logged at DEBUG. They are informational, so nothing implements `RepairsFlow` and there is no `repairs.py`, the platform Home Assistant loads for fixable issues. Their ids start with the id of the entry, and they go away on unload and removal, but not when Home Assistant stops.
