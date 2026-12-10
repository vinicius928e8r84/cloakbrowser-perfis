from __future__ import annotations

from typing import Any

from .profile_os import fingerprint_platform, stored_scale
from .runtime import RuntimeConfig


def fingerprint_args(profile: dict[str, Any], runtime: RuntimeConfig) -> list[str]:
    args: list[str] = []
    if runtime.viewer_mode == "vnc":
        args.append("--use-angle=swiftshader")

    seed = profile.get("fingerprint_seed")
    if seed is not None:
        args.append(f"--fingerprint={seed}")

    args.append(f"--fingerprint-platform={fingerprint_platform(profile, runtime.host_os)}")
    if runtime.viewer_mode != "vnc":
        args.append(f"--force-device-scale-factor={stored_scale(profile, runtime.host_os):g}")

    gpu_family = profile.get("gpu_family", "auto")
    if runtime.host_os != "macos":
        if gpu_family == "nvidia":
            args.append("--fingerprint-gpu-vendor=NVIDIA")
        elif gpu_family == "intel":
            args.append("--fingerprint-gpu-vendor=Intel")

    if profile.get("allow_3p_cookies", False):
        args.append("--fingerprint-allow-3p-cookies")
    if profile.get("transparent_proxy", False):
        args.append("--fingerprint-transparent-proxy")
    if profile.get("portable_cookies", False):
        args.append("--fingerprint-portable-cookies")
    engine = profile.get("search_engine") or "google"
    if engine != "google":
        args.append(f"--fingerprint-search-engine={engine}")

    sw = profile.get("screen_width")
    sh = profile.get("screen_height")
    if sw:
        args.append(f"--fingerprint-screen-width={sw}")
    if sh:
        args.append(f"--fingerprint-screen-height={sh}")

    return args
