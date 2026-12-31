# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [4.1.0] - 2026-12-31

The first stable version 4. It has everything from the test versions below.

**Breaking:** this version is set up as a new integration, so you can't update from version 3 in the usual way. Follow the [upgrade guide](UPGRADE_GUIDE.md), or the short list under 4.0.0b1 below. From a 4.1.0 test version, just update and restart.

### Added

- The road and the training room as moving 3D scenes, by day, dusk and night, with today's load in three glass tanks.
- The training room shows your threshold, high intensity and peak power now, 30 days ago and at your best in the past year. With your own Xert app, it also shows your best power over 90 days and how deep your last ride went.
- A medal and a gold jersey after a breakthrough.

### Changed

- The internal name is `pace_rider` instead of `xert`, in sensors, the action, statistics and cards.
- The pace card also shows today's load, so the today card isn't offered any more. One you already have still works.
- Signing in asks Xert for one permission less.

### Removed

- The automatic upgrade from version 2.

---

## [4.1.0b3] - 2026-12-31

### Fixed

- The training room no longer takes a sudden jump in Xert's numbers that is gone within days as your best in the past year.

---

## [4.1.0b2] - 2026-12-31

### Added

- The bars in the training room have a gold line at your best in the past year, with the number below.

### Changed

- The training room says what the bars mean: where you are now, not goals to fill.
- The numbers above the bars have their unit on a phone too, and changes say that they are over 30 days.

### Fixed

- A picture that has loaded is used, even when the browser refuses to prepare it ahead.

---

## [4.1.0b1] - 2026-12-31

### Added

- The road and the training room as moving 3D scenes, by day, dusk and night. They follow the sun at your home, or the light you choose in the card's settings.
- The road has today's load in three glass tanks under it.
- The training room shows threshold, high intensity and peak power against 30 days ago, your best power over 90 days, how deep your last ride went, and a medal and gold jersey after a breakthrough. Best power and ride depth need your own Xert app. No new sign-in is needed.

### Changed

- The pace card also shows today's load, so the today card isn't offered any more. One you already have still works and shows the road. If you have both, remove one.
- Motion is smoother, and slows down by itself on slower devices.
- The cards on basic access show the road too, with you riding alone.

---

## [4.0.0b1] - 2026-12-30

**Breaking:** this version is set up as a new integration. Before you update:

1. Delete your accounts under Settings, Devices & services, Pace Rider.
2. Remove Pace Rider in the Marketplace or HACS, and restart.
3. Install it again, version 4 or newer, and restart.
4. Add it, and sign in to Xert again. Add more accounts in the same order as before.
5. Change `sensor.xert_` to `sensor.pace_rider_` in dashboards and automations, and `custom:xert-` to `custom:pace-rider-`.

Version 3.0.0 keeps working until you do. The [upgrade guide](UPGRADE_GUIDE.md) says what you keep and lists every new name.

### Changed

- The internal name is `pace_rider` instead of `xert`: sensors, the button, the action, statistics, devices, cards and files. Xert's rules don't allow its name in other products.
- Signing in asks Xert for one permission less. Workouts were never read with it.

### Fixed

- The dashboard with Home Assistant's own cards hides what your account has no data for. Some parts said "Entity not found".

### Removed

- The automatic upgrade from version 2.

---

## [3.0.0] - 2026-12-25

**Breaking:** version 2 no longer works, because Xert closed the shared sign-in it used. After updating, Home Assistant asks you to sign in again. Sensors and attributes have changed. See the [upgrade guide](UPGRADE_GUIDE.md).

The integration is now called **Pace Rider (works with Xert)**. It needs Home Assistant 2026.2 or newer.

### Added

- Sign in with your own Xert app for everything, or with your key and secret for the basics without a subscription.
- Six animated cards that come with the integration: pace, today, fitness, graphs, week, and all in one.
- Behind or ahead of your training pace, also on a Forecast AI plan.
- Up to 400 days of fitness and load history in Home Assistant's long-term statistics.
- Separate devices for fitness, today, pace and rides, and a sensor with a unit for every figure.
- More than one Xert account.
- A dashboard with Home Assistant's own cards only.
- Notices that say what is wrong when Xert refuses something.

### Changed

- `fitness_status`, `recent_activity` and `wotd` have new names and keep their history.

### Removed

