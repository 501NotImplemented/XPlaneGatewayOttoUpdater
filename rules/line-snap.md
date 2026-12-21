# Snap lines to asphalt polygon (create nodes to accomplish this)

severity: error
check: line_snap
near_m: 0.5
snap_m: 0.005
min_len_m: 3
keywords: snap lines | lines to polygon | lines to asphalt | create nodes to accomplish

Fix: Where a painted line runs along the edge of a taxiway, apron or draped pavement, add a node to the pavement at every start, bend and end of the line, and give the line and the pavement exactly the same coordinates there.

A line that merely lies on the edge is not snapped. If it ends part-way along a long edge, the pavement still needs its own node at that point.

Found on XUK0054: #113051 was declined for edge lines about 0.1 m off the asphalt, and #113286 again, because they were moved to within 1-2 cm but the asphalt had only its four corners.
