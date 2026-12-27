variable "enable_ai_search" {
  type        = bool
  description = "Create the Azure AI Search service. Default false keeps idle cost at £0."
  default     = false
}

variable "name" {
  type        = string
  description = "Globally unique Azure AI Search service name."
}

variable "resource_group_name" {
  type        = string
  description = "Resource group that will own the search service when enable_ai_search is true."
}

variable "location" {
  type        = string
  description = "Azure region. Defaults to UK South."
  default     = "uksouth"
}

variable "sku" {
  type        = string
  description = "Search SKU. Defaults to free (Free F0, £0/month, 50 MB, 3 indexes)."
  default     = "free"

  validation {
    condition = contains([
      "free",
      "basic",
      "standard",
      "standard2",
      "standard3",
      "storage_optimized_l1",
      "storage_optimized_l2",
    ], var.sku)
    error_message = "sku must be a supported Azure AI Search SKU."
  }
}

variable "replica_count" {
  type        = number
  description = "Replica count for paid SKUs. Ignored on Free F0, which cannot set replicas."
  default     = 1
}

variable "partition_count" {
  type        = number
  description = "Partition count for paid SKUs. Ignored on Free F0, which cannot set partitions."
  default     = 1
}

variable "enable_semantic_ranker" {
  type        = bool
  description = "Enable semantic ranker. Requires Basic or higher; refused on Free F0."
  default     = false
}

variable "semantic_search_sku" {
  type        = string
  description = "Semantic ranker SKU when enabled on Basic+: free or standard."
  default     = "free"

  validation {
    condition     = contains(["free", "standard"], var.semantic_search_sku)
    error_message = "semantic_search_sku must be free or standard."
  }
}

variable "local_authentication_enabled" {
  type        = bool
  description = "Allow API keys. Production should prefer false and use Managed Identity / Entra ID."
  default     = false
}

variable "public_network_access_enabled" {
  type        = bool
  description = "Allow public network access to the search endpoint."
  default     = true
}

variable "identity_type" {
  type        = string
  description = "Managed identity type for the search service."
  default     = "SystemAssigned"
}

variable "index_data_contributor_principal_ids" {
  type        = list(string)
  description = "Principal IDs granted Search Index Data Contributor. Empty skips the assignment."
  default     = []
}

variable "index_data_reader_principal_ids" {
  type        = list(string)
  description = "Principal IDs granted Search Index Data Reader. Empty skips the assignment."
  default     = []
}

variable "key_vault_id" {
  type        = string
  description = "Optional Key Vault ID. When set with store_endpoint_in_key_vault, the service endpoint is stored as a secret."
  default     = null
}

variable "store_endpoint_in_key_vault" {
  type        = bool
  description = "Write the search endpoint to Key Vault. API keys are never written by this module."
  default     = false
}

variable "key_vault_secret_name" {
  type        = string
  description = "Key Vault secret name for the search endpoint."
  default     = "azure-ai-search-endpoint"
}

variable "log_analytics_workspace_id" {
  type        = string
  description = "Optional Log Analytics workspace ID for diagnostic settings."
  default     = null
}

variable "tags" {
  type        = map(string)
  description = "Tags applied to created resources."
  default     = {}
}