- The sensors `training_progress`, `workout_manager` and `token_status`.
- The action `xert.download_workout`, which never saved the file.
- The Bubble Card example dashboard.

### Fixed

- The `403 Forbidden` error at every restart.

---

## [2.0.2] - 2024-11-12

### 🐛 Bug Fixes

- **Fixed device registry access error** - Integration now sets up correctly
- Fixed AttributeError when creating device
- Use correct async_get_device_registry import

**Impact:** Device grouping feature now works without errors!

---

## [2.0.1] - 2024-11-12

### ✨ Improvements

#### Device Grouping
- **All sensors now grouped under a single device** in Home Assistant
- Cleaner UI with all entities visible in one place
- Device shows:
  - Device name: "Xert Online - [username]"
  - Manufacturer: Xert Online
  - Model: API Client
  - Software version: Integration version
  - Configuration URL: Link to Xert Online

**Impact:** Much easier to view and manage all Xert entities!

---

## [2.0.0] - 2025-11-12

### 🎉 Major Features

#### Re-authentication Flow
- **Added seamless re-authentication** when tokens expire or become invalid
- No more need to delete and re-add the integration!
- Home Assistant will automatically prompt you to re-enter your password
- Fixes the critical "Token refresh failed: 400" error

#### Token Persistence
- **Tokens now persist across Home Assistant restarts**
- Refreshed tokens are automatically saved to config entry
- Token expiry timestamps are stored and tracked
- Proactive token refresh 1 hour before expiry

### ✨ New Features

#### Services
- **`xert.refresh_data`** - Manually trigger data refresh for all or specific integration
- **`xert.download_workout`** - Download workout files in ZWO or ERG format
  - Useful for syncing workouts to Zwift, TrainerRoad, etc.

#### Diagnostics
- **Added diagnostics platform** for easier troubleshooting
- View integration health, token status, and data state
- Access via Settings → Devices & Services → Xert → Download Diagnostics

### 🔧 Improvements

#### Enhanced Error Handling
- Proper distinction between authentication errors and network errors
- `ConfigEntryAuthFailed` exception triggers reauth flow automatically
- Better error messages and logging
- Detailed HTTP response logging for debugging

#### Token Management
- **Thread-safe token refresh** with asyncio locks
- Prevents concurrent refresh attempts
- Proactive refresh 1 hour before token expiry
- Handles clock skew and edge cases

#### Code Quality
- Complete type annotations
- Improved error handling throughout
- Better logging with debug/info/error levels
- More robust API request handling

### 🐛 Bug Fixes
- Fixed token refresh failures causing permanent integration breakage
- Fixed tokens not persisting after refresh
- Fixed race conditions in concurrent API calls
- Fixed token expiry calculation issues

### 📝 Documentation
- Added comprehensive troubleshooting guide
- Updated README with new features
- Added service documentation
- Added CHANGELOG for version tracking

---

## [1.0.5] - Previous Release
- Fixed HACS icon display issues
- Updated icon and logo files

## [1.0.2] - Previous Release
- Add recommended workout and details to workout_manager sensor
- Entity IDs now use username prefix

## [1.0.1] - Previous Release
- Bugfixes
- Entity_id prefix improvements
- Improved documentation
- Dashboard example

## [1.0.0] - Initial Release
- Initial release with basic sensor entities
- OAuth2 authentication
- 6 sensor entities (Fitness Status, Training Progress, Workout Manager, Recent Activity, Token Status, WOTD)
- Automatic token refresh
- Data updates every 15 minutes

---

## Upgrade Notes

### From 1.x to 2.0.0

**No action required!** The upgrade is seamless:

1. Update the integration via HACS or manually
2. Restart Home Assistant
3. Your existing tokens will continue to work
4. If tokens expire, you'll be prompted to re-authenticate (no need to delete integration)

**New Features Available:**
- Check out the new services in Developer Tools → Services
- Download diagnostics if you encounter any issues
- Enjoy worry-free token management!

---

## Future Roadmap

### Planned Features (Phase 3+)
- Binary sensors for training status alerts
- Adaptive update intervals based on training schedule
- Smart notifications for WOTD changes
- Training insights and visualization
- Calendar integration for scheduled workouts
- Workout automation capabilities

### Contributions Welcome!
Feel free to open issues or pull requests on [GitHub](https://github.com/salihinsaealal/xert-homeassistant).
