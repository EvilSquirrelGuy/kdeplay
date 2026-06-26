# KDEPlay

A shadowplay-like experience for OBS running on KDE.


## How to install

Simply go to Tools > Scripts, then add the `kdeplay.py`, configure it to your liking, and forget about it! Your gameplay
recordings should now be automatically organised into subfolders for you!

## Configuration

There are quite a few options for configuring the script as both of the name detection methods &en; Window Title and
Executable &en; have their flaws. A lot of this can be counteracted with these rules. All it takes is writing your own
Regex.

Naming settings can be given exceptions in this way, and certain executables can also be ignored.

### Examples

1. When using Executable detection, games running under Wine/Proton will likely have their executable end in `.e` or
   `.exe`. You can strip this from the resulting folder/filename using the following:
   > `\.e.*$||`

2. When using Window Title detection, Minecraft often tacks a bunch of information about the current session onto the
   window title. You can just normalise this to just `Minecraft` so you don't have separate folders for modded,
   unmodded, singleplayer, multiplayer, etc.:
   > `^(Minecraft).*$||\g<1>`
