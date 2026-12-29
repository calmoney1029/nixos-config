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
    # Codex plugins belong to the signed-in user's configuration.
    (writeShellApplication {
      name = "codex-install-plugins";
      runtimeInputs = [ jq git ];
      text = ''
        if [[ $EUID -eq 0 ]]; then
          echo "Run this installer as your normal Codex user." >&2
          exit 1
        fi

        install_plugin() {
          local marketplace=$1 plugin=$2 installed
          installed=$(codex plugin list --json --marketplace "$marketplace")
          if jq -e --arg id "$plugin@$marketplace" \
            'any(.installed[]; .pluginId == $id and .enabled == true)' \
            <<<"$installed" >/dev/null; then
            echo "Already enabled: $plugin@$marketplace"
          else
            codex plugin add "$plugin@$marketplace" --json
          fi
        }

        install_plugin openai-curated superpowers

        marketplaces=$(codex plugin marketplace list --json)
        if ! jq -e 'any(.marketplaces[]; .name == "context7-marketplace")' \
          <<<"$marketplaces" >/dev/null; then
          codex plugin marketplace add upstash/context7 --json
        fi
        install_plugin context7-marketplace context7
      '';
    })
  ];
}
