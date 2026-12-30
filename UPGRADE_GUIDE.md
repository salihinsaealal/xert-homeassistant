# Upgrading from version 3 to 4

Version 4 does the same as version 3. Only its internal name is new: `pace_rider` instead of `xert`, because Xert's rules don't allow its name in other products. Home Assistant can't rename an integration, so you remove the old one and add the new one.

Your Marketplace or HACS may refuse the update until you do this. Version 3 keeps working until then.

## What to do

1. Check that you have Home Assistant 2026.2 or newer, and make a backup. Then go to **Settings**, **Devices & services**, **Pace Rider**, and delete each account. This also removes the old cards and the old statistics.
2. Remove Pace Rider in the Marketplace, or in HACS on older Home Assistant, and restart Home Assistant.
3. Install Pace Rider again, version 4 or newer, and restart once more. While version 4 is a beta, you have to choose it from the list of versions.
4. Add it under **Settings**, **Devices & services**, and sign in with the same Client ID, or key and secret, as before. With more than one account, add them in the same order and with the same names, or their sensors swap. The [README](README.md#connect-your-xert-account) describes both.
5. Change your dashboards and automations with the table below. For a complete view to paste, see [dashboard/cards.yaml](dashboard/cards.yaml).

## What you keep, and what you lose

- With your own Xert app: up to 400 days of fitness, load and form are read from Xert again.
- With a key and secret: the graphs start again, because Xert doesn't share the past this way.
- What Home Assistant itself recorded for each sensor is lost.

## New names

| Version 3 | Version 4 |
|---|---|
| `sensor.xert_…`, such as `sensor.xert_fitness_form` | `sensor.pace_rider_…`, such as `sensor.pace_rider_fitness_form` |
| `button.xert_refresh` | `button.pace_rider_refresh` |
| `xert.refresh_data` | `pace_rider.refresh_data` |
| Statistics `xert:xert_…` | `pace_rider:pace_rider_…` |
| `custom:xert-card` | `custom:pace-rider-card` |
| `custom:xert-pace-card` | `custom:pace-rider-pace-card` |
| `custom:xert-today-card` | `custom:pace-rider-today-card` |
| `custom:xert-fitness-card` | `custom:pace-rider-fitness-card` |
| `custom:xert-graph-card` | `custom:pace-rider-graph-card` |
| `custom:xert-week-card` | `custom:pace-rider-week-card` |
| `account: xert` in a card | `account: pace_rider` |

The part after the first name is the same everywhere. A second account called Ali was `sensor.xert_ali_…` and is now `sensor.pace_rider_ali_…`.

If an automation refreshes one account only, choose that account again in the action.

## Going back

Remove version 4 the same way, then install version 3.0.0.

# Upgrading from version 2

Version 2 stopped working because Xert closed the shared sign-in it used. Now you sign in with your own Xert account. Sensors, attributes and the example dashboard are different.

Follow the five steps above. In step 1, delete the old Xert account the same way. Then use the tables below for your automations.

## Sensors of version 2

The names below are for your first account. All old ones started with `sensor.xert_online_` and your username, or similar.

| Version 2 | Now |
|---|---|
| `fitness_status` | `sensor.pace_rider_fitness_status` |
| `recent_activity` | `sensor.pace_rider_rides_last_ride` |
| `wotd` | `sensor.pace_rider_today_workout_of_the_day` |
| `training_progress` | Removed. It always read 0. Its attributes are now sensors |
| `workout_manager` | Removed. It only counted your workouts |
| `token_status` | Removed. See `sensor.pace_rider_access` and `sensor.pace_rider_last_update` |

The status now reads `very_fresh`, `fresh`, `tired`, `very_tired` or `detraining`. Automations that compare it with the old text, such as `Fresh`, need the new one.

## Attributes of version 2

Every figure is now its own sensor, with a unit and long-term statistics.

| Old sensor | Attribute | Now |
|---|---|---|
| `training_progress` | `weight` | `sensor.pace_rider_fitness_weight` |
| | `signature_ftp` | `sensor.pace_rider_fitness_threshold_power` |
| | `signature_ltp` | `sensor.pace_rider_fitness_lower_threshold_power` |
| | `signature_hie` | `sensor.pace_rider_fitness_high_intensity_energy` |
| | `signature_pp` | `sensor.pace_rider_fitness_peak_power` |
| | `tl_total` | `sensor.pace_rider_fitness_training_load` |
| | `tl_low`, `tl_high`, `tl_peak` | No longer available |
| | `target_xss_total` | `sensor.pace_rider_today_target` |
| | `target_xss_low` | `sensor.pace_rider_today_target_low` |
| | `target_xss_high` | `sensor.pace_rider_today_target_high` |
| | `target_xss_peak` | `sensor.pace_rider_today_target_peak` |
| | `source`, `success` | No longer available |
| `workout_manager` | `total_workouts`, `last_modified`, `sample_workouts` | No longer available |
| `recent_activity` | `activity_date`, `activity_timestamp`, `activity_timezone` | `sensor.pace_rider_rides_last_ride_time`, one time in your own time zone |
| | `activity_type`, `description`, `path` | No longer available |
| `token_status` | `token_expiry` | `sensor.pace_rider_sign_in_expires`, off by default, only with a key and secret. Your own app renews itself |
| | `last_successful_call` | `sensor.pace_rider_last_update` |
| | `refresh_token_available` | No longer available |
| `wotd` | `type`, `description`, `workout_id`, `url`, `difficulty` | No longer available. The today card shows the description, length and load |

## Actions of version 2

- `xert.refresh_data` is now `pace_rider.refresh_data`.
- `download_workout` is removed. It never saved the file.
