# For Fedora. Not tried yet: written from the Fedora packaging guidelines. Version needs a published one.
Name:           terppilot
Version:        0.5.0
Release:        1%{?dist}
Summary:        Voice assistant that works in your own apps
License:        Apache-2.0
URL:            https://github.com/OnlyTerp/TerpPilot
Source0:        %{url}/archive/refs/tags/v%{version}.tar.gz
BuildArch:      noarch
BuildRequires:  desktop-file-utils
Requires:       python3 >= 3.10
Requires:       python3-pip python3-gobject python3-cairo python3-dbus python3-numpy python3-xlib at-spi2-core gtk3
Recommends:     python3-pillow gtk-layer-shell wl-clipboard xclip libsecret pipewire-utils espeak-ng pulseaudio-utils playerctl
Recommends:     brightnessctl grim tesseract tesseract-langpack-eng libayatana-appindicator-gtk3 libnotify

%description
Talk or type, and TerpPilot opens apps, presses buttons, fills in forms and
moves windows for you, on X11 and on Wayland. Run "terppilot setup" once as
yourself, without sudo: it gets speech and connects a model for longer
requests, and asks before each download.

%prep
%autosetup -n TerpPilot-%{version}

%build

%install
bash linux/packaging/stage.sh %{buildroot}

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/org.onlyterp.TerpPilot.desktop

%files
%license LICENSE
%{_bindir}/terppilot
%{_datadir}/terppilot/
%{_datadir}/applications/org.onlyterp.TerpPilot.desktop
%{_datadir}/icons/hicolor/scalable/apps/org.onlyterp.TerpPilot.svg
%{_mandir}/man1/terppilot.1*
