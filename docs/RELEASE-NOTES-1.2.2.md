# CADWiz 1.2.2

- **An AI change keeps the work you have not saved.** Before, a change made by hand and not yet saved was replaced,
  without a warning, when the AI next changed the model. Please update.
- **Adding CADWiz to Claude is simpler.** If the Claude app is missing, CADWiz says so and takes you to it, instead of
  Windows asking you to pick an app. If an older CADWiz is connected, CADWiz closes Claude, removes the old connection
  and opens Claude again. You only press Install.
- **The Help & Support page can be read** when FreeCAD uses a dark theme.
- **The headings on Connect your AI show.** Before, "Claude" and "Codex app" were cut off.
- Clearer tabs, links and status light in every theme.

For developers: `scripts/ci/run_first_connection_simulation.sh` plays a first connection in the real FreeCAD window, in
the light and dark themes. `docs/FAILURE-MODES.md` lists what has gone wrong and the check that now catches it.
