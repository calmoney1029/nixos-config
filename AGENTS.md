# Workstation configuration
- Preserve host/hardware-configuration.nix and system.stateVersion.
- Use the pinned NixOS 26.11 input. Evaluate all changes and build before activation.
- Review the closure diff. Obtain explicit approval before test, boot or switch.
- Keep the existing bootable system generation and configuration backup.
- Keep NVIDIA, local inference and device access opt-in.
- Declare permanent applications and tools in the NixOS configuration. Use pinned development shells for temporary and project-specific dependencies.
