"""Radar scan interval normalization and display (seconds)."""
import math

MIN_SCAN_SECONDS = 10
MAX_SCAN_SECONDS = 240
SCAN_STEP_SECONDS = 10

def normalize_scan_interval(value):
    try:
        seconds = float(value)
    except (ValueError, TypeError, OverflowError):
        return MIN_SCAN_SECONDS
    if not math.isfinite(seconds):
        return MIN_SCAN_SECONDS
    seconds = max(MIN_SCAN_SECONDS, min(MAX_SCAN_SECONDS, seconds))
    return int(math.floor(seconds / SCAN_STEP_SECONDS + .5)) * SCAN_STEP_SECONDS

def format_scan_interval(value):
    seconds = normalize_scan_interval(value)
    minutes, remainder = divmod(seconds, 60)
    return f'{minutes}m {remainder:02d}s' if minutes and remainder else f'{minutes}m' if minutes else f'{seconds}s'
