# Picked up automatically by `arklight android scaffold` (it looks in
# the parent directory of the build dir passed to it, i.e. right here
# -- see docs/Backends/ANDROID-BACKEND-IMPLEMENTATION.md's "Stage 1
# implementation notes" and arklight.cli.android's own resolution of
# arklight.config.py). Without this file, `arklight android scaffold`
# still works, it just falls back to a package id derived from the
# generic default app name (see `_resolve_app_name`/`_resolve_package_id`
# in arklight/cli/android.py).
CONFIG = {
    "android": {
        "app_name": "Hello Android",
        "package_id": "com.arklight.hello_android",
        "version_name": "1.0.0",
        "version_code": 1,
        "orientation": "portrait",
        "edge_to_edge": False,
    },
}
