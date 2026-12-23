[app]

title = Z
package.name = z
package.domain = org.agentz
source.dir = .
source.include_exts = py,md
source.exclude_dirs = .git,.venv,venv,tests,tools,bin,.buildozer,__pycache__
version = 0.1.0
requirements = python3==3.12.3,hostpython3==3.12.3,kivy==2.3.1
orientation = portrait
fullscreen = 0

# Project requirement: support Android 8.1 (API 27); actual device testing remains mandatory.
android.api = 27
android.minapi = 27
android.ndk = 28c
android.archs = arm64-v8a, armeabi-v7a
android.permissions =
android.allow_backup = False
p4a.commit = 58d21141f17c889bf8585f5665921d72028f8831

# Keep p4a-generated native glue as packaging infrastructure only.
# Kivy is a UI/runtime dependency, not an AI or agent framework.

[buildozer]
log_level = 2
warn_on_root = 1
