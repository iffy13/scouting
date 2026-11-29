# The Devotion Dividend: automatic index

- `AddIndexMarkers.jsx`: run inside InDesign (Window > Utilities > Scripts). Adds every index topic and marker, as one undo step.
- `Index_Report.pdf`: how to run it, what changed against the old hand-typed index, and a preview of the generated index.
- `source/`: how it was built. `entries.py` holds the index structure and the phrases used to find each entry. `match.py` finds the pages and `build_jsx.py` writes the script. To rebuild after big edits: export a new PDF and rerun.
