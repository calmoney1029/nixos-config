-- Hyprland 0.57: laptop-safe defaults and Right Alt navigation.
hl.monitor({ output = "", mode = "preferred", position = "auto", scale = 1 })
hl.env("XCURSOR_THEME", "Adwaita")
hl.env("XCURSOR_SIZE", "24")

hl.config({
    input = { kb_layout = "us", follow_mouse = 1, touchpad = { natural_scroll = true, tap_to_click = true } },
    general = {
        layout = "dwindle", gaps_in = 3, gaps_out = 5, border_size = 2,
        col = { active_border = "rgba(79a9dfff)", inactive_border = "rgba(414955ff)" },
    },
    dwindle = { preserve_split = true },
    decoration = { rounding = 2, blur = { enabled = false }, shadow = { enabled = false } },
    animations = { enabled = false },
    misc = { disable_hyprland_logo = true, disable_splash_rendering = true },
})

local mod = "ALT_R"
local function exec(keys, command, options)
    hl.bind(keys, hl.dsp.exec_cmd(command), options)
end

exec(mod .. " + F1", "hypr-hotkeys")
exec(mod .. " + T", "kitty")
exec("SUPER + T", "kitty")
exec(mod .. " + SHIFT + T", "hypr-kitty-cwd")
exec(mod .. " + B", "google-chrome-stable")
exec(mod .. " + W", "google-chrome-stable")
exec(mod .. " + SHIFT + B", "google-chrome-stable --new-window about:blank")
exec(mod .. " + E", "nautilus")
exec(mod .. " + R", "fuzzel --config=/etc/xdg/fuzzel/hyprland.ini")
exec(mod .. " + C", "kitty tmux new-session -A -s codex")
exec(mod .. " + U", "kitty btop")
exec(mod .. " + I", "makoctl restore")
hl.bind(mod .. " + SHIFT + Q", hl.dsp.window.close())

for key, direction in pairs({ H = "left", J = "down", K = "up", L = "right" }) do
    hl.bind(mod .. " + " .. key, hl.dsp.focus({ direction = direction }))
    hl.bind(mod .. " + SHIFT + " .. key, hl.dsp.window.move({ direction = direction }))
end

for i, key in ipairs({ "A", "S", "D", "F", "G" }) do
    hl.bind(mod .. " + " .. key, hl.dsp.focus({ workspace = i }))
    hl.bind(mod .. " + SHIFT + " .. key, hl.dsp.window.move({ workspace = i }))
end

-- Keep the five lettered workspaces and any explicitly added tabs alive.
local extra_rules = {}
for i = 1, 5 do
    hl.workspace_rule({ workspace = tostring(i), persistent = true })
end

local function workspace_ids()
    local ids = { 1, 2, 3, 4, 5 }
    for _, workspace in ipairs(hl.get_workspaces()) do
        if workspace.id and workspace.id > 5 and not workspace.special then
            table.insert(ids, workspace.id)
        end
    end
    table.sort(ids)
    return ids
end

local function focus_workspace(id)
    hl.dispatch(hl.dsp.focus({ workspace = id }))
end

local function adjacent_workspace(offset)
    local active = hl.get_active_workspace()
    if not active then return end
    local ids = workspace_ids()
    for index, id in ipairs(ids) do
        if id == active.id and ids[index + offset] then
            focus_workspace(ids[index + offset])
            return
        end
    end
end

local function add_workspace()
    local ids = workspace_ids()
    local id = ids[#ids] + 1
    if extra_rules[id] then
        extra_rules[id]:set_enabled(true)
    else
        extra_rules[id] = hl.workspace_rule({ workspace = tostring(id), persistent = true })
    end
    focus_workspace(id)
end

local function delete_workspace()
    local active = hl.get_active_workspace()
    if not active or not active.id or active.id <= 5 then return end
    local ids = workspace_ids()
    local target
    for index, id in ipairs(ids) do
        if id == active.id then
            target = ids[index - 1]
            break
        end
    end
    if not target then return end
    for _, window in ipairs(hl.get_workspace_windows(active.id)) do
        hl.dispatch(hl.dsp.window.move({ window = window, workspace = target, silent = true }))
    end
    if extra_rules[active.id] then
        extra_rules[active.id]:set_enabled(false)
    end
    focus_workspace(target)
end

hl.bind(mod .. " + Left", function() adjacent_workspace(-1) end, { description = "Switch to previous workspace" })
hl.bind(mod .. " + Right", function() adjacent_workspace(1) end, { description = "Switch to next workspace" })
hl.bind(mod .. " + equal", add_workspace, { description = "Add workspace" })
hl.bind(mod .. " + minus", delete_workspace, { description = "Delete extra workspace" })

hl.bind(mod .. " + Space", hl.dsp.window.float({ action = "toggle" }))
hl.bind(mod .. " + Tab", hl.dsp.window.pin())
hl.bind(mod .. " + Return", hl.dsp.window.fullscreen({ mode = "maximized" }))
hl.bind(mod .. " + M", hl.dsp.window.cycle_next())
hl.bind(mod .. " + N", hl.dsp.window.cycle_next({ next = false }))
hl.bind(mod .. " + O", hl.dsp.window.resize({ x = -50, y = 0, relative = true }), { repeating = true })
hl.bind(mod .. " + P", hl.dsp.window.resize({ x = 50, y = 0, relative = true }), { repeating = true })
hl.bind(mod .. " + SHIFT + O", hl.dsp.window.resize({ x = 0, y = -50, relative = true }), { repeating = true })
hl.bind(mod .. " + SHIFT + P", hl.dsp.window.resize({ x = 0, y = 50, relative = true }), { repeating = true })

exec("ALT_L + SHIFT + L", "pidof hyprlock || hyprlock -c /etc/xdg/hypr/hyprlock.conf")
exec(mod .. " + SHIFT + Escape", "hyprshutdown")
exec("XF86AudioRaiseVolume", "wpctl set-volume -l 1 @DEFAULT_AUDIO_SINK@ 5%+", { repeating = true, locked = true })
exec("XF86AudioLowerVolume", "wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-", { repeating = true, locked = true })
exec("XF86AudioMute", "wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle", { locked = true })
exec("XF86AudioMicMute", "wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle", { locked = true })
exec("XF86MonBrightnessUp", "brightnessctl -c backlight set 5%+", { repeating = true, locked = true })
exec("XF86MonBrightnessDown", "brightnessctl -c backlight set 5%-", { repeating = true, locked = true })
exec("SHIFT + XF86AudioRaiseVolume", "brightnessctl -c backlight set 5%+", { repeating = true, locked = true })
exec("SHIFT + XF86AudioLowerVolume", "brightnessctl -c backlight set 5%-", { repeating = true, locked = true })
exec("CTRL + ALT + S", "grim -g \"$(slurp)\" - | wl-copy --type image/png")

exec("CTRL + ALT + SHIFT + S", "hypr-screenshot-text")
