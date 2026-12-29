{ pkgs, ... }:
{
  # GNOME, GDM, audio and networking are inherited from the installed host.
  environment.systemPackages = with pkgs; [ vscodium wl-clipboard libva-utils ];
  # Intel UHD 630 hardware video decoding (VA-API).
  hardware.graphics.extraPackages = [ pkgs.intel-media-driver ];
  fonts.packages = [ pkgs.nerd-fonts.jetbrains-mono ];
}
