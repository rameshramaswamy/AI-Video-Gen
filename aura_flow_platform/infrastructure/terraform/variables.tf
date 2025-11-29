variable "project_id" {
  description = "The Google Cloud Project ID"
  type        = string
}

variable "region" {
  description = "Region for resources"
  type        = string
  default     = "us-central1"
}

variable "service_url" {
  description = "The deployed Cloud Run URL (known after first apply)"
  type        = string
  default     = "http://localhost:8000" # Placeholder for local dev
}