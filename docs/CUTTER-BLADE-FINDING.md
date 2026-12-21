# Alliance Electronics — K1 Max CFS-C cutter-buffer root-cause note

**Date:** December 20, 2026  
**Test unit:** Tony's rooted K1 Max with CFS-C and DXC extruder  
**Status:** Physical contact identified and corrected by owner; long multicolor validation pending.

## Symptoms and diagnostic evidence

- Filament shavings, short tip fragments and strands of shaved filament accumulated inside the cutter-buffer.
- The continuous buzzing began as filament entered the cutter-buffer, occurred in both feed and retraction directions and disappeared as it cleared the assembly. It occurred during native startup checks on all four slots.
- The cutter reported the correct RIGHT endpoint (1), including 72 successful RIGHT returns during the longer V5 trial. That electrical readback did not demonstrate physical clearance through the blade.
- The last recorded failed tool change successfully completed the previous unload/cut/rewind, then the native controller returned stage-5 status 0x0C while loading slot A. The cutter sensor detected filament but the DXC sensor did not; the filament tip stopped near the cutter-buffer entrance.

## Owner-confirmed mechanical finding

Tony identified filament scraping the inside lip of the blade's central filament pass-through hole. He reports that both the original Creality blade and a brand-new replacement exhibited the same insufficient clearance, producing filament shavings and strands of multicolored debris. Replacing the blade alone did not eliminate the interference. He reports correcting the clearance, after which the filament no longer contacted the blade.

Recurrence on both inspected blades points toward a repeatable clearance or manufacturing-tolerance issue rather than wear of a single blade. Tony suspects the problem extends across Creality blades, but the available evidence is limited to the two blades he inspected; no wider batch or dimensional measurements have been verified. This finding is not a recommended blade modification procedure. The evidence supports a mechanical explanation for the noise, abrasion and accumulated debris; whether it explains every previous failed color change remains to be validated.

## Software baseline retained

- Alliance CFS-C Cutter Simple V6: native cutter movement sequence, with operator-initiated paused-load recovery.
- `retrude_cut_material_length: 37`
- DXC post-sensor feed: 6 mm

Do not attribute a feed-through clearance issue to cutter timing or increase feed distances solely to compensate for drag. The inspected native cutter interface exposes absolute LEFT/RIGHT movement and motor speed, but no supported incremental position or clearance offset.

## Acceptance test pending

A subsequent long multicolor print is needed to confirm reliable color changes and whether debris accumulation and stage-5 failures have stopped. No claim of release-ready mechanical or software validation is made yet.
