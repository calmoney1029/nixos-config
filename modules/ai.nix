{ pkgs, ... }:
{
  # Keep the working user-installed Codex version and credentials.
  environment.systemPackages = [
    (pkgs.writeShellScriptBin "codex-engineering" ''
      exec codex --profile engineering --sandbox workspace-write --ask-for-approval on-request "$@"
    '')
  ];
}
