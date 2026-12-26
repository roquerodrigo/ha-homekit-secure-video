"""Constants for homekit_secure_video."""

from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

DOMAIN = "homekit_secure_video"
MANUFACTURER = "Home Assistant"
MODEL = "HomeKit Secure Video Camera"

CONF_CAMERA_ENTITY_ID = "camera_entity_id"
CONF_PAIRING_CODE = "pairing_code"
CONF_SETUP_ID = "setup_id"
CONF_MOTION_ENTITY_ID = "motion_entity_id"
CONF_DOORBELL_ENTITY_ID = "doorbell_entity_id"
CONF_ALWAYS_ON_MOTION = "always_on_motion"
CONF_MAX_WIDTH = "max_width"
CONF_MAX_HEIGHT = "max_height"
CONF_MAX_FPS = "max_fps"
CONF_REENCODE = "reencode"
CONF_STREAM_AUDIO = "stream_audio"

FIRST_HAP_PORT = 21064
LAST_HAP_PORT = 21264

DEFAULT_MAX_WIDTH = 1920
DEFAULT_MAX_HEIGHT = 1080
DEFAULT_MAX_FPS = 30
DEFAULT_REENCODE = True
DEFAULT_ALWAYS_ON_MOTION = False
DEFAULT_STREAM_AUDIO = True

MIN_FPS = 10
MAX_FPS = 60
