#! /usr/bin/env python3
"""
<h2>KDEPlay</h2>

A shadowplay-like script for OBS running on KDE that automatically classifies your game replays and 
recordings into their relevant folders.<br>

You may want to read the code comments to see what each config option does.<br><br>

<b>WARNING</b>: <i>This will ONLY work on LINUX systems running KDE with <code>kdotool</code> installed.</i><br>

<br>

<b>Author</b>:\tEvilSquirrelGuy<br>
<b>Version</b>:\t0.1.0
"""

import subprocess as sp
import obspython as obs

import shutil
import pathlib
import sys
import os
import re


class KDEPlayConfig:
  # detection
  exec_blacklist: list[re.Pattern]
  # naming
  use_win_title: bool
  exceptions: list[re.Pattern]
  substitutions: list[tuple[re.Pattern, str]]
  # saving
  organise_recordings: bool
  organise_replays: bool
  organise_screenshots: bool
  # file
  folder_organise: bool
  file_prefix: bool
  avoid_spaces: bool

  def __init__(self, data):
    self.update_config(data)

  def update_config(self, d):
    self.exec_blacklist = [re.compile(x) for x in _read_array(d, "exec_blacklist")]

    self.use_win_title = obs.obs_data_get_bool(d, "use_win_title")
    self.exceptions = [re.compile(x) for x in _read_array(d, "name_exceptions")]
    self.substitutions = [(re.compile((y := x.split("||"))[0]), y[1]) for x in _read_array(d, "substitutions")]

    self.organise_recordings = obs.obs_data_get_bool(d, "organise_recordings")
    self.organise_replays = obs.obs_data_get_bool(d, "organise_replays")
    self.organise_screenshots = obs.obs_data_get_bool(d, "organise_screenshots")

    self.folder_organise = obs.obs_data_get_bool(d, "folder_organise")
    self.file_prefix = obs.obs_data_get_bool(d, "file_prefix")
    self.avoid_spaces = obs.obs_data_get_bool(d, "avoid_spaces")


class ActiveWindow:
  guid: str = None
  title: str = None
  exec_name: str = None

  def __init__(self):
    # get window guid
    self.guid = sp.check_output(["kdotool", "getactivewindow"]).decode("utf-8").strip()
    # name
    self.title = sp.check_output(["kdotool", "getwindowname", self.guid]).decode("utf-8").strip()
    
    # find pid and use it to find exec name
    pid = sp.check_output(["kdotool", "getwindowpid", self.guid]).decode("utf-8").strip()
    with open(f"/proc/{pid}/comm", "r") as f:
      self.exec_name = f.readlines()[0].strip()


SCRIPT_CONFIG: KDEPlayConfig = None

# convert obs data array into actual python list
def _read_array(data, key) -> list[str]:
  result = []
  
  arr = obs.obs_data_get_array(data, key)

  for i in range(obs.obs_data_array_count(arr)):
    # iterate items, read, then release
    item = obs.obs_data_array_item(arr, i)
    result.append(obs.obs_data_get_string(item, "value"))
    obs.obs_data_release(item)
  
  obs.obs_data_array_release(arr)
  
  return result

# automatically name and classify the file
def _organise(path_str):
  global SCRIPT_CONFIG
  # first, get active window
  aw = ActiveWindow()
  path = pathlib.Path(path_str)

  # what to work with
  name = aw.title if SCRIPT_CONFIG.use_win_title else aw.exec_name

  # check blacklist
  if any([pattern.match(name) for pattern in SCRIPT_CONFIG.exec_blacklist]):
    return
  
  # check exceptions to rule, then switch up
  if any([pattern.match(name) for pattern in SCRIPT_CONFIG.exceptions]):
    name = aw.exec_name if SCRIPT_CONFIG.use_win_title else aw.title

  # apply substitutions
  for ptn, sub in SCRIPT_CONFIG.substitutions:
    name = ptn.sub(sub, name)

  # avoid spaces
  if SCRIPT_CONFIG.avoid_spaces:
    name = name.replace(' ', '_')
  
  new_dir = path.parent
  filename = path.name

  # saving bit
  if SCRIPT_CONFIG.folder_organise:
    # get parent directory
    new_dir = new_dir.joinpath(name)
    new_dir.mkdir(exist_ok=True)
  
  # add prefix
  if SCRIPT_CONFIG.file_prefix:
    filename = name + ('_' if SCRIPT_CONFIG.avoid_spaces else ' ') + filename

  # i like to move it move it
  path = path.rename(new_dir.joinpath(filename))


