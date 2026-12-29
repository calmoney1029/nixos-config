{ ... }:
{
  nix.settings = {
    experimental-features = [ "nix-command" "flakes" ];
    max-jobs = 1;
    cores = 4;
    auto-optimise-store = true;
  };
  # Limit peak turbo on this thermally constrained i5-9300H. The Intel
  # P-state driver still adjusts frequency dynamically with power profiles.
  systemd.tmpfiles.rules = [
    "w /sys/devices/system/cpu/intel_pstate/max_perf_pct - - - - 80"
  ];
  # No disk repartitioning. Compressed swap provides headroom for builds.
  zramSwap = {
    enable = true;
    memoryPercent = 25;
  };
  services.fstrim.enable = true;
}
