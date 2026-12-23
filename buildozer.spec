[app]

title = Z
package.name = z
package.domain = org.agentz
source.dir = .
source.include_exts = py,md
source.exclude_dirs = .git,.venv,venv,tests,tools,bin,.buildozer,__pycache__
version = 0.1.0
requirements = python3==3.12.3,hostpython3==3.12.3,kivy==2.3.1,cryptography==46.0.3
orientation = portrait
fullscreen = 0

# SDL2 references BLUETOOTH_CONNECT (introduced in API 31); keep API 27 as the install minimum.
android.api = 31
android.minapi = 27
android.ndk = 28c
# cryptography 46.0.3 with Python 3.12 does not build for 32-bit ARM
# under the selected NDK; keep the supported 64-bit Android ABI.
android.archs = arm64-v8a
android.permissions = INTERNET
android.allow_backup = False
# Use the Kivy-2.3.1-compatible p4a revision with the tracked pip/venv compatibility patch.
p4a.branch = develop
p4a.commit = 58d21141f17c889bf8585f5665921d72028f8831
p4a.source_dir = .buildozer/android/platform/p4a-source

# Keep p4a-generated native glue as packaging infrastructure only.
# Kivy is a UI/runtime dependency, not an AI or agent framework.

[buildozer]
log_level = 2
warn_on_root = 1
