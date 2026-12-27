{ pkgs, ... }:
{
  environment.systemPackages = with pkgs; [
    git gh tmux ripgrep fd fzf jq bat micro neovim
    python3 uv gcc cmake gnumake
    nixfmt nil shellcheck hyperfine
    curl wget unzip tree htop
  ];
  environment.variables.EDITOR = "micro";
  programs.direnv = {
    enable = true;
    nix-direnv.enable = true;
  };
  programs.bash.shellAliases = {
    gs = "git status --short";
    gd = "git diff";
  };
}
