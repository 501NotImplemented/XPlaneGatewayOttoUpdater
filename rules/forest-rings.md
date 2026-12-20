# Forest has duplicate vertices, or is wound clock wise

severity: error
check: forest_rings
min_m: 0.05
keywords: forest has duplicate vertices | is wound clock wise

Fix: Keep every two vertices of a forest (outline and holes together) at least 1 m apart: pull holes away from the outline, drop spikes and merge nearly equal nodes. Outer rings run counter-clockwise, holes clockwise.

WED compares all vertices of a forest, holes included, and takes the winding from the turn at
the westernmost vertex of the outline. A duplicate there makes a correctly wound ring
"wound clock wise" as well, so one cause gives two errors.