# HOOKS

def script_description():
  return __doc__

def script_load(settings):
    obs.obs_frontend_add_event_callback(obs_frontend_callback)

def script_unload():
    obs.obs_frontend_remove_event_callback(obs_frontend_callback)

# on screen update
def script_update(data):
  global SCRIPT_CONFIG
  if SCRIPT_CONFIG is None:
    SCRIPT_CONFIG = KDEPlayConfig(data)
  else:
    SCRIPT_CONFIG.update_config(data)


def obs_frontend_callback(evt):
  global SCRIPT_CONFIG
  # blank var for storing path
  path: os.PathLike | bytes | str = None

  # get replay buffer save path
  if evt == obs.OBS_FRONTEND_EVENT_REPLAY_BUFFER_SAVED and SCRIPT_CONFIG.organise_replays:
    path = obs.obs_frontend_get_last_replay()

  # get recording save path
  elif evt == obs.OBS_FRONTEND_EVENT_RECORDING_STOPPED and SCRIPT_CONFIG.organise_recordings:
    path = obs.obs_frontend_get_last_recording()

  elif evt == obs.OBS_FRONTEND_EVENT_SCREENSHOT_TAKEN and SCRIPT_CONFIG.organise_screenshots:
    path = obs.obs_frontend_get_last_screenshot()

  if path is None:
    return

  _organise(path)


# script settings
def script_properties():
  props = obs.obs_properties_create()

  detection_props = obs.obs_properties_create()

  obs.obs_properties_add_editable_list(detection_props, "exec_blacklist", "Blacklisted Executables", obs.OBS_EDITABLE_LIST_TYPE_STRINGS, "", "")

  obs.obs_properties_add_group(props, "detection", "Detection Settings", obs.OBS_GROUP_NORMAL, detection_props)


  naming_props = obs.obs_properties_create()

  # whether to use window title (defaults to exec name)
  obs.obs_properties_add_bool(naming_props, "use_win_title", "Use window title")

  # what exceptions to apply (i.e. when to use window title if unset, or exec name if prev is set)
  obs.obs_properties_add_editable_list(naming_props, "name_exceptions", "Exceptions", obs.OBS_EDITABLE_LIST_TYPE_STRINGS, "", "")

  # substitution rules: i.e. regexes to substitute with other things, prolly will be a list of "from||to" entries
  obs.obs_properties_add_editable_list(detection_props, "substitutions", "Substitution Rules\nUse format \"from||to\". Supports regex!", obs.OBS_EDITABLE_LIST_TYPE_STRINGS, "", "")

  obs.obs_properties_add_group(props, "naming", "Naming Settings", obs.OBS_GROUP_NORMAL, naming_props)

  
  saving_props = obs.obs_properties_create()
  # whether to organise recordings
  obs.obs_properties_add_bool(saving_props, "organise_recordings", "Organise recordings")
  # whether to organise replays
  obs.obs_properties_add_bool(saving_props, "organise_replays", "Organise replays")
  # whether to organise screenshots
  obs.obs_properties_add_bool(saving_props, "organise_screenshots", "Organise screenshots")


  file_props = obs.obs_properties_create()
  # whether to organise videos into folders
  obs.obs_properties_add_bool(file_props, "folder_organise", "Organise to folder")
  # whether to prepend the 
  obs.obs_properties_add_bool(file_props, "filename_prefix", "Prefix filename")
  # avoid spaces in path?
  obs.obs_properties_add_bool(file_props, "avoid_spaces", "Avoid spaces in filename")

  obs.obs_properties_add_group(props, "file", "File Saving Settings", obs.OBS_GROUP_NORMAL, file_props)

  return props

def script_defaults(settings):
  # detection
  # (editable lists don't have defaults, so nothing for exec_blacklist/substitutions)

  # naming
  obs.obs_data_set_default_bool(settings, "use_win_title", False)
  # (same for name_exceptions)

  # saving
  obs.obs_data_set_default_bool(settings, "organise_recordings", True)
  obs.obs_data_set_default_bool(settings, "organise_replays", True)
  obs.obs_data_set_default_bool(settings, "organise_screenshots", True)

  # file
  obs.obs_data_set_default_bool(settings, "folder_organise", True)
  obs.obs_data_set_default_bool(settings, "filename_prefix", False)
  obs.obs_data_set_default_bool(settings, "avoid_spaces", False)