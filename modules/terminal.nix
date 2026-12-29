{ pkgs, ... }:
{
  environment.systemPackages = with pkgs; [ kitty ];
  environment.etc."xdg/kitty/kitty.conf".text = ''
    font_family JetBrainsMono Nerd Font Mono
    font_size 12.0
    background_opacity 1.0
    scrollback_lines 10000
    scrollback_pager_history_size 0
    repaint_delay 10
    input_delay 3
    sync_to_monitor yes
    remember_window_size no
    click_interval 0.2
    allow_remote_control no
    map ctrl+shift+left no_op
    map ctrl+shift+right no_op
    map ctrl+backspace send_text all \x17
    mouse_map alt+left press ungrabbed,grabbed mouse_click_url
  '';
  xdg.terminal-exec = {
    enable = true;
    settings = { default = [ "kitty.desktop" ]; GNOME = [ "kitty.desktop" ]; };
  };
  programs.dconf.profiles.user.databases = [{
    settings = {
      "org/gnome/settings-daemon/plugins/media-keys".custom-keybindings = [
        "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/codex-kitty/"
      ];
      "org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/codex-kitty" = {
        name = "Kitty terminal";
        command = "${pkgs.kitty}/bin/kitty --single-instance";
        binding = "<Super>t";
      };
    };
  }];
  programs.tmux = {
    enable = true;
    terminal = "tmux-256color";
    historyLimit = 10000;
    escapeTime = 10;
    extraConfig = ''
      set -g mouse on
      set -g status-interval 15
      set -ag terminal-features ',xterm-kitty:RGB'
      bind c new-window -c '#{pane_current_path}'
      bind '"' split-window -v -c '#{pane_current_path}'
      bind % split-window -h -c '#{pane_current_path}'
    '';
  };
}
