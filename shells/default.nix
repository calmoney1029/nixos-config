{ pkgs }:
let
  python = packages: pkgs.python3.withPackages packages;
  scientific = ps: with ps; [ numpy scipy sympy pandas matplotlib pytest ];
  shell = packages: pkgs.mkShell { inherit packages; };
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
  containers = shell [ pkgs.podman ];
  browser = pkgs.mkShell {
    packages = [ (python (ps: with ps; [ playwright pytest ])) ];
    PLAYWRIGHT_BROWSERS_PATH = "${pkgs.playwright-driver.browsers-chromium}";
    PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD = "1";
  };
}
