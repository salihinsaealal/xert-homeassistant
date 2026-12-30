<p align="center"><img src="custom_components/pace_rider/brand/icon.png" width="96" alt="Pace Rider icon: a small green road cyclist"></p>

# Pace Rider (works with Xert)

Your training load, fitness and pace in Home Assistant, from your own [Xert](https://www.xertonline.com/) account.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/cards-dark.webp">
  <img src="docs/images/cards-light.webp" alt="Two cards with sample data. A rider in gold is ahead of a grey pace rider on a block of road, with three water tanks for the day's load. In a training room, the rider sits on a smart trainer in front of a power graph, three lit tubes and a gold medal">
</picture>

*Sample data. On your dashboard, the riders pedal, the water moves, and day turns into night.*

- **Behind or ahead:** you on the road against the pace rider, and by how many hours of riding.
- **Today:** the low, high and peak load Xert suggests, what you've done, and a workout that fits.
- **The training room:** how your threshold, high intensity and peak power change, your best power, how deep your last ride went, and a medal for a breakthrough.
- **Graphs:** threshold, high intensity, peak power, load and form. With full access, up to 400 days are there from the first day.
- **Read-only:** it never changes anything in Xert.

Not made or endorsed by Xert. All training figures come from Xert.

## Install

Needs Home Assistant 2026.2 or newer.

[![Open in Home Assistant](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=salihinsaealal&repository=xert-homeassistant&category=integration)

1. Open the link above. It leads to the Marketplace, or to HACS on older Home Assistant.
2. Install it from there, then restart Home Assistant.

By hand: copy `custom_components/pace_rider` into your `config/custom_components` folder and restart.

**Coming from version 3 or older?** Version 4 is set up as a new integration. Follow the [upgrade guide](UPGRADE_GUIDE.md) before you update.

## Connect your Xert account

Go to **Settings**, **Devices & services**, **Add integration**, and search for **Pace Rider**. Then choose how to sign in. You can switch later without losing history: open the integration's three dots and choose **Reconfigure**.

| | Your own Xert app | Your Xert key and secret |
|---|---|---|
| Needs a Xert subscription or trial | Yes | No |
| Fitness, today's target, workout of the day, rides | Yes | Yes |
| Behind or ahead, the week, recovery, stars, suggestions, best power, how deep a ride went | Yes | No |
| Graphs | Up to 400 days of history at once | Start empty and grow by one reading a day |

### Your own Xert app

1. Choose **Your own Xert app**. The form shows an address, normally `https://my.home-assistant.io/redirect/oauth`. Copy it.
2. Open [My App on Xert](https://www.xertonline.com/integrations/myapp), and add that address under **Redirect**.
3. Copy your **Client ID** from the same page. It starts with `xa_`.
4. Paste it in Home Assistant, continue, and approve access on Xert's page.

### Your Xert key and secret

1. Open [My App on Xert](https://www.xertonline.com/integrations/myapp), and copy your **Client Key** (`xk_`) and **Client Secret** (`xs_`).
2. In Home Assistant, choose **Your Xert key and secret**, and paste both with a name for the account.

You can add more accounts the same way, for example one for each rider at home.

## Cards

The cards come with the integration, with nothing else to install. Edit a dashboard, choose **Add card** and search for **Pace Rider**. If they don't show up right after installing, reload the page.

| Card | Shows |
|---|---|
| `custom:pace-rider-pace-card` | The road: you against the pace rider, today's low, high and peak load in three tanks, what is left, and what to ride |
| `custom:pace-rider-fitness-card` | The training room: threshold, high intensity and peak power against 30 days ago, best power, your last ride, breakthroughs, Xert's status and stars |
| `custom:pace-rider-graph-card` | Fitness, load and form, over 30 days, 90 days or a year |
| `custom:pace-rider-week-card` | Seven days, done against planned |
| `custom:pace-rider-card` | All of these in one |

`custom:pace-rider-today-card` from earlier versions still works and shows the road too. If you have both, you can remove one.

Every setting is in the card's editor:

| Setting | Values | On |
|---|---|---|
| `account` | The account's prefix, such as `pace_rider`. Only needed with more than one account | All cards |
| `light` | `sun` (default: day, dusk and night as at your home), `day`, `dusk` or `night` | Road, training room, all in one |
| `motion` | `always` (default), `open` (a few seconds when opened) or `off` | Road, training room, all in one |
| `range` | `30`, `90` (default) or `365` days | Graph, all in one |

Motion stops by itself when a card is off screen, and when your device asks for less motion. Each scene loads 0.4 to 0.8 MB of pictures for each light, once.

A card your account has no data for hides itself. Figures more than two hours old are shown faded, with the time they were last updated.

For a complete view to paste, see [dashboard/cards.yaml](dashboard/cards.yaml).

### The training room

- **Bars:** where you are now, not goals to fill. The gold line is your best in the past year, and the small arrow is where you were 30 days ago.
- **Screen:** your best power for each length of time over 90 days, and that of your last ride day. Without your own Xert app, it shows your threshold.
- **Medal and gold jersey:** for three days after a breakthrough.
- **Light under the trainer:** blue after an easy ride, red after one that went to your limit.

### What the rider's colour means on the road

| | Colour | Pedalling |
|---|---|---|
| Behind | Red | 50 rpm |
| On pace or slightly behind | Green | 90 rpm |
| Ahead | Gold | 110 rpm |
| No pace reading, or a key and secret | Grey, alone | 90 rpm |

Normally this is Xert's own reading of your training pace. On a **Forecast AI** plan, Xert only says behind, slightly behind or on pace. There, this integration calls it **ahead** when you have done more than 110% of the load planned so far. That rule is ours, not Xert's.

## Without our cards

[dashboard/plain.yaml](dashboard/plain.yaml) has the same five sections with Home Assistant's own cards only. Paste the parts you want. They hide themselves when your account has no data for them.

They can't show everything our cards do: the planned load for each day, other suggested workouts, and the planned part of the graphs are missing, and the week always starts on Monday.

## Devices and sensors

Each account gets a few devices, so the sensors stay easy to find. Your first account's entities start with `sensor.pace_rider_`, later ones with `sensor.pace_rider_<name>_`.

| Device | Sensors |
|---|---|
| **Pace Rider** | Access, last update, and a refresh button. With a key and secret also sign-in expires (off by default) |
| **Pace Rider Fitness** | Status, stars, level, threshold power, lower threshold power, high intensity energy, peak power, weight, training load, recovery load, form (off by default), recovery time |
| **Pace Rider Today** | Target, done and left. Target and done for low, high and peak. This week done and planned, workout of the day, reason |
| **Pace Rider Pace** | State, and the difference in XSS and in hours. On a Forecast AI plan: state, plan day, completion and outlook |
| **Pace Rider Rides** | Last ride with its load and time, last breakthrough |

History is also in Home Assistant's long-term statistics, under names such as `pace_rider:pace_rider_threshold_power` and `pace_rider:pace_rider_load_done`. You can use those in any statistics graph.

Data is read every 15 to 30 minutes. History, best power and breakthroughs are read every 6 hours and after a ride. The action `pace_rider.refresh_data` and the refresh button read everything at once.

## Privacy

- Your data goes from Xert to your Home Assistant, and nowhere else.
- With your own app, access is read-only and you can withdraw it on Xert. Home Assistant stores the sign-in, never your password.
- With a key and secret, both are stored in your Home Assistant, including its backups.
- Everyone who can sign in to your Home Assistant can see the figures.
- Removing the account also removes its stored history. Xert allows its data to be kept for 30 days without a working sign-in, so after that the history is removed too. You get a notice a week before.

## When something is wrong

- **It asks to sign in again:** Xert no longer accepts the sign-in. Follow the notice. Your entities and history are kept.
- **"Subscription has ended":** renew on Xert, or follow the notice to go on with your key and secret.
- **A ride is missing:** press **Refresh**. Rides without power have no load.
- **Something else:** open the integration's three dots, choose **Download diagnostics**, and add the file to an [issue](https://github.com/salihinsaealal/xert-homeassistant/issues). It holds no sign-in details.

## Support and license

[Buy me a coffee](https://coff.ee/salihin) if this helps your training. MIT license, see [LICENSE](LICENSE).
