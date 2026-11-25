# Reference stub (M0). Run networks map to Proxmox bridges/VLANs or AWS VPC/subnets.
# Invariants enforced in M1:
#   - default policy is deny; only scoped CIDRs/services are permitted;
#   - no route from run networks to management, other runs, or the Internet;
#   - the external firewall (OPNsense) is the last barrier and is never a target.
