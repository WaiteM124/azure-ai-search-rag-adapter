# Free F0 example. Idle cost is £0 when enable_ai_search is false (the default).
# Flip enable_ai_search to true only when you intend to create the service.
# Free F0 list price: £0/month, 50 MB, 3 indexes, semantic ranker disabled.

resource "azurerm_resource_group" "this" {
  count    = var.enable_ai_search && var.create_resource_group ? 1 : 0
  name     = var.resource_group_name
  location = var.location
}

module "ai_search" {
  source = "../../modules/ai_search"

  enable_ai_search             = var.enable_ai_search
  name                         = var.search_service_name
  resource_group_name          = var.resource_group_name
  location                     = var.location
  sku                          = "free"
  enable_semantic_ranker       = false
  local_authentication_enabled = false
  tags = {
    project    = "azure-ai-search-rag-adapter"
    managed-by = "terraform"
    sku        = "free"
  }
}
