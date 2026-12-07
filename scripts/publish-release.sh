#!/bin/bash
# Build the Android Dualboot app, signed with the release key, and publish it
# as a GitHub release of this repository with the SHA256SUMS its updater
# requires.  On the Fedora port the Linux app itself comes from the port's
# dnf repository, so a release carries only the APK.
#   DUALBOOT_SIGNING=../keys/dualboot-release.properties scripts/publish-release.sh [OUT]
#       builds into OUT (default: a temporary folder) and stops there
#   ... scripts/publish-release.sh --publish [OUT]
#       also creates the release v<version> on kat1ewolf/galaxy-companion
#   PRERELEASE=1   mark it as a pre-release: the updater, which asks GitHub
#                  for the latest release, does not offer it
# The APK must be signed with the release key every time: Android only
# installs an update signed like the app already installed.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
gh=${GH:-gh}
release_repo=kat1ewolf/galaxy-companion
publish=0
[ "${1:-}" = --publish ] && { publish=1; shift; }
version=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$repo/packaging/galaxy-companion/usr/lib/galaxy-companion/galaxy_companion/__init__.py")
[ -n "$version" ] || { echo "no VERSION in __init__.py" >&2; exit 1; }
out=${1:-$(mktemp -d)}
mkdir -p "$out"
apk=galaxy-companion-dualboot_${version}.apk
[ -f "${DUALBOOT_SIGNING:-}" ] || { echo "Set DUALBOOT_SIGNING to the release signing properties file" >&2; exit 1; }
engine=${ENGINE:-$(command -v docker || command -v podman)}
# Builds the release APK and runs the app's unit tests.
"$repo/ci/android/build.sh" assembleRelease
cp "$repo/android/dualboot/app/build/outputs/apk/release/app-release.apk" "$out/$apk"
# An unsigned or debug-signed APK would never install over a released one.
# (Read whole first: grep -q closing the pipe early would fail it under pipefail.)
certs=$("$engine" run --rm -v "$out":/out:z galaxy-companion-android \
	/opt/android-sdk/build-tools/35.0.0/apksigner verify --print-certs "/out/$apk" 2>/dev/null) || true
grep -q 'CN=Galaxy Companion Dualboot, O=kat1ewolf' <<<"$certs" \
	|| { echo "$apk is not signed with the release key" >&2; exit 1; }
(cd "$out" && sha256sum "$apk" > SHA256SUMS)
echo "publish-release: $out/$apk"
[ "$publish" = 1 ] || exit 0
notes=$(python3 - "$repo/packaging/galaxy-companion/usr/share/metainfo/io.github.agcarbajo.GalaxyCompanion.metainfo.xml" "$version" <<'PY'
import sys, xml.etree.ElementTree as ET
for release in ET.parse(sys.argv[1]).iter("release"):
    if release.get("version") == sys.argv[2]:
        items = [" ".join("".join(item.itertext()).split()) for item in release.iter("li")]
        if items:
            print("\n".join("- " + item for item in items))
        else:
            print("\n\n".join("".join(p.itertext()).strip() for p in release.iter("p")))
PY
)
"$gh" release create "v$version" "$out/$apk" "$out/SHA256SUMS" \
	--repo "$release_repo" --title "Galaxy Companion Dualboot $version" \
	--notes "${notes:-The Galaxy Companion Dualboot app for Android, $version.}" \
	${PRERELEASE:+--prerelease}
