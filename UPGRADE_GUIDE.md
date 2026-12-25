# Upgrading from version 2 to 3

Version 2 stopped working because Xert closed the shared sign-in it used. Version 3 signs in with your own Xert account, and is a **breaking change**: sensors, attributes and the example dashboard are different.

## What to do

1. Check that you have Home Assistant 2026.2 or newer.
2. Update in the Marketplace, or in HACS on older Home Assistant, and restart Home Assistant.
3. Home Assistant asks you to sign in to Xert again. Follow the notice. The [README](README.md#connect-your-xert-account) describes both ways to sign in. Your old password isn't used any more.
4. Replace the old dashboard with [the new cards](README.md#cards), or with [the plain version](dashboard/xert-plain.yaml).
5. Update automations that use an old sensor or attribute, with the tables below.

You don't need to remove the integration first.

## Sensors

The names below are for your first account. All old ones started with `sensor.xert_online_` and your username, or similar.

| Version 2 | Version 3 |
|---|---|
| `fitness_status` | `sensor.xert_fitness_status`. Keeps its history |
| `recent_activity` | `sensor.xert_rides_last_ride`. Keeps its history |
| `wotd` | `sensor.xert_today_workout_of_the_day`. Keeps its history |
| `training_progress` | Removed. It always read 0. Its attributes are now sensors |
| `workout_manager` | Removed. It only counted your workouts |
| `token_status` | Removed. See `sensor.xert_access` and `sensor.xert_last_update` |

The status now reads `very_fresh`, `fresh`, `tired`, `very_tired` or `detraining`. Automations that compare it with the old text, such as `Fresh`, need the new one.

## Attributes

Every figure is now its own sensor, with a unit and long-term statistics.

| Old sensor | Attribute | Version 3 |
|---|---|---|
| `training_progress` | `weight` | `sensor.xert_fitness_weight` |
| | `signature_ftp` | `sensor.xert_fitness_threshold_power` |
| | `signature_ltp` | `sensor.xert_fitness_lower_threshold_power` |
| | `signature_hie` | `sensor.xert_fitness_high_intensity_energy` |
| | `signature_pp` | `sensor.xert_fitness_peak_power` |
| | `tl_total` | `sensor.xert_fitness_training_load` |
| | `tl_low`, `tl_high`, `tl_peak` | No longer available |
| | `target_xss_total` | `sensor.xert_today_target` |
| | `target_xss_low` | `sensor.xert_today_target_low` |
| | `target_xss_high` | `sensor.xert_today_target_high` |
| | `target_xss_peak` | `sensor.xert_today_target_peak` |
| | `source`, `success` | No longer available |
| `workout_manager` | `total_workouts`, `last_modified`, `sample_workouts` | No longer available |
| `recent_activity` | `activity_date`, `activity_timestamp`, `activity_timezone` | `sensor.xert_rides_last_ride_time`, one time in your own time zone |
| | `activity_type`, `description`, `path` | No longer available |
| `token_status` | `token_expiry` | `sensor.xert_sign_in_expires`, off by default, only with a key and secret. Your own app renews itself |
| | `last_successful_call` | `sensor.xert_last_update` |
| | `refresh_token_available` | No longer available |
| `wotd` | `type`, `description`, `workout_id`, `url`, `difficulty` | No longer available. The today card shows the description, length and load |

## Actions

- `xert.refresh_data` works as before.
- `download_workout` is removed. It never saved the file.

## Going back

Going back to version 2 won't help, because Xert no longer accepts its sign-in.
