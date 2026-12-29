{
  description = "Calmoney's Acer GNOME engineering workstation";

  # Exact revision from the installed NixOS 26.11 channel.
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/6aa7b2cef3e53e8098d6f01a7dc8f54b350f4957";

  inputs.pinpam = {
    url = "github:RazeLighter777/pinpam/f9e0fb2ec60af5ee6b76413bdcad421aefa202f4";
    flake = false;
  };

  outputs = { self, nixpkgs, pinpam }: let
    system = "x86_64-linux";
    pkgs = import nixpkgs {
      inherit system;
      config.allowUnfree = true;
      config.cudaCapabilities = [ "7.5" ];
    };
    # Pinned upstream CLI release with background-output write fixes. Keep the
    # original nixpkgs package available for rollback without updating NixOS.
    antigravityUpdated = pkgs.antigravity-cli.overrideAttrs (old: {
      version = "1.6.5";
      src = pkgs.fetchurl {
        url = "https://storage.googleapis.com/antigravity-public/antigravity-cli/1.6.5-6454823827144704/linux-x64/cli_linux_x64.tar.gz";
        hash = "sha256-VP9gAE/ujyU49rc+VluRMjPwOdZDquoVyvZKB72Mraw=";
      };
      passthru = old.passthru // { wholeVersion = "1.6.5-6454823827144704"; };
    });
    baseModules = [
      ./host/configuration.nix
      ./modules/desktop.nix
      ./modules/hyprland.nix
      ./modules/terminal.nix
      ./modules/development.nix
      ./modules/engineering.nix
      ./modules/ai.nix
      ./modules/performance.nix
    ];
    mkHost = extraModules: nixpkgs.lib.nixosSystem {
      inherit system;
      modules = baseModules ++ [
        {
          _module.args.pinpamSource = pinpam;
          # Permanent laptop applications, including the selected local AI tools.
          environment.systemPackages = with self.packages.${system}; [
            chrome agent-browser antigravity-cli ollama-cpu ollama-vulkan-command desktop-pet
          ];
        }
      ] ++ extraModules;
    };
  in {
    packages.${system} = {
      desktop-pet = pkgs.callPackage ./apps/desktop-pet {};
      # On-demand applications, without realizing a development-shell toolchain.
      inherit (pkgs) duckdb mold ollama-cpu ollama-vulkan vulkan-tools ccache;
      # Keep both inference backends available under distinct command names.
      ollama-vulkan-command = pkgs.writeShellScriptBin "ollama-vulkan" ''
        exec ${pkgs.ollama-vulkan}/bin/ollama "$@"
      '';
      antigravity-cli = antigravityUpdated;
      antigravity-cli-previous = pkgs.antigravity-cli;
      tesseract-eng = pkgs.tesseract.override { enableLanguages = [ "eng" ]; };
      chrome = pkgs.google-chrome;
      agent-browser = pkgs.symlinkJoin {
        name = "agent-browser-workstation";
        paths = [ pkgs.agent-browser ];
        nativeBuildInputs = [ pkgs.makeWrapper ];
        postBuild = ''
          wrapProgram $out/bin/agent-browser \
            --set-default AGENT_BROWSER_EXECUTABLE_PATH ${pkgs.google-chrome}/bin/google-chrome-stable
        '';
      };
    };
    nixosConfigurations = {
      nixos = mkHost [];
      nixos-nvidia = mkHost [ ./modules/nvidia-optional.nix ];
    };
    devShells.${system} = import ./shells { inherit pkgs; };
  };
}
