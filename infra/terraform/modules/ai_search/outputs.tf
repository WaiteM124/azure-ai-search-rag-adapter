output "enabled" {
  description = "Whether the search service was requested."
  value       = var.enable_ai_search
}

output "id" {
  description = "Search service resource ID, or null when disabled."
  value       = try(azurerm_search_service.this[0].id, null)
}

output "endpoint" {
  description = "HTTPS endpoint of the search service, or null when disabled."
  value       = try(azurerm_search_service.this[0].endpoint, null)
}

output "principal_id" {
  description = "System-assigned identity principal ID, or null when disabled."
  value       = try(azurerm_search_service.this[0].identity[0].principal_id, null)
}

output "sku" {
  description = "Configured SKU."
  value       = var.sku
}

output "location" {
  description = "Configured Azure region."
  value       = var.location
}

output "estimated_monthly_cost_gbp" {
  description = "UK South list-price estimate in GBP for one search unit. Free F0 is £0. Basic uses £0.0770/hour * 730. Not a quote."
  value       = var.sku == "free" ? 0 : (var.sku == "basic" ? 56.21 : null)
}
