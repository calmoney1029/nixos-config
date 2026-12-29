{ pkgs }:
let
  python = packages: pkgs.python3.withPackages packages;
  scientific = ps: with ps; [ numpy scipy sympy pandas matplotlib pytest ];
  shell = packages: pkgs.mkShell { inherit packages; };
  serenaConfig = pkgs.writeText "serena-config.yml" ''
    projects: []
    web_dashboard: false
    gui_log_window: false
    ls_specific_settings:
      python:
        ls_base_cmd: [${pkgs.pyright}/bin/pyright-langserver]
  '';
  serenaNative = pkgs.writeShellApplication {
    name = "serena-native";
    runtimeInputs = [ pkgs.uv pkgs.pyright ];
    text = ''
      umask 077
      export SERENA_HOME="''${SERENA_HOME:-''${XDG_STATE_HOME:-$HOME/.local/state}/codex-workstation/serena}"
      mkdir -p "$SERENA_HOME"
      if [[ ! -e "$SERENA_HOME/serena_config.yml" ]]; then
        (set -o noclobber; cat ${serenaConfig} > "$SERENA_HOME/serena_config.yml")
      fi
      exec uvx --no-python-downloads --python ${pkgs.python3}/bin/python3 \
        --from 'git+https://github.com/oraios/serena.git@fe31475aa5f6c5dc8318417f9073a5dae9080262' serena "$@"
    '';
  };
in {
  default = shell (with pkgs; [ git ripgrep python3 uv gcc cmake gnumake ]);
  systems = shell (with pkgs; [ clang gcc cmake ninja gnumake gdb pkg-config rustc cargo rustfmt clippy nodejs ccache sccache ]);
  embedded = shell (with pkgs; [
    gcc cmake ninja gnumake ccache platformio espflash openocd
    (python (ps: with ps; [ pyserial pytest ]))
  ]);
  fpga = shell (with pkgs; [ iverilog verilator ghdl yosys nextpnr gtkwave gnumake ]);
  circuits = shell (with pkgs; [ ngspice kicad ]);
  simulation = shell [ (python scientific) pkgs.gnumake ];
  cad = shell (with pkgs; [ openscad freecad (python (ps: with ps; [ numpy trimesh pytest ])) ]);
  trading = shell [ (python (ps: scientific ps ++ (with ps; [ scikit-learn statsmodels backtesting yfinance ]))) ];
  local-ai = shell [ (pkgs.llama-cpp.override { cudaSupport = false; rocmSupport = false; vulkanSupport = false; }) ];
  local-ai-cuda = shell [ (pkgs.llama-cpp.override { cudaSupport = true; }) ];
  code-intelligence = pkgs.mkShell {
    packages = with pkgs; [ codegraph scip tree-sitter repomix hyperfine pyright uv serenaNative ];
    CODEGRAPH_NO_DAEMON = "1";
    CODEGRAPH_NO_WATCH = "1";
    CODEGRAPH_NO_UPDATE_CHECK = "1";
    CODEGRAPH_TELEMETRY = "0";
  };
  terminal-trial = shell (with pkgs; [ kitty ghostty hyperfine ]);
  containers = shell [ pkgs.podman ];
  browser = pkgs.mkShell {
    packages = [ (python (ps: with ps; [ playwright pytest ])) ];
    PLAYWRIGHT_BROWSERS_PATH = "${pkgs.playwright-driver.browsers-chromium}";
    PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD = "1";
  };
}
