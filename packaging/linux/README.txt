MP3 Duplicate Finder 1.5.12 (wydanie Linux r4) — Glassy Desktop C++ (Linux x86_64)
Autor: Konrad Astachow (Kondar), kondar@int.pl
Wersja linuksowa zachowuje interfejs, odcisk audio przed ID3, koncerty,
Grupuj / Group, CSV, edycję tagów i odsłuch 15 sekund.

DEB (Zorin OS 17/18, Ubuntu 22.04 lub nowsze, Linux Mint 21 lub nowszy,
Debian 12/13; x86_64):
  sudo apt install ./mp3-duplicate-finder_1.5.12-4_amd64.deb
  mp3-duplicate-finder

RPM (Fedora i inne dystrybucje RPM z odpowiednimi zależnościami; x86_64):
  sudo dnf install ./mp3-duplicate-finder-1.5.12-4.x86_64.rpm
  mp3-duplicate-finder
  Pakiet wymaga dostępu do ffmpeg, ffplay i fpcalc z repozytoriów systemu.
  Dostępność zależy od dystrybucji i jej konfiguracji.

Portable (tar.gz): rozpakuj, uruchom plik mp3-duplicate-finder.
  Ubuntu / Zorin / Mint / Debian:
    sudo apt install ffmpeg libchromaprint-tools xdg-utils fonts-dejavu-core
  Fedora:
    sudo dnf install ffmpeg-free chromaprint-tools xdg-utils dejavu-sans-fonts
    Jeżeli ffplay nie jest dostępny, doinstaluj dostawcę /usr/bin/ffplay.
  Arch Linux:
    sudo pacman -S ffmpeg chromaprint xdg-utils ttf-dejavu
  ./mp3-duplicate-finder
  Wymagany Linux x86_64 z glibc >= 2.35, X11/XWayland, bibliotekami
  graficznymi i dźwiękowymi; nie wymaga osobnej instalacji Pythona.
  Arch i inne nieprzetestowane dystrybucje: zgodność nie jest gwarantowana.

Ustawienia: ~/.config/Mp3DuplicateFinder/settings.json
(domyślnie, z uwzględnieniem XDG_CONFIG_HOME).
Logi: ~/.local/state/Mp3DuplicateFinder/
Przed przeniesieniem plików zweryfikuj wyniki. Program nie nadpisuje nazw.
Weryfikacja LIVE z sieci wymaga klucza AcoustID i internetu. Zgodność audio
i tagów nie jest dowodem, że nagranie pochodzi z koncertu.
Nie dołączamy ffmpeg, ffplay ani fpcalc: są narzędziami systemowymi.
Sprawdź sumy SHA256 przed uruchomieniem.


AcoustID: publiczny klucz klienta aplikacji jest wbudowany. Można go
nadpisać lokalnie: mp3-duplicate-finder --set-acoustid-key lub w GUI:
O programie -> Ustaw klucz AcoustID.
Wydanie zawiera własną ikonę i identyfikator okna w doku.
r4 automatycznie zastępuje odrzucony klucz z r3; własne inne klucze
pozostają bez zmian. Test: mp3-duplicate-finder --check-acoustid-key.
Przerwanie po pierwszym odrzuceniu klucza lub limicie zapytań HTTP 429.
Przerwanie analizy: program przełącza na Wszystkie, zachowuje odczytane
odciski i tagi. Niepełne grupy duplikatów nie są sugerowane do przeniesienia.
Można ponownie kliknąć Skanuj lub zapisać bazę CSV.

