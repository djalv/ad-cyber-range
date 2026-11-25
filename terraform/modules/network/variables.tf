variable "run_id" {
  description = "Run identifier; scopes every network object for ownership-based cleanup."
  type        = string
}

variable "segments" {
  description = "Logical lab segments to create (name => CIDR; illustrative addressing)."
  type        = map(string)
  default = {
    "LAB-CLIENT"    = "172.29.10.0/24"
    "LAB-SERVER"    = "172.29.20.0/24"
    "LAB-IDENTITY"  = "172.29.30.0/24"
    "LAB-DMZ"       = "172.29.40.0/24"
    "LAB-TELEMETRY" = "172.29.50.0/24"
  }
}
