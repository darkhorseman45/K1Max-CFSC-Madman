# Private USB development adaptation — R2

The original July 3, 2026 S12 firmware contains stock box_control.pyc
SHA256 e89ad4389eff0effe027bab22b7f02febbbfc02e578bc2ec3eb2dde6d7e46200.
This is different from the November stock controller originally reviewed in RC5.3.
The July controller was supplied separately by the printer owner after extracting
the exact source image. It was inspected as inert Python 3.8 marshal data,
not imported or executed. This adaptation does not distribute that file.

All 163 code objects correspond to the previously reviewed 6 mm modified July
controller. The only semantic bytecode/constant difference is BoxAction.extrude_process:
July stock stage 7 uses a 2 mm constant rather than the modified 6 mm constant.
The older November stock differs in _power_loss_restore, _end_print, and
cmd_BOX_EXTRUDE_MATERIAL. Preserve the July stock controller rather than
substituting that November file.

The native extrude_material and retrude_material bytecode matches the reviewed
release; the latter SHA256 is
7c58dc0573350ecb9e4d139a963149a07315344c68e43219ccec9097ed4ad496.
The existing double-cut branch patch remains unchanged and applies the original
bytecode checks. The fresh installer, Tip Lab, double-cut fingerprint list and
optional macro pack accept the exact July stock hash. No other executable
release logic or motion settings are changed. The native controller is copied
from the firmware at installation, not from a bundled replacement.

The already-installed machine and public RC5.3 are intentionally unchanged.
This is a private offline candidate, not a hardware-tested firmware image.
Native updater acceptance, first boot and complete installation on July stock
remain unverified. Historical standalone upgrade add-ons still have their
original fingerprints and are not part of the fresh automatic install path.

## Owner field validation R5
R5's early boot completion ran and archived the exact image. The remaining unrelated .old.img was retired; the owner then confirmed a prompt-free boot into Sick Fish Barracuda. This validates an already-customized physical machine, not clean-stock provisioning. See wiki/USB-Installation.md.
