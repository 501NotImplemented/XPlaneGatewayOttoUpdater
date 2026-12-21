# Autogen housing incursions on ramps, parking lots or buildings

severity: warning
check: default_scenery
what: autogen_on_built
min_m2: 50
exclusion: Objects/Facades
keywords: autogen housing | housing object incursion | housing and tree | autogen object incursion

Fix: Pavement or buildings outside the boundary get default houses on them: extend the boundary to the airport edge, or add an exclusion zone there.

Only areas outside the boundary are reported here; the boundary itself suppresses nothing, autogen inside it is the separate error `default-autogen-inside-boundary`. The message prints the zone that reaches a vertex of the polygon.
