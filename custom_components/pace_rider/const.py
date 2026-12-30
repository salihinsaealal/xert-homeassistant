"""Constants for Pace Rider."""

DOMAIN = "pace_rider"
NAME = "Pace Rider"

XERT_URL = "https://www.xertonline.com"
API_URL = "https://www.xertonline.com/oauth/v2/"
AUTHORIZE_URL = "https://www.xertonline.com/oauth/authorize"
TOKEN_URL = "https://www.xertonline.com/oauth/token"
MY_APP_URL = "https://www.xertonline.com/integrations/myapp"

# Read-only.
SCOPES = "profile training:read workouts:read activities:read calendar:read"

ACCESS_FULL = "full"
ACCESS_BASIC = "basic"

# The public ID of an app Xert has approved for every rider. Until then, that choice is hidden.
SHARED_CLIENT_ID: str | None = None
