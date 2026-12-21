#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Build the release files: only what installing the driver needs, from the committed
# tree (git HEAD), not the working copy.
#
#   tools/make_release.sh 0.6   -> dist/canon-pro10-driver-0.6.zip   (to download by hand)
#                                  dist/canon-pro10-driver.tar.gz    (the README's one-line
#                                  dist/uninstall.sh                  install and uninstall)
#                                  dist/SHA256SUMS                   (of those three)
#
# The zip holds one folder, canon-pro10-driver-VERSION/, laid out as driver/ is:
# install.sh, uninstall.sh, pro10-maintenance, ppd/, src/ (the filters' C source,
# which install.sh compiles), README.md (the main one) and LICENSE. The tar.gz holds
# the same as canon-pro10-driver/: its name and folder don't change between versions,
# so .../releases/latest/download/canon-pro10-driver.tar.gz is always the newest.
# The release's install.sh carries the SHA-256 of each file it installs (its
# checksums='' line, filled in here) and checks them before it installs anything.
set -eu
version=${1:?usage: tools/make_release.sh VERSION}
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"

nick=$(git show HEAD:driver/ppd/canon-pro10.ppd | sed -n 's/^\*NickName: "Canon PIXMA PRO-10, open driver \(.*\)"$/\1/p')
[ "$nick" = "$version" ] || { echo "the committed PPD says version '$nick', not '$version'" >&2; exit 1; }
git diff --quiet HEAD -- driver README.md LICENSE ||
  echo "note: driver/, README.md or LICENSE have uncommitted changes; the zip has the committed ones" >&2

name=canon-pro10-driver-$version
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git archive --format=tar HEAD README.md LICENSE driver/install.sh driver/uninstall.sh \
  driver/pro10-maintenance driver/ppd/canon-pro10.ppd driver/src | tar -x -C "$tmp"
mkdir "$tmp/$name"
mv "$tmp/README.md" "$tmp/LICENSE" "$tmp/driver/"* "$tmp/$name/"

# Checksums into install.sh: every file it lists in files=, which must be all of src/.
inst="$tmp/$name/install.sh"
files=$(sed -n 's/^files="\(.*\)"$/\1/p' "$inst")
[ -n "$files" ] && grep -qx "checksums=''" "$inst" ||
  { echo "install.sh has no files=\"...\" or checksums='' line" >&2; exit 1; }
for f in $(cd "$tmp/$name" && find src -type f | sort); do
  case " $files " in *" $f "*) ;; *) echo "$f is not in install.sh's files=" >&2; exit 1 ;; esac
done
sums=$(cd "$tmp/$name" && sha256sum $files)
SUMS=$sums awk '$0 == "checksums=\047\047" { printf "checksums=\047%s\047\n", ENVIRON["SUMS"]; next } { print }' \
  "$inst" > "$tmp/install.sh.new"
mv "$tmp/install.sh.new" "$inst"
chmod 0755 "$inst"
sh "$inst" --check >/dev/null || { echo "the release's install.sh --check fails" >&2; exit 1; }

mkdir -p dist
rm -f "dist/$name.zip" dist/canon-pro10-driver.tar.gz dist/uninstall.sh dist/SHA256SUMS
(cd "$tmp" && TZ=UTC zip -q -r -X "$root/dist/$name.zip" "$name")
cp -a "$tmp/$name" "$tmp/canon-pro10-driver"
tar -C "$tmp" --owner=0 --group=0 --numeric-owner -czf dist/canon-pro10-driver.tar.gz canon-pro10-driver
cp "$tmp/$name/uninstall.sh" dist/uninstall.sh
(cd dist && sha256sum "$name.zip" canon-pro10-driver.tar.gz uninstall.sh > SHA256SUMS)
echo "dist/$name.zip:"
unzip -l "dist/$name.zip" | sed -n '4,$p'
echo "dist/canon-pro10-driver.tar.gz: the same, in canon-pro10-driver/"
echo "dist/uninstall.sh"
echo "dist/SHA256SUMS:"
sed 's/^/  /' dist/SHA256SUMS
