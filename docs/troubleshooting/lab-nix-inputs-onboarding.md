# Lab onboarding: explicit Unix TA inputs (Phase 5)

Fredrik's lab used the add-on default `[monitor:///var/log]` so `auth.log` could learn a sourcetype such as `auth.log-4` in `main` instead of `linux_secure`. This fix applies only to **new** data after you add explicit stanzas.

## 1. Universal Forwarder `local/inputs.conf` examples

```ini
[monitor:///var/log/auth.log]
sourcetype = linux_secure
index = linux_auth

[monitor:///var/log/syslog]
sourcetype = syslog
index = linux_syslog
```

On RHEL family, monitor `/var/log/secure` with `sourcetype = linux_secure`.

## 2. Journald with MESSAGE_ID

Use the add-on's journald input stanza documented for your add-on version, targeting a dedicated index. Catalogue systemd messages by `MESSAGE_ID` when journal fields are preserved.

## 3. Verify in Splunk

```spl
index=linux_auth sourcetype=linux_secure
| stats count by host, sourcetype
```

Compare with events still landing in learned sourcetypes under `index=main` from before the change.

## 4. Record seen-in-practice

When you observe a catalogue message in production, update that message's `rungEvidence.seen-in-practice` with date and distribution family. Do not commit raw log lines.