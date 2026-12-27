# Changelog

## [0.3.1](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.3.0...v0.3.1) (2026-12-27)

### New features

- Added support for HAP-python 6, used by Home Assistant 2027.1. Install this version before updating, or recording, motion and doorbell events will stop working. ([#84](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/84))

### Bug fixes

- A live view that ended on its own could remain shown as in use in HomeKit. ([#84](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/84))

## [0.3.0](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.2.7...v0.3.0) (2026-12-26)

This release requires Home Assistant 2026.12.3 or newer and fixes problems with recording, live view, pairing, shutdown and privacy.

### Breaking changes

- Home Assistant 2026.12.3 or newer is required, so update it before installing this version. Paired cameras and their settings are kept. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))

### Improvements

- The minimum required version of HAP-python is now 5.2.0. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- Error messages shown by the integration in Home Assistant are now translated. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- The camera settings form now explains the maximum width, height and frame rate options. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))

### Bug fixes

- Recording now resumes on its own after a camera was unavailable, instead of staying stopped until the integration was reloaded. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- The Recording sensor now turns on when a recording starts, instead of possibly staying off for the whole clip. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- Closing a live view while it is still opening no longer leaves a video process running and its stream slot occupied. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- Video processes are no longer left running after Home Assistant stops, the integration is unloaded or a camera check is cancelled. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- Waiting to retry a recording no longer delays Home Assistant startup or shutdown. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- Pressing Reset pairing twice, or reloading during a reset, no longer publishes the same camera twice. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- Camera passwords and stream keys from live views are no longer written to the debug log. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- The pairing code and its QR code are no longer printed to standard output when an unpaired camera starts. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- Diagnostics no longer include the setup ID, entity IDs or camera name, and can be downloaded when setup has failed. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- Removing a camera from the integration now also removes its repair issues. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))
- Downgrading from a later version of the integration no longer replaces the camera's pairing code. ([#82](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/82))

## [0.2.7](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.2.6...v0.2.7) (2026-12-06)

### Bug fixes

