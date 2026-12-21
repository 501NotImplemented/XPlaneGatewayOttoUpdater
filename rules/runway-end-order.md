# Runway ends in the wrong order: illegal high-end number

severity: error
check: runway_end_order
keywords: has an illegal high-end number | is set to a runway not present at the airport

Fix: Write the low-numbered end (01-18) first in the 100 record and the other end second; keep each number with its own threshold position.

WED names a runway by the order of its ends. With the high end first it becomes 19/01, which is
an error, and every taxi route set to 01/19 is then "set to a runway not present at the airport".
