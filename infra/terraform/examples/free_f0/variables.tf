variable "enable_ai_search" {
  type        = bool
  description = "Opt in to creating the Free F0 search service. Default false keeps idle cost at £0."
  default     = false
}

variable "resource_group_name" {
  type        = string
  description = "Existing or example resource group name. Use a placeholder in committed examples."
  default     = "rg-azure-ai-search-rag-adapter"
}

variable "search_service_name" {
  type        = string
  description = "Globally unique search service name. Replace the placeholder before apply."
  default     = "srch-rag-adapter-f0"
}

variable "location" {
  type        = string
  description = "Azure region. Defaults to UK South."
  default     = "uksouth"
}

variable "create_resource_group" {
  type        = bool
  description = "Create the resource group. Keep false when validating offline against an existing group name."
  default     = false
}
