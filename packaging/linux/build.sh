#!/usr/bin/env bash
set -euo pipefail
version=1.5.12
revision=4
deb_version="$version-$revision"
name=mp3-duplicate-finder
root="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$root"
out="$root/linux-dist"
work="$root/linux-build"
mkdir -p "$out" "$work"
cmake -S core -B "$work/core" -DCMAKE_BUILD_TYPE=Release
cmake --build "$work/core" --parallel
ctest --test-dir "$work/core" --output-on-failure
cp "$work/core/libmp3finder_core.so" source/
python -m py_compile source/*.py
python -m unittest discover -s source -p 'test_concerts.py'
python -m unittest discover -s source -p 'test_artist_clean.py'
python -m unittest discover -s source -p 'test_scan_cancel.py'
python -m unittest discover -s source -p 'test_acoustid.py'
xvfb-run -a -s '-screen 0 1680x1050x24 -dpi 96' python source/test_desktop_ui.py
python -m PyInstaller --noconfirm --clean --onefile --noupx \
    --name "$name" --distpath "$work/frozen" --workpath "$work/pyinstaller" \
    --specpath "$work" --add-binary "$root/source/libmp3finder_core.so:." \
    --add-data "$root/packaging/linux/icons/256.png:." \
    --add-data "$root/packaging/linux/icons/48.png:." \
    "$root/source/mp3_duplikaty.py"
binary="$work/frozen/$name"
ffmpeg -hide_banner -loglevel error -y -f lavfi -i 'sine=frequency=440:sample_rate=44100' \
    -t 20 -metadata artist='Kondar Test' -metadata title='Test MP3' -q:a 4 "$work/test.mp3"
XDG_CONFIG_HOME="$work/config" xvfb-run -a -s '-screen 0 1680x1050x24 -dpi 96' \
    "$binary" --self-test "$work/test.mp3"
SDL_AUDIODRIVER=dummy ffplay -nodisp -autoexit -loglevel error -t 1 "$work/test.mp3"
file "$binary"
portable="$work/portable"
mkdir -p "$portable/licenses"
install -m 755 "$binary" "$portable/$name"
install -m 644 packaging/linux/mp3-duplicate-finder.desktop "$portable/"
install -m 644 packaging/linux/icons/256.png "$portable/$name.png"
install -m 644 packaging/linux/README.txt "$portable/README.txt"
cat >"$portable/APP_LICENSE.txt" <<'NOTICE'
MP3 Duplicate Finder — Copyright © 2026 Konrad Astachow (Kondar).
All rights reserved for the application source. Third-party components
retain their respective licenses.
NOTICE
cat >"$portable/THIRD_PARTY_NOTICES.txt" <<'NOTICE'
Linux frozen application includes Python, Tcl/Tk, PyInstaller bootloader,
Mutagen, and runtime libraries. See licenses/ and installed component
versions. Upstream projects: https://python.org/ https://www.tcl.tk/
https://pyinstaller.org/ https://mutagen.readthedocs.io/
External FFmpeg/ffplay and Chromaprint/fpcalc are NOT redistributed:
install using your distribution's packages.
NOTICE
python -m pip freeze > "$portable/licenses/python-packages.txt"
python - "$portable/licenses" <<'PY'
import importlib.metadata as md
from pathlib import Path
import shutil, sys
out = Path(sys.argv[1])
for dist in md.distributions():
    for path in dist.files or []:
        if path.name.lower().startswith(("license", "copying", "notice")) and ".dist-info" in str(path):
            src=Path(dist.locate_file(path))
            if src.is_file():
                dest=out/dist.metadata["Name"]/path.name
                dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src,dest)
PY
for component in python3.10 libpython3.10-stdlib libtcl8.6 libtk8.6 libstdc++6 libgcc-s1; do
    if [[ -f /usr/share/doc/$component/copyright ]]; then
        cp -L "/usr/share/doc/$component/copyright" "$portable/licenses/$component.txt"
    fi
done
tar -C "$work" --transform "s,^portable,$name-$version-r$revision-linux-x86_64," -czf "$out/$name-$version-r$revision-linux-x86_64.tar.gz" portable
# Debian package: frozen executable, desktop entry, notices.
deb="$work/deb"
install -d "$deb/DEBIAN" "$deb/usr/bin" "$deb/usr/share/applications" "$deb/usr/share/doc/$name"
install -m 755 "$binary" "$deb/usr/bin/$name"
install -m 644 packaging/linux/mp3-duplicate-finder.desktop "$deb/usr/share/applications/"
desktop-file-validate "$deb/usr/share/applications/$name.desktop"
for size in 48 128 256; do
    install -Dm644 "packaging/linux/icons/$size.png" "$deb/usr/share/icons/hicolor/${size}x${size}/apps/$name.png"
done
cp -a "$portable"/{README.txt,APP_LICENSE.txt,THIRD_PARTY_NOTICES.txt,licenses} "$deb/usr/share/doc/$name/"
cp "$portable/APP_LICENSE.txt" "$deb/usr/share/doc/$name/copyright"
cat >"$deb/DEBIAN/control" <<CONTROL
Package: $name
Version: $deb_version
Section: sound
Priority: optional
Architecture: amd64
Maintainer: Konrad Astachow (Kondar) <kondar@int.pl>
Depends: libc6 (>= 2.35), libstdc++6, ffmpeg, libchromaprint-tools, xdg-utils, fonts-dejavu-core, libx11-6, libxext6, libxrender1, libxft2, libfontconfig1
Description: MP3 Duplicate Finder with native C++ fingerprint comparator
 Find duplicate recordings, inspect MP3 tags and organize music.
CONTROL
dpkg-deb --root-owner-group --build "$deb" "$out/${name}_${deb_version}_amd64.deb"
dpkg-deb --info "$out/${name}_${deb_version}_amd64.deb"
dpkg-deb --extract "$out/${name}_${deb_version}_amd64.deb" "$work/deb-test"
XDG_CONFIG_HOME="$work/config" xvfb-run -a "$work/deb-test/usr/bin/$name" --self-test "$work/test.mp3"
# RPM is built from the same tested x86_64 ELF; dependencies use executable
# paths so a distro can choose ffmpeg-free or other suitable providers.
rpmtop="$work/rpm"
mkdir -p "$rpmtop"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}
cat >"$rpmtop/SPECS/$name.spec" <<SPEC
Name: $name
Version: $version
Release: $revision
Summary: MP3 Duplicate Finder with C++ fingerprint comparator
License: Proprietary and bundled third-party licenses
BuildArch: x86_64
AutoReqProv: no
Requires: /usr/bin/ffmpeg, /usr/bin/ffplay, /usr/bin/fpcalc, /usr/bin/xdg-open
Requires: glibc >= 2.35
%description
Find duplicate recordings, inspect ID3 tags and organize music.
%install
install -Dm755 "$binary" "%{buildroot}%{_bindir}/$name"
install -Dm644 "$root/packaging/linux/$name.desktop" "%{buildroot}%{_datadir}/applications/$name.desktop"
install -Dm644 "$root/packaging/linux/icons/48.png" "%{buildroot}%{_datadir}/icons/hicolor/48x48/apps/$name.png"
install -Dm644 "$root/packaging/linux/icons/128.png" "%{buildroot}%{_datadir}/icons/hicolor/128x128/apps/$name.png"
install -Dm644 "$root/packaging/linux/icons/256.png" "%{buildroot}%{_datadir}/icons/hicolor/256x256/apps/$name.png"
install -d "%{buildroot}%{_datadir}/doc/$name"
cp -a "$portable"/*.txt "$portable/licenses" "%{buildroot}%{_datadir}/doc/$name/"
%files
%{_bindir}/$name
%{_datadir}/applications/$name.desktop
%{_datadir}/icons/hicolor/48x48/apps/$name.png
%{_datadir}/icons/hicolor/128x128/apps/$name.png
%{_datadir}/icons/hicolor/256x256/apps/$name.png
%{_datadir}/doc/$name
SPEC
# Preserve the PyInstaller ELF appended archive; do not strip/objcopy it.
rpmbuild -bb --define "_topdir $rpmtop" --define '__os_install_post %{nil}' --define 'debug_package %{nil}' "$rpmtop/SPECS/$name.spec"
cp "$rpmtop"/RPMS/x86_64/*.rpm "$out/"
rpm -qip "$out"/*.rpm
rpm -qlp "$out"/*.rpm
mkdir -p "$work/rpm-test"
(cd "$work/rpm-test"; rpm2cpio "$out"/*.rpm | cpio -id --quiet)
cmp "$binary" "$work/rpm-test/usr/bin/$name"
XDG_CONFIG_HOME="$work/config" xvfb-run -a "$work/rpm-test/usr/bin/$name" --self-test "$work/test.mp3"
(cd "$out"; sha256sum *.deb *.rpm *.tar.gz > SHA256SUMS.txt; sha256sum -c SHA256SUMS.txt)
(cd "$out"; for artifact in *.deb *.rpm *.tar.gz; do sha256sum "$artifact" > "$artifact.sha256"; done)


