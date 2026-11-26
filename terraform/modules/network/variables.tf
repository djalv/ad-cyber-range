variable "run_id" {
  description = "Run identifier; scopes every network object for ownership-based cleanup."
  type        = string
}

variable "segments" {
  description = "Logical lab segments to create (name => CIDR; ADR-0020, third octet = VLAN)."
  type        = map(string)
  default = {
    "LAB-CLIENT"    = "10.29.10.0/24"
    "LAB-SERVER"    = "10.29.20.0/24"
    "LAB-IDENTITY"  = "10.29.30.0/24"
    "LAB-DMZ"       = "10.29.40.0/24"
    "LAB-TELEMETRY" = "10.29.50.0/24"
  }
}
