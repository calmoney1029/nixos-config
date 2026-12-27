{
  description = "Calmoney's Acer GNOME engineering workstation";

  # Exact revision from the installed NixOS 26.11 channel.
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/6aa7b2cef3e53e8098d6f01a7dc8f54b350f4957";

  outputs = { self, nixpkgs }: let
    system = "x86_64-linux";
    pkgs = import nixpkgs {
      inherit system;
      config.allowUnfree = true;
      config.cudaCapabilities = [ "7.5" ];
    };
    baseModules = [
      ./host/configuration.nix
      ./modules/desktop.nix
      ./modules/development.nix
      ./modules/engineering.nix
      ./modules/ai.nix
      ./modules/performance.nix
    ];
    mkHost = extraModules: nixpkgs.lib.nixosSystem {
      inherit system;
      modules = baseModules ++ extraModules;
    };
  in {
    nixosConfigurations = {
      nixos = mkHost [];
      nixos-nvidia = mkHost [ ./modules/nvidia-optional.nix ];
    };
    devShells.${system} = import ./shells { inherit pkgs; };
  };
}
