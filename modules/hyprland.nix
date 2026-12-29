{ config, lib, pkgs, ... }:
let
  sessionTarget = "hyprland-session.target";
  sessionService = description: command: {
    inherit description;
    wantedBy = [ sessionTarget ];
    partOf = [ sessionTarget ];
    path = [ "/run/current-system/sw" ];
    serviceConfig = {
      ExecStart = command;
      Restart = "on-failure";
      RestartSec = 2;
    };
  };
  kittyCwd = pkgs.writeShellApplication {
    name = "hypr-kitty-cwd";
    runtimeInputs = [ config.programs.hyprland.package pkgs.jq pkgs.procps pkgs.coreutils pkgs.kitty ];
    text = ''
      # Each Hyprland Kitty window has its own process. Resolve the focused
      # terminal's foreground process group without enabling remote control.
      pid=$(hyprctl activewindow -j | jq -r 'select(.class == "kitty") | .pid // empty')
      cwd=$HOME
      if [[ "$pid" =~ ^[0-9]+$ ]]; then
        while read -r group; do
          if [[ "$group" =~ ^[1-9][0-9]*$ ]]; then
            candidate=$(readlink -f "/proc/$group/cwd" 2>/dev/null || true)
            if [[ -n "$candidate" && -d "$candidate" ]]; then
              cwd=$candidate
              break
            fi
          fi
        done < <(ps --ppid "$pid" -o tpgid=)
      fi
      exec kitty --directory "$cwd"
    '';
  };
  hotkeys = pkgs.writeShellApplication {
    name = "hypr-hotkeys";
    runtimeInputs = [ config.programs.hyprland.package pkgs.jq pkgs.fuzzel ];
    text = ''
      bindings=$(hyprctl -j binds | jq --rawfile guide ${./hyprland/hotkeys.tsv} -f ${./hyprland/hotkeys.jq})
      rows=$(jq -r 'sort_by(if .key == "Right Alt + F1" then 0 else 1 end)[] | "\(.key)    —    \(.action)"' <<< "$bindings")
      if [[ "''${1:-}" == --list ]]; then
        printf '%s\n' "$rows"
        exit 0
      fi
      printf '%s\n' "$rows" | fuzzel --dmenu --config=/etc/xdg/fuzzel/hyprland.ini \
        --width=86 --lines=20 --prompt='Hotkeys: ' --placeholder='Search keys or actions' >/dev/null || exit "$?"
    '';
  };
  screenshotText = pkgs.writeShellApplication {
    name = "hypr-screenshot-text";
    runtimeInputs = with pkgs; [ grim slurp wl-clipboard libnotify
      (tesseract.override { enableLanguages = [ "eng" ]; }) ];
    text = ''
      region=$(slurp) || exit 0
      result=$(grim -g "$region" - | tesseract stdin stdout -l eng)
      if [[ -z "''${result//[[:space:]]/}" ]]; then
        notify-send "Screenshot OCR" "No text recognized"
        exit 0
      fi
      printf '%s' "$result" | wl-copy --type text/plain
      notify-send "Screenshot OCR" "Recognized text copied to clipboard"
    '';
  };
in {
  programs.hyprland = {
    enable = true;
    xwayland.enable = true;
  };
  programs.hyprlock.enable = true;
  # The stock service is attached to every graphical session. This module
  # supplies the equivalent service scoped exclusively to Hyprland.
  services.hypridle.enable = lib.mkForce false;

  environment.systemPackages = with pkgs; [
    waybar fuzzel mako hypridle hyprpolkitagent hyprshutdown
    networkmanagerapplet blueman brightnessctl pavucontrol
    grim slurp libnotify kittyCwd screenshotText hotkeys
  ];
  environment.etc = {
    "xdg/hypr/hyprland.lua".source = ./hyprland/hyprland.lua;
    "xdg/hypr/hypridle.conf".source = ./hyprland/hypridle.conf;
    "xdg/hypr/hyprlock.conf".source = ./hyprland/hyprlock.conf;
    "xdg/waybar/hyprland.json".source = ./hyprland/waybar.json;
    "xdg/waybar/hyprland.css".source = ./hyprland/waybar.css;
    "xdg/fuzzel/hyprland.ini".source = ./hyprland/fuzzel.ini;
  };

  # Leave GNOME's portal preferences intact. Hyprland uses its own capture
  # backend and GTK for file selection, with the existing login keyring.
  xdg.portal.config.hyprland = {
    default = [ "hyprland" "gtk" ];
    "org.freedesktop.impl.portal.FileChooser" = [ "gtk" ];
    "org.freedesktop.impl.portal.Secret" = [ "gnome-keyring" ];
  };
  xdg.terminal-exec.settings.Hyprland = [ "kitty.desktop" ];

  # Hyprland 0.57 manages its native session target and environment. These
  # processes are started and stopped with that session, rather than GNOME.
  systemd.user.services = {
    hyprland-waybar = sessionService "Hyprland status bar"
      "${pkgs.waybar}/bin/waybar -c /etc/xdg/waybar/hyprland.json -s /etc/xdg/waybar/hyprland.css";
    hyprland-idle = sessionService "Hyprland idle and sleep locking"
      "${pkgs.hypridle}/bin/hypridle -c /etc/xdg/hypr/hypridle.conf";
    hyprland-notifications = sessionService "Hyprland notifications" "${pkgs.mako}/bin/mako";
    hyprland-network = sessionService "Hyprland network tray" "${pkgs.networkmanagerapplet}/bin/nm-applet --indicator";
    hyprland-polkit = sessionService "Hyprland authentication agent" "${pkgs.hyprpolkitagent}/libexec/hyprpolkitagent";
  };
}
