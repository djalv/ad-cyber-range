variable "iso_url" {
  type        = string
  default     = "" # operator-supplied; never committed
  description = "Path/URL to legally obtained installation media."
}

variable "iso_checksum" {
  type    = string
  default = ""
}

variable "image_revision" {
  type        = string
  description = "Immutable revision tag for the produced template."
  default     = "ws-0000"
}
