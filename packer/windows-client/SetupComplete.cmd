@echo off
rem AD Cyber Range, plan day 15: C:\Windows\Setup\Scripts\SetupComplete.cmd on Windows 11 clones.
rem Windows runs it as SYSTEM once Setup is complete, after OOBE has named the computer: cloudbase-init
rem then sets the host name from the configuration drive and restarts.
"C:\Program Files\Cloudbase Solutions\Cloudbase-Init\Python\Scripts\cloudbase-init.exe" --config-file "C:\Program Files\Cloudbase Solutions\Cloudbase-Init\conf\cloudbase-init-hostname.conf"
