{ pkgs, ... }:
{
  environment.systemPackages = with pkgs; [
    git gh ripgrep fd fzf jq bat micro neovim
    python3 uv gcc cmake gnumake
    nixfmt nil shellcheck hyperfine
    curl wget unzip tree htop
    yazi btop delta difftastic just watchexec tokei
    nixd ty poppler-utils pdfgrep
  ];
  environment.variables.EDITOR = "micro";
  programs.direnv = {
    enable = true;
    nix-direnv.enable = true;
  };
  programs.zoxide.enable = true;
  programs.starship = {
    enable = true;
    settings = {
      add_newline = false;
      scan_timeout = 15;
      command_timeout = 250;
      format = "$directory$git_branch$git_status$cmd_duration$character";
    };
  };
  programs.atuin = {
    enable = true;
    daemon.enable = false;
    flags = [ "--disable-up-arrow" ];
    settings = { auto_sync = false; };
  };
  programs.bash.shellAliases = {
    gs = "git status --short";
    gd = "git diff";
    gdd = "git -c core.pager=delta diff";
    gds = "git -c diff.external=difft diff";
    cdx = "tmux new-session -A -s codex";
  };
}
