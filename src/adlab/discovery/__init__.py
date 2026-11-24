"""Infrastructure discovery for the installer wizard (spec §13.6).

Reads capacity, endpoints, pools, networks, templates and (on AWS) account/region/quotas
without mutation. Missing information is a blocker, not an assumed authorization.
"""