- Home Assistant startup and tasks that wait for pending work no longer get held up by the one-minute recorder health check after a recorder restart. ([#74](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/74))

## [0.2.6](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.2.5...v0.2.6) (2026-12-06)

### Bug fixes

- HomeKit Secure Video clips are no longer left incomplete when motion ends; clips now run until the home hub closes them, instead of timing out about 16 seconds later. ([#72](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/72))

## [0.2.5](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.2.4...v0.2.5) (2026-12-05)

### Improvements

- The unsupported codec repair and log message now explain both fixes: switch the camera to H.264 or turn re-encoding on. ([#70](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/70))

### Bug fixes

- Cameras that send a codec other than H.264, such as H.265, no longer trigger a misleading repair when re-encoding is on; the repair now appears only while re-encoding is off. ([#70](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/70))

## [0.2.4](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.2.3...v0.2.4) (2026-12-05)

### Bug fixes

- Live streams no longer freeze, with the Home app stuck on the last frame, when HomeKit negotiates longer or higher-bitrate Opus audio, as is typical away from the local network. ([#68](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/68))

## [0.2.3](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.2.2...v0.2.3) (2026-12-04)

### New features

- Square cameras, such as many video doorbells, are now offered square resolutions (up to 1440x1440 for live view, 720x720 or 1080x1080 for recording), which removes the black bars in HomeKit. ([#64](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/64))

## [0.2.2](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.2.1...v0.2.2) (2026-12-03)

Cameras can now ring a HomeKit doorbell when a linked Home Assistant sensor turns on.

### New features

- A doorbell sensor can now be linked to a camera when adding or reconfiguring it, and each time it turns on, HomeKit shows a doorbell notification. ([#62](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/62))

## [0.2.1](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.2.0...v0.2.1) (2026-11-26)

Motion-triggered recordings now end reliably once the home hub knows the motion is over.

### Improvements

- Clips now run on for about one negotiated fragment after motion clears, and motion returning before the clip ends keeps the same recording going. ([#59](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/59))

### Bug fixes

- Recording clips now end only after the home hub knows the motion is over, so they are no longer left unacknowledged and closed on a timeout. ([#59](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/59))

## [0.2.0](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.1.5...v0.2.0) (2026-11-24)

The pairing code moves from a sensor to a notification shown while the camera is unpaired, so it no longer sits in entity state or history.

### Breaking changes

- The Pairing code sensor is removed. While the camera is unpaired, a notification shows the code; the Pairing QR code image entity remains available for pairing. ([#53](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/53))

### Improvements

- Existing entries migrate automatically: the old sensor is removed and a fresh pairing code is issued, while current pairings keep working. ([#53](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/53))

### Bug fixes

- The pairing code is no longer exposed as entity state, where every user could read it and the recorder kept it in history. ([#53](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/53))

## [0.1.5](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.1.4...v0.1.5) (2026-11-02)

### Bug fixes

- Cameras that lost power no longer stop recording until the integration is reloaded; the recorder now restarts after 30 seconds without output. ([#41](https://github.com/roquerodrigo/ha-homekit-secure-video/pull/41))


## [0.1.4](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.1.3...v0.1.4) (2026-10-25)


### Bug Fixes

* **manifest:** require a minimum HAP-python version instead of pinning it ([f0f8d9b](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/f0f8d9b5e85734dcf06636209cf9d3ee9549dbb5))
* **recording:** advertise only the frame rates hubs accept ([cdb0732](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/cdb0732a3c06ddf8bd25a9fb5bbe5834c67a5f7e))


### Development Dependencies

* **deps-dev:** bump ruff in the python-deps group ([8f67f44](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/8f67f44c63b79da5f06f9054a57fa6464bce7705))
* **deps-dev:** bump ruff in the python-deps group ([321ed43](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/321ed43f560bc2d9ad14d3ceb025c8d88ff3f6be))


### Build System

* **release:** bump uv.lock through release-please ([d463284](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/d463284869fc3392ead169269ff5f97070e66ff6))

## [0.1.3](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.1.2...v0.1.3) (2026-09-18)


### Bug Fixes

* address the defects found in the integration review ([b07d817](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/b07d817b97617ac9997a67798ca4aea9c554be0e))
* **recording:** keep the negotiated recording state across restarts ([5a68ac6](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/5a68ac61a4e84bd76dd62d7af75235acfe14c44f)), closes [#19](https://github.com/roquerodrigo/ha-homekit-secure-video/issues/19)
* **recording:** keep the offer stable when the camera does not answer the probe ([e91f0de](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/e91f0dee8431d2d84080baea040204606c8a1fa8))


### Development Dependencies

* **deps-dev:** bump ruff in the python-deps group ([b3da4d5](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/b3da4d517f4d42c7bdb26744dedd820b5f62a582))
* **deps-dev:** bump ruff in the python-deps group ([2d46fcb](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/2d46fcb7086d93fb0e012437b01dd78d00831b15))
* **deps-dev:** bump ruff in the python-deps group ([2ecd8de](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/2ecd8de337b49fd8d0a7c1597b0469f03deb92ae))


### Documentation

* add GitHub Sponsors button and support section ([c559757](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/c5597577b7089ba374b741c1917980b11356316d))
* refresh CLAUDE.md ([e534bff](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/e534bffe3508d5c2e072a29c14418914fae49a42))

## [0.1.2](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.1.1...v0.1.2) (2026-08-31)


### Bug Fixes

* **recording:** report why a recorder died and stop trusting a dead one ([f8360c9](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/f8360c93450824ca7713dc9a0ee69fcb98989063))


### Documentation

* condense the CLAUDE.md preamble ([09065bc](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/09065bca6a0c81ff5ab51564bf43fc6510fdb0fe))

## [0.1.1](https://github.com/roquerodrigo/ha-homekit-secure-video/compare/v0.1.0...v0.1.1) (2026-08-24)


### Features

* **hacs:** ship the install zip with every release ([dba9ecd](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/dba9ecdaeed18c9365eb4b9bc07a3a3f0c856008))


### Development Dependencies

* **deps-dev:** bump ruff in the python-deps group ([ae7c1d3](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/ae7c1d3304fa2730e38fe6100016c939d6ec87ea))

## 0.1.0 (2026-08-22)


### Features

* offer the streaming options in the reconfigure step ([b70918d](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/b70918defa162799b556bcb0e14ba526f85cc407))
* publish Home Assistant cameras to HomeKit with Secure Video ([bfc330b](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/bfc330b66b8835941ab1b9d1f60d536fbb139d72))


### Bug Fixes

* apply a recording setting HomeKit changes while the recorder runs ([25af0e5](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/25af0e5b30b4bef738697858228b21e808271127))
* bound OPACK nesting depth so a deep payload stays a codec error ([d56cc79](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/d56cc7921e204a18bdc118bf049345f4ca118822))
* cancel pending recorder work when the accessory stops ([ffd8167](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/ffd8167587023baa6a79db45471878c10f4bff66))
* cap the advertised frame rate instead of dropping resolutions ([22ef818](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/22ef8180f714915250ee0fb3fb59d3ebda81d319))
* count a decoded OPACK date towards the back-reference index ([905f3f2](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/905f3f2651814cd6e07846c42e62e5da978e1c9b))
* drain the stderr of the live stream ffmpeg ([79c7eec](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/79c7eec4ced50f92652a2ee937e337fd38607040))
* find ffprobe beside any configured ffmpeg build ([500d1c9](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/500d1c957c161c82538b3d785efc8dc74d3be6dd))
* free the stream slot of a live session whose ffmpeg exits ([b810c1b](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/b810c1b445f9150b74327b171ff2004ff24cb94e))
* keep the accessory key salt out of a readable characteristic ([33da25f](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/33da25ffd56e8e0ae4a43183b9d19eb7454a1fc8))
* point the re-encoding hints at the reconfigure step ([3468e3e](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/3468e3e098eaba239b8a43d8990e98cd8648189b))
* re-encode a recording the camera cannot deliver as negotiated ([00dc18f](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/00dc18ffbc8b19d0387ca965e661f9e192317352))
* **recording:** bound the wait for a killed ffmpeg to exit ([b0c2562](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/b0c25621ec89476a4794b43a41e60194e4f6e8b0))
* **recording:** end a clip on a fragment that carries footage ([803be07](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/803be074e09ae26b8f8461e9015b09fc07b4c5ff))
* **recording:** raise the advertised frame rate to the floor hubs accept ([b26f2d6](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/b26f2d6b6266341d5f1963b796e4b979a4ac9e4f))
* **recording:** size the delivery waits for a slow recorder ([8217d9a](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/8217d9a9b63643308fea63f239bb8875b507e7b5))
* redact credentials carried in a stream URL query string ([c8a0edb](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/c8a0edb233d033f24eaed934168015b19f221ea9))
* release a recording session the hub never acknowledges ([1434e80](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/1434e802001f9e23b83738be50a88603d8198a67))
* release the ports a failed setup acquired ([1e4114a](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/1e4114a53076ad7b0a16ce569769542fb7cea736))
* report a short numeric field in the selected recording configuration ([fb360f4](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/fb360f47add50db2af4e42b3deae5f89cc256c3c))
* stamp the last recording only when footage was delivered ([9da5d2a](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/9da5d2a93bde37348a11ac506c3148141e9afbfa))
* start one recorder per camera, not one per HomeKit write ([18bb895](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/18bb895544539bbba3dc95176cc37d8920744f84))
* start the recorder again after ffmpeg stops on its own ([a9382be](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/a9382be34dad7036bfedad82f379dda911db8319))
* stop restamping the pairing QR code on unrelated status changes ([fd744a9](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/fd744a92e21cd93af59caa05f3932c032bc63dc2))
* **streaming:** treat the size and frame-rate caps as ceilings ([7d5ece3](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/7d5ece305759db1b7e1c9310d011561554d9344b))
* tear down the recording in flight when the accessory stops ([eece42c](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/eece42c654ea8d08ad073b76739c421020d7508c))


### Performance Improvements

* **recording:** coalesce recorder synchronisations ([153c1e5](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/153c1e5986623d43db46d44a66818324cb9f6c09))
* reuse the probed source profile for the recording audio track ([d2d9db9](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/d2d9db99dbd4c82b395d61d4ee0eebbb39d96360))


### Code Refactoring

* edit an entry in one screen instead of two ([aa10447](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/aa10447e1ea8dd6fd5d40688ac8fdce27dd18d34))


### Development Dependencies

* **deps-dev:** bump the python-deps group with 4 updates ([d23eaa9](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/d23eaa9659810eda7237cdde562bd88ce8d76e9c))


### Documentation

* brand assets are shipped, not submitted upstream ([e1528f4](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/e1528f47dcff734ce347c54edcd1bb90b7bccc18))
* bring the README back in line with the integration ([4f3b277](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/4f3b277776128ac169b0ba748acde7281e3f67e3))
* describe what the source probe is actually for ([c5289b9](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/c5289b9bd6ef2c282f6bd2e6aa8123e59cf88cda))
* record how a recorder slower than real time fails ([b3c3373](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/b3c3373eaec7036954943e7581078acc54435cdb))
* record the integration type the manifest actually declares ([e6d5c78](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/e6d5c78489bf5c600f28d335a90208a5f2f9492f))
* record the lifecycle invariants the review turned up ([cea2b3c](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/cea2b3c80db5445aecff2f06b2fdffc55eb664a8))
* record the recording invariants behind these fixes ([afb7189](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/afb71896de32e36670036cc1b6d9017b8ea36c49))


### Tests

* assert the recorder actually hands fragments to its subscribers ([f663fa8](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/f663fa860d089a026b2ac7f345fd3212318b0bf9))
* exercise the camera mode on the real accessory ([a725f7b](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/a725f7b7a41478b18b87557a5c8c42a807806acc))
* prove a connection survives a message it could not use ([403385e](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/403385e0ad6b8b8d472bf239a641cc0f6d1a9822))


### Miscellaneous Chores

* release 0.1.0 ([7c83fff](https://github.com/roquerodrigo/ha-homekit-secure-video/commit/7c83fff7a269bbf9f0ff1b1b57bb574f60479cf3))

## Changelog
