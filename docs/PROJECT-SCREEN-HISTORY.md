# Project-specific communication and design history

Designs previously loaded one shared plugin concepts/history.json, allowing unrelated models to display the same history. Each saved FreeCAD file now uses a separate history under plugin/project-screens, keyed by its normalized absolute filename. Reopening that file restores its designs and frozen communication record. Same-named models in different folders remain separate.

Unsaved documents have separate temporary identities. Their first save retains their designs. Concepts prepared before any model can be claimed by a new unsaved document; opening an existing saved file does not import that unassigned draft. Save a new model before closing FreeCAD to make its project history reopenable. Moving or renaming an existing file externally gives it a new project identity; this is local history, not embedded in the FCStd or automatically portable to another computer.

Switching projects clears the displayed picture, comparison and read indicator before refreshing the new project's content. Designs selection/rendering and assistant tools resolve through the same active-project state. Legacy global history remains untouched because its project ownership cannot safely be inferred.

Validation: full regression suite passed; five focused project tests cover isolation, reopening, first save, identical document names, legacy preservation, frozen communications and pre-model drafts. Native Qt audit covers document switching, picture invalidation and project-specific concepts, with 147 button cases and no handler exceptions. Temporary-directory cleanup on Windows emitted a pytest permission warning after passing tests. This is not a new packaged 1.0 release or live assistant end-to-end qualification.

The installed addon source is updated. Existing GUI/backend sessions must restart to initialize the new registry; do not hot-reload a session class around an existing instance or close the owner's work automatically.
