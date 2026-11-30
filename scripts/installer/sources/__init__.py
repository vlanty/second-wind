"""Data sources the installer can set up. A module has TITLE, SECRET, HELP and check_key(key, http)."""

from . import garmin

SOURCES = {"garmin": garmin}
