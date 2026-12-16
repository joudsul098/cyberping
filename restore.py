"""
One place that undoes everything CyberPing ever changed.

Order matters here:
  * adapter and MTU values come from the backup file, so they go first;
  * the registry is put back before the input settings are pushed into the
    running session, because that push re-reads the registry;
  * services are started after their Start value has been restored, otherwise
    Windows refuses to start a service still marked disabled;
  * the backup file is only deleted once everything above has run.

If RESTORE is pressed twice, the second press finds no backup and says so
instead of guessing at values.
"""

import boost
import nic
import tweaks


def restore_everything(log=print) -> bool:
    if not tweaks.backup_exists():
        # Still clear any firewall rule an older build may have left behind -
        # that one does not depend on the backup file.
        tweaks.remove_legacy_firewall_rules(log=log)
        log("Nothing to restore - no changes are currently applied.")
        return False

    log("Restoring everything...")

    steps = [
        ("Adapter settings", lambda: nic.restore_items(log=log)),
        ("MTU", lambda: nic.restore_mtu(log=log)),
        ("DNS", lambda: tweaks.restore_dns(log=log)),
        ("Registry", lambda: tweaks.restore_registry(log=log)),
        ("Mouse and keyboard", lambda: tweaks.push_input_settings_from_registry(log=log)),
        ("Services", lambda: boost.restore_services(log=log)),
        ("Power plan", lambda: tweaks.restore_power_plan(log=log)),
        ("TCP stack", lambda: tweaks.restore_tcp(log=log)),
        ("Firewall cleanup", lambda: tweaks.remove_legacy_firewall_rules(log=log)),
    ]

    failed = []
    for label, step in steps:
        try:
            step()
        except Exception as exc:
            failed.append(label)
            log(f"  ! {label}: {exc}")

    tweaks.clear_backup()

    if failed:
        log("Restore finished, but these parts had a problem: "
            + ", ".join(failed) + ".")
    else:
        log("Everything is back exactly as it was.")
    log("Restart the PC so the last two startup-only settings go back too.")
    return True
