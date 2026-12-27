# Azure AI Search (UK South by default).
#
# Cost comments are UK South pay-as-you-go list prices in pounds sterling, taken
# from the Azure Retail Prices API (currency GBP) and the public Azure pricing
# page. They are estimates only: enterprise agreements, currency timing, and
# replica/partition scale change the bill.
#
# - Free F0: £0/month. One free service per subscription, 50 MB storage, 3 indexes.
#   Semantic ranker is not enabled on Free F0.
# - Basic: £0.0770 per hour in UK South. At 730 hours that is about £56.21/month
#   for one search unit. The US list price on the Azure pricing page is
#   $73.73/month. Semantic ranker requires Basic or higher.
# - Semantic ranker list price: first 1,000 requests/month free, then £0.7625 per
#   1,000 queries in UK South ($1 per 1,000 on the US pricing page).
#
# enable_ai_search defaults to false so an unused stack costs £0.

locals {
  create_service = var.enable_ai_search
  is_free_sku    = var.sku == "free"
}

resource "azurerm_search_service" "this" {
  count               = local.create_service ? 1 : 0
  name                = var.name
  resource_group_name = var.resource_group_name
  location            = var.location
  sku                 = var.sku

  replica_count                 = local.is_free_sku ? null : var.replica_count
  partition_count               = local.is_free_sku ? null : var.partition_count
  semantic_search_sku           = local.is_free_sku || !var.enable_semantic_ranker ? null : var.semantic_search_sku
  local_authentication_enabled  = var.local_authentication_enabled
  authentication_failure_mode   = var.local_authentication_enabled ? "http403" : null
  public_network_access_enabled = var.public_network_access_enabled
  tags                          = var.tags

  identity {
    type = var.identity_type
  }

  lifecycle {
    precondition {
      condition     = !(var.enable_semantic_ranker && var.sku == "free")
      error_message = "Semantic ranker requires Basic or higher and cannot be enabled on Free F0."
    }
  }
}

resource "azurerm_role_assignment" "index_data_contributor" {
  for_each = local.create_service ? toset(var.index_data_contributor_principal_ids) : toset([])

  scope                = azurerm_search_service.this[0].id
  role_definition_name = "Search Index Data Contributor"
  principal_id         = each.value
}

resource "azurerm_role_assignment" "index_data_reader" {
  for_each = local.create_service ? toset(var.index_data_reader_principal_ids) : toset([])

  scope                = azurerm_search_service.this[0].id
  role_definition_name = "Search Index Data Reader"
  principal_id         = each.value
}

resource "azurerm_key_vault_secret" "search_endpoint" {
  count = local.create_service && var.store_endpoint_in_key_vault ? 1 : 0

  name         = var.key_vault_secret_name
  value        = azurerm_search_service.this[0].endpoint
  key_vault_id = var.key_vault_id

  lifecycle {
    precondition {
      condition     = var.key_vault_id != null && var.key_vault_id != ""
      error_message = "key_vault_id is required when store_endpoint_in_key_vault is true."
    }
  }
}

resource "azurerm_monitor_diagnostic_setting" "search" {
  count = local.create_service && var.log_analytics_workspace_id != null ? 1 : 0

  name                       = "${var.name}-diag"
  target_resource_id         = azurerm_search_service.this[0].id
  log_analytics_workspace_id = var.log_analytics_workspace_id

  enabled_log {
    category = "OperationLogs"
  }

  enabled_metric {
    category = "AllMetrics"
  }
}
