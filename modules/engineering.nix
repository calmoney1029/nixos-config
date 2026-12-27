{ pkgs, ... }:
{
  # Serial/USB diagnostics. Add dialout membership only when flashing hardware.
  environment.systemPackages = with pkgs; [ pciutils usbutils lm_sensors nvme-cli sysstat dnsutils ];
  # Compilers, HDL, CAD and scientific libraries are grouped in shells/.
}
