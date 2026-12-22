# U25 / USB R4 — development candidate
- Original Sick Fish Barracuda startup splash and retained slogan.
- Default permanent Sick Fish display after fresh provisioning.
- Exact U23/U24 UI-only branding migration, with rollback.
- Post-boot USB image archival based on the active-system byte comparison;
  no change to native firmware versions or updater.
- R3 native automatic detection, update and boot verified on Tony's printer.
- R4 host tests only; clean-stock field validation still required.

## RC5.4 — USB R5
- Owner verified U25 startup branding and R5 native installation, automatic archival and prompt-free reboot with USB inserted after retiring old .img files.
- R5 corrects early-boot stdin and bounded asynchronous USB mount wait. No print or configuration changes from tested U25.
- Release includes the exact R5 kit, U25 local migration, and full software stack; new public wiki instructions and validation scope. Clean-stock auto-provisioning remains offline-tested only.
