{ lib, stdenvNoCC, python3, gtk3, gtk-layer-shell, gobject-introspection, glib, pango, harfbuzz, gdk-pixbuf, at-spi2-core, makeWrapper, makeDesktopItem }:
let
  python = python3.withPackages (ps: [ ps.pygobject3 ps.pycairo ]);
  desktopItem = makeDesktopItem {
    name = "desktop-pet";
    desktopName = "Desktop Pet";
    exec = "desktop-pet";
    icon = "face-smile";
    categories = [ "Utility" "Amusement" ];
    terminal = false;
  };
in stdenvNoCC.mkDerivation {
  pname = "desktop-pet";
  version = "1.0.0";
  src = ./pet.py;
  dontUnpack = true;
  nativeBuildInputs = [ makeWrapper ];
  installPhase = ''
    mkdir -p $out/bin $out/share/desktop-pet $out/share/applications
    cp $src $out/share/desktop-pet/pet.py
    cp ${desktopItem}/share/applications/* $out/share/applications/
    makeWrapper ${python}/bin/python3 $out/bin/desktop-pet \
      --add-flags "$out/share/desktop-pet/pet.py" \
      --prefix GI_TYPELIB_PATH : "${lib.makeSearchPath "lib/girepository-1.0" [ gtk3 gtk-layer-shell gobject-introspection glib.out pango.out harfbuzz gdk-pixbuf at-spi2-core ]}"
  '';
}
