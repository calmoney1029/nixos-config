# Desktop Pet

An animated orange cat for Hyprland and other Wayland compositors supporting layer-shell. The cat stays in the bottom-right corner without reserving desktop space or taking keyboard focus. Left-click to pet it. Right-click to put it to sleep, wake it up, or close it.

Build and run from the workstation repository using the pinned inputs:

```sh
nix build --offline 'path:/home/calmoney/Projects/codex-workstation#desktop-pet' --out-link ~/.local/share/desktop-pet
~/.local/share/desktop-pet/bin/desktop-pet
```

The flake includes the package in the system application list for the next approved system activation. It does not start automatically. Render a PNG for inspection with `desktop-pet --preview /tmp/desktop-pet.png`.
