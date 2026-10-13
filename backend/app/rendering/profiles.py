"""Display hardware profiles.

A profile describes the *panel*: native resolution, colour capability and the
image adapter that converts a rendered RGB image into what the panel can show
and into the byte format its firmware driver expects.

Panels are always addressed in their native orientation. Portrait layouts are
rendered upright for preview and rotated 90° for the device image.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DisplayProfile:
    key: str
    label: str
    width: int  # native landscape width
    height: int
    color_mode: str  # "mono" | "spectra6"
    adapter: str  # key into adapters.ADAPTERS
    description: str
    verified: bool = False  # True once tested on real hardware

    def size(self, orientation: str) -> tuple[int, int]:
        if orientation == "portrait":
            return (min(self.width, self.height), max(self.width, self.height))
        return (max(self.width, self.height), min(self.width, self.height))


PROFILES: dict[str, DisplayProfile] = {
    p.key: p
    for p in [
        DisplayProfile(
            key="TRMNL_OG",
            label="TRMNL OG · 7,5″ zwart-wit",
            width=800,
            height=480,
            color_mode="mono",
            adapter="mono1",
            description="800×480, 1-bit monochroom (zwart/wit).",
        ),
        DisplayProfile(
            key="SEEED_EE04_7_3_SPECTRA6",
            label="Seeed XIAO EE04 · 7,3″ Spectra 6",
            width=800,
            height=480,
            color_mode="spectra6",
            adapter="spectra6",
            description="Seeed XIAO ePaper Display Board EE04 met 7,3″ Spectra 6 (800×480, zes kleuren).",
            verified=True,
        ),
        DisplayProfile(
            key="WAVESHARE_7_3_SPECTRA6",
            label="Waveshare 7,3″ Spectra 6",
            width=800,
            height=480,
            color_mode="spectra6",
            adapter="spectra6",
            description="800×480, zes kleuren: zwart, wit, rood, geel, blauw, groen.",
        ),
    ]
}

DEFAULT_PROFILE = "TRMNL_OG"


def get_profile(key: str | None) -> DisplayProfile:
    return PROFILES.get(key or DEFAULT_PROFILE, PROFILES[DEFAULT_PROFILE])


def effective_color_mode(profile: DisplayProfile, requested: str | None) -> str:
    """'mono' is always allowed (hardware-independent black & white mode);
    colour only when the panel supports it."""
    if requested == "mono":
        return "mono"
    return profile.color_mode
