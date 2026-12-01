# Add-on plug-ins

Plug-ins made apart from the toolbox (for example **Unslice**, G-code → STEP) are installed here.

* Easiest: **Install** tab → **Install or update a plug-in (.zip)…** and pick the plug-in's zip
  (a whole repository zip is fine). An older copy is replaced; a newer one is kept unless you tick
  "allow going back to an older version".
* Or from a terminal: `python run_tostep.py plugins install <plugin.zip or folder> [--force]`
* Then close the toolbox and start it again: its tab appears.

Each plug-in is one folder here with a `manifest.toml` (contract in `docs/PLUGIN_CONTRACT.md`).
This folder is yours: updating the toolbox and its tidy-up never touch what is in it.
Do not copy add-ons into `tostep/plugins/`: that folder is the toolbox's own code and is tidied at start-up.
