# Victoria asset acceptance record

Use one record per asset or coherent kit. Mark inapplicable checks `N/A`
with a reason. Keep evidence with the review, not in a transient Saved folder.

- Package(s), dependency scope, owner, reviewer, date and intended map:
- Existing assets considered; reason for new work:
- Source, author, license, Fab ID / URL, version, import settings and rebuild steps:
- Profile, gameplay role, nearest view, expected instances and target hardware:
- Validation command, report, tested map/cells, error and review dispositions:

| Acceptance check | Pass / fail / N/A and evidence |
| --- | --- |
| Naming, location, reusable parent and clean dependency chain; no staging references | |
| Scale, orientation, snap, pivot, sockets, UVs, normals and reimport stability | |
| PBR channels, compression, resolution, mip quality and camera-feed appearance | |
| LODs/Nanite, materials, shadows, streaming and representative performance | |
| Physical finish/core, collision channels, cover, traversal and navigation | |
| Door reach, both sides, moving hardware, latch release, broken pin feedback and passage after two distinct hinges fail | |
| Door burst test: frame times, through-holes, wood fragments, panel and single-hinge survival, hard-cover exceptions | |
| Wall damage: small puncture clusters with preserved unhit bridges, overlapping/both-face/oblique openings, fully severed small facing islands falling under gravity without duplicate release, independent backing/studs, shallow hard-cover craters, exact shot behavior through punctures/released gaps, modest rim growth at capacity and fail-closed geometry limits, unchanged Pawn/Visibility collision, bounded burst work/debris expiry, streaming/reset and cooked behavior | |
| Incremental wall updates: measured cut/retry/conversion counts and worker costs, actual geometry at raised capacity, old holes/released gaps preserved, rejected updates recover without partial publication, stale/reset work discarded | |
| Occupancy/tiled walls: declared source/UV/resolution and fallback contract, bounded cells/cache/scratch/output budgets, actual openings beyond legacy region capacity, repeated-air no-op, seam/oblique/reverse/grazing queries, cross-tile bridges/islands, immutable publication/rejection/reset, measured local work versus panel-wide costs, unsupported cases and packaged/streaming status | |
| Hit feedback: finish materials give the right mark or cracks, placed on the visible surface (posters and curved items too), moves with the item, no smudge or added collision, budget respected; screens crack then break; exceptions recorded | |
| Destructible interiors: `AuditDestructibles.py` passes with every actor loaded (walls, doors, screens, clutter breaks or is `Sturdy`; low barriers reviewed; untyped finishes may mark generically); every interior wall and column damages; doors take through-holes, pass rounds through them, keep hinge/latch behaviour and fallen-leaf holes; exception tags justified | |
| Mass, friction, restitution, rest, impact, fracture and cleanup | |
| Footsteps, operation, impacts, break audio or intentional silence | |
| Feature-specific rig, animation, input, damage and packaged smoke test | |

Exceptions: package, rule, rationale, evidence, approving owner and revisit condition.

Decision: **pending** / accepted / changes required. Reviewer and date:
