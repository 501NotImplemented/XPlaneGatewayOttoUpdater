# Rooftop helipad is not landable

severity: error
check: rooftop_helipad
tolerance_m: 0.6
keywords: rooftop helipad | helipad on the roof | helipad inside building

Fix: Trace the building as a closed (RING 1) facade of the real height, put a `lib/constructions/helipads/rooftop_helipad_*.obj` (hard deck) on it with OBJECT_AGL = the facade's ROOF_HEIGHT, and keep the 102 helipad under it with surface 15 (transparent).

A 102 helipad is always on the ground, so without a deck the helicopter stands inside the building. The airports shipped with X-Plane 12 are built this way (2PS8, 5PS1, PN23, PA28, NK39). Found on XUKL019 2026-12-20.
