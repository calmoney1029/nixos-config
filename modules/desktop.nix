{ pkgs, ... }:
{
  # GNOME, GDM, audio and networking are inherited from the installed host.
  environment.systemPackages = with pkgs; [ kitty vscodium wl-clipboard ];
  fonts.packages = [ pkgs.nerd-fonts.jetbrains-mono ];
}
