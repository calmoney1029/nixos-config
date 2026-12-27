{ ... }:
{
  nix.settings = {
    experimental-features = [ "nix-command" "flakes" ];
    max-jobs = 2;
    cores = 4;
    auto-optimise-store = true;
  };
  # No disk repartitioning. Compressed swap provides headroom for builds.
  zramSwap = {
    enable = true;
    memoryPercent = 25;
  };
  services.fstrim.enable = true;
}
