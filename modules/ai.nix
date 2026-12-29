{ pkgs, ... }:
{
  # Keep the working user-installed Codex version and credentials.
  environment.systemPackages = with pkgs; [
    rtk
    ast-grep
    universal-ctags
    (writeShellScriptBin "codex-engineering" ''
      exec codex --profile engineering --sandbox danger-full-access --ask-for-approval never "$@"
    '')
    (writeShellScriptBin "codex-efficient" ''
      exec codex --profile efficient --sandbox danger-full-access --ask-for-approval never "$@"
    '')
    (writeShellScriptBin "codex-restricted" ''
      exec codex --sandbox read-only --ask-for-approval on-request "$@"
    '')
    (writeShellApplication {
      name = "codex-run";
      runtimeInputs = [ coreutils ];
      # Strip the standalone script's shebang. writeShellApplication adds one.
      text = builtins.replaceStrings [ "#!/usr/bin/env bash\n" ] [ "" ] (builtins.readFile ../scripts/codex-run.sh);
    })
  ];
}
