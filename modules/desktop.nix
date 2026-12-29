{ config, lib, pkgs, pinpamSource, ... }:
let
  pinpam = pkgs.rustPlatform.buildRustPackage {
    pname = "pinpam";
    version = "0.0.5";
    src = pinpamSource;
    cargoLock.lockFile = "${pinpamSource}/Cargo.lock";
    nativeBuildInputs = [ pkgs.pkg-config pkgs.rustPlatform.bindgenHook ];
    buildInputs = [ pkgs.linux-pam pkgs.tpm2-tss pkgs.openssl ];
    cargoBuildFlags = [ "-p" "pinpam-pam" "-p" "pinutil" ];
    cargoTestFlags = [ "-p" "pinpam-pam" "-p" "pinutil" "-p" "pinpam-core" ];
    postInstall = ''
      mkdir -p $out/lib/security
      mv $out/lib/libpinpam.so $out/lib/security/
    '';
  };
  pinRule = service: {
    control = "sufficient";
    modulePath = "${pinpam}/lib/security/libpinpam.so";
    order = service.rules.auth.unix.order + 10;
    args = [ "use_first_pass" ];
  };
  login = config.security.pam.services.login;
in {
  # Only graphical sign-in and Hyprlock accept the TPM-backed PIN.
  # The ordinary Unix password is checked first, and remains a fallback.
  security.pam.services = {
    gdm-password.rules.auth.login.modulePath = lib.mkForce "gdm-pin-auth";
    gdm-pin-auth = {
      useDefaultRules = false;
      rules.auth = (lib.mapAttrs (_: rule: {
        inherit (rule) order control modulePath args;
      }) (lib.filterAttrs (_: rule: rule.enable) login.rules.auth)) // {
        pinpam = pinRule login;
      };
    };
    hyprlock.rules.auth.pinpam = pinRule config.security.pam.services.hyprlock;
  };
  users.groups.pinpam = {};
  services.udev.extraRules = ''
    KERNEL=="tpmrm[0-9]*", MODE="0660", GROUP="pinpam"
  '';
  security.wrappers.pinutil = {
    source = "${pinpam}/bin/pinutil";
    owner = "root";
    group = "pinpam";
    setgid = true;
  };
  environment.etc."pinpam/policy" = {
    mode = "0644";
    text = ''
      pin_min_length=4
      pin_max_length=8
      pin_lockout_max_attempts=5
      pinutil_path=/run/wrappers/bin/pinutil
      tcti=device:/dev/tpmrm0
    '';
  };

  # GNOME, GDM, audio and networking are inherited from the installed host.
  environment.systemPackages = with pkgs; [ vscodium wl-clipboard libva-utils ];
  # Intel UHD 630 hardware video decoding (VA-API).
  hardware.graphics.extraPackages = [ pkgs.intel-media-driver ];
  fonts.packages = [ pkgs.nerd-fonts.jetbrains-mono ];
}
