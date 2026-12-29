# Hyprland alongside GNOME

Prepared on 2026-12-27 for the Acer Nitro workstation. Generation 4 has been built and registered as the next boot generation. Generation 3 remains the running GNOME system and a rollback option. The pinned Nixpkgs revision, host hardware file, GPU driver selection, GDM, GNOME, PipeWire, NetworkManager, Kitty settings, tmux and existing Codex settings are retained.

The desktop reference was [cragone/nixos-config](https://github.com/cragone/nixos-config/blob/c7de647/modules/desktop.nix) at commit `c7de647`. The new module uses Hyprland 0.57.2's Lua configuration and the existing workstation's programs. It has no dependency on that repository. The system config is installed under `/etc/xdg/hypr/`; `~/.config/hypr/hyprland.lua` is a symlink to the managed file. It resolves after booting generation 4.

## First login

Save open work and reboot. On the GDM login screen, select your user, open the session chooser (gear icon) and select Hyprland. GNOME is also listed. Log out before switching sessions; each uses the same user systemd manager.

The five workspaces are presented in Waybar as A, S, D, F and G. A, S, D, F and G are persistent and protected from deletion. Added tabs stay visible even when empty until deleted or the session ends. Dwindle tiling preserves split orientation. Animation, blur and shadows are disabled to reduce render work. The preferred monitor mode is selected automatically. Waybar, Mako, network tray, Hypridle and the authentication agent are tied to the Hyprland session target. Chrome and Kitty are the browser and terminal choices for these shortcuts in the next configuration. Kitty's remote control remains disabled.

| Key | Action |
| --- | --- |
| Right Alt + A / S / D / F / G | Switch to workspace 1 / 2 / 3 / 4 / 5 |
| Right Alt + Left / Right | Switch to the adjacent workspace, stopping at either end |
| Right Alt + = | Add and switch to a new workspace after the last tab |
| Right Alt + - | Delete the active extra workspace and move its windows to the previous tab |
| Right Alt + Shift + A / S / D / F / G | Move focused window to workspace 1 / 2 / 3 / 4 / 5 |
| Right Alt + H / J / K / L | Focus left / down / up / right |
| Right Alt + Shift + H / J / K / L | Move window left / down / up / right |
| Right Alt + T or Super + T | New Kitty terminal |
| Right Alt + Shift + T | New Kitty in the focused terminal's working directory when available, otherwise home |
| Right Alt + R | Fuzzel application launcher |
| Right Alt + W or B | Open Chrome |
| Right Alt + Shift + B | New Chrome window |
| Right Alt + E | File manager |
| Right Alt + Shift + Q | Close focused window |
| Right Alt + Space / Tab / Enter | Toggle floating / pin / maximize |
| Right Alt + M / N | Cycle windows forward / backward |
| Right Alt + O / P | Decrease / increase width |
| Right Alt + Shift + O / P | Decrease / increase height |
| Left Alt + Shift + L | Lock screen |
| Right Alt + Shift + Escape | End Hyprland session with Hyprshutdown |
| Ctrl + Alt + S | Select screenshot region and copy to clipboard |
| Media and brightness keys | Volume, microphone mute and display brightness |

The screen locks after five minutes idle and before sleep. PAM authenticates Hyprlock, and the Hyprland-specific Polkit agent handles administrative requests. Sleep and lid policy come from the existing logind configuration. The bar contains workspaces, clock, network, Bluetooth, audio, battery and tray. Screen sharing and file dialogs use the Hyprland and GTK portals with the existing Secret portal.

## Verification and updates

From the workstation folder:

```bash
codex-run ./scripts/validate.sh nixos
result/sw/bin/Hyprland --verify-config --config "$PWD/modules/hyprland/hyprland.lua"
result/sw/bin/fuzzel --check-config --config="$PWD/modules/hyprland/fuzzel.ini"
python -m json.tool modules/hyprland/waybar.json >/dev/null
git diff --check
nix eval --offline --json 'path:.#nixosConfigurations.nixos.config.services.displayManager.sessionData.sessionNames'
```

All checks above passed. The flake check also evaluated the optional NVIDIA target and development shells. The final build and closure diff log is `/tmp/codex-run.WIAy6SR8/output.log`. The installed candidate closure is approximately 9.9 GiB, versus 9.8 GiB for generation 3. The session list is `["gnome","hyprland"]`. The host hardware file matches `/etc/nixos/hardware-configuration.nix` and the original backup checksum check passed. The GNOME workstation verifier, including Codex login status and profile discovery, passed on generation 3 (`/tmp/codex-run.PyzmBUz1/output.log`).

System installation completed with exit status 0 using:

```bash
sudo nixos-rebuild boot --store-path "$(readlink -f result)"
```

The new generation is `/nix/var/nix/profiles/system-4-link`, pointing to `/nix/store/7yflmvlvg0s4yf7qr7kwvlalr0r3x2cx-nixos-system-nixos-26.11.20261227.6aa7b2c`. The previous profile link is `/nix/var/nix/profiles/system-3-link`. The activation log is `/tmp/hyprland-install.XrUj6F5N/activation.log`. Boot registration avoids restarting GDM in the existing desktop session. Boot menu enumeration requires root access on this host.

After the first Hyprland login, verify the actual keyboard keys, movement, Waybar and launcher, Kitty and Codex, authentication, sound, Wi-Fi, Bluetooth, brightness, lid suspend/resume and external monitors. Confirm `hyprctl configerrors` is empty and `systemctl --user is-active hyprland-waybar.service hyprland-idle.service hyprland-polkit.service hyprland-notifications.service hyprland-network.service` reports active. Check `systemctl --user status hyprland-session.target` and `journalctl --user -b -u hyprland-waybar.service -u hyprland-idle.service -u hyprland-polkit.service` for failures. Verify GNOME by logging out and selecting GNOME again. Live Hyprland hardware, lock, input and resource measurements are pending first login.

For future updates, review the built closure before activating the exact result. Select generation 3 in systemd-boot if generation 4 has problems. To revert the persistent generation, use `sudo nixos-rebuild switch --rollback` from a working session. Preserve older generations and the original configuration backup until both desktops have been exercised. The user-config symlink is inactive on a generation without Hyprland and can be removed if retiring the module.

Right Alt + W was added for Chrome on 2026-12-27. The live binding was registered using `hyprctl eval 'hl.bind("ALT_R + W", hl.dsp.exec_cmd("google-chrome-stable"))'` and confirmed by `hyprctl -j binds`. Hyprland configuration validation and the offline build (`result-hotkey`, full log `/tmp/codex-run.uBzPI3T9/output.log`) succeeded. The closure diff against the previous pending generation was empty. With user approval, `pkexec /run/current-system/sw/bin/nixos-rebuild boot --store-path "$(readlink -f result-hotkey)"` registered the new generation without interrupting the current session.

## Shortcut guide

Right Alt + F1 opens a searchable, read-only Fuzzel guide for the currently registered Hyprland shortcuts. Type a key or action to filter, then press Escape to close. `hypr-hotkeys --list` prints the same guide in a terminal. The guide matches active bindings against `modules/hyprland/hotkeys.tsv` by modifier mask, key and dispatcher, distinguishing the left-Alt lock shortcut from the right-Alt window-move shortcut. Update the table when adding a binding.

The guide was built offline in `result-hotkey-guide` and both the flake check and Hyprland config validation passed. All 48 current bindings matched their descriptions; the table contains 52 unique entries including the pending phase-four shortcuts. The guide launched in the active session and was closed after a three-second smoke test. The new Right Alt + F1 binding was registered in the running compositor and verified through `hyprctl -j binds`. With user approval, boot-only activation succeeded and the system profile points to `/nix/store/2vsdhydmn5i8s0xa83lkpjrj6f0hw4bx-nixos-system-nixos-26.11.20261227.6aa7b2c`. The previous boot generation remains available.

## Workspace hotkeys (2026-12-28)

Added adjacent workspace navigation and creation/deletion of extra numbered tabs. The five lettered workspaces have persistent compositor rules. Deleting an extra tab moves its windows to the preceding workspace. Extra tabs use session-local persistence rules.

Hyprland config validation, offline flake checks, JSON validation and the offline NixOS build passed. The live compositor test created workspace 6, switched between G and 6, deleted 6 and confirmed G was protected. All nine workspace navigation/management bindings are registered. The occupied-tab window relocation and physical keypresses still need live verification. The build log is `/tmp/codex-run.tCBKgKbB/output.log`. The closure diff was empty. With explicit approval, `pkexec /run/current-system/sw/bin/nixos-rebuild boot --store-path "$(readlink -f result-workspace-hotkeys)"` registered the new generation at `/nix/store/w1325vvm0370vl4l1h8pxiqnyf2jbxm7-nixos-system-nixos-26.11.20261227.6aa7b2c` for next boot. The previous running generation is retained.

## Planetfall wallpaper

The original generated wallpaper is saved in `assets/wallpapers/planetfall.png`.
The current session uses a static swaybg process from the pinned Nixpkgs
revision, started through `systemd/user/hyprland-wallpaper.service`. To restore
on the same laptop after cloning the repository:

```bash
cd ~/Projects/codex-workstation
mkdir -p ~/Pictures/Wallpapers ~/.local/share/planetfall ~/.config/systemd/user
cp -n assets/wallpapers/planetfall.png ~/Pictures/Wallpapers/planetfall.png
nix build "path:$PWD#nixosConfigurations.nixos.pkgs.swaybg" --no-update-lock-file \
  --out-link ~/.local/share/planetfall/swaybg
cp -n systemd/user/hyprland-wallpaper.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable hyprland-wallpaper.service
```

The next Hyprland session starts the service. If restoring while Hyprland is
already running, start it using `systemctl --user start hyprland-wallpaper.service`.
The recorded image and unit were copied from the working local setup, and the
pinned swaybg output and unit validation matched. No running session changes
were made during repository preparation.

## TPM-backed sign-in PIN

The workstation pins pinpam v0.0.5 to its exact source revision in `flake.lock`. The graphical GDM and Hyprlock PAM stacks check the Unix password first, then try the same input as a TPM-backed PIN. The console, sudo and Polkit continue using their existing PAM services. The PIN policy accepts four to eight digits and locks the PIN after five failed attempts. A dedicated group grants only the setgid `pinutil` wrapper access to `/dev/tpmrm0`.

After building, reviewing the closure diff and receiving approval to activate, enroll the PIN privately in a terminal using `/run/wrappers/bin/pinutil setup calmoney`. Verify it with `/run/wrappers/bin/pinutil test calmoney`. Test Hyprlock first, then GDM with both the PIN and password. PIN login may prompt separately for the GNOME login keyring password. To delete a locked PIN, an administrator can run `sudo /run/wrappers/bin/pinutil delete calmoney` and enroll again. Retain the prior system generation for rollback. Do not record the PIN in configuration, logs or shell arguments.

On 2026-12-29, the system build and closure review passed (`/tmp/codex-run.Oq1bvFaU/output.log`, followed by the four-digit policy rebuild in `/tmp/codex-run.0kc04VGG/output.log`). The new PIN was enrolled on the physical TPM with the administrator present. `pamtester hyprlock calmoney authenticate acct_mgmt` and `sudo pamtester gdm-password calmoney authenticate acct_mgmt` succeeded with the PIN, and the latter also succeeded with the account password. The candidate was switched into the system profile; `pinutil status calmoney` reported zero failed attempts out of five. Actual greeter and lock-screen UI entry remain to be confirmed during normal use.
