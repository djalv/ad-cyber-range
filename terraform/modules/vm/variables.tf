# Backend-agnostic VM description. The engine supplies these from a compiled manifest;
# definitions reference roles and capabilities, not fixed VM identifiers.

variable "run_id" {
  description = "Unique run identifier; used for ownership tagging and cleanup reconciliation."
  type        = string
}

variable "role" {
  description = "Logical role (e.g. dc, member, sql, iis, linux_gateway, telemetry)."
  type        = string
}

variable "template_id" {
  description = "Immutable approved image/template identifier for this backend."
  type        = string
}

variable "cpu" {
  description = "vCPU count."
  type        = number
  default     = 2
}

variable "memory_mb" {
  description = "RAM in MiB."
  type        = number
  default     = 4096
}

variable "disk_gb" {
  description = "Primary disk size in GiB."
  type        = number
  default     = 60
}

variable "networks" {
  description = "Run networks to attach (names resolved by the network module)."
  type        = list(string)
}

variable "tags" {
  description = "Ownership/namespace tags. MUST include the run_id for safe reconciliation."
  type        = map(string)
  default     = {}
}
